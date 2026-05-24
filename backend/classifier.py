"""
classifier.py — Zero-shot document classification using NLI.

Uses cross-encoder/nli-deberta-v3-small, fully offline after first download.
NLI (Natural Language Inference) lets us score "This document is an [X]"
hypotheses without any task-specific training.

Pipeline:
  1. Truncate doc text to first 512 chars (captures header / key fields)
  2. Score all candidate labels simultaneously
  3. Apply softmax → pick argmax
  4. If max score < SCORE_THRESHOLD → "Unclassifiable"
"""

import re

try:
    from config import NLI_MODEL, SCORE_THRESHOLD
except Exception:
    NLI_MODEL = "cross-encoder/nli-deberta-v3-small"
    SCORE_THRESHOLD = 0.35

# ── Lazy singleton loader ───────────────────────────────────────────────────
_tokenizer = None
_model = None


CLASS_KEYWORDS = {
    "Resume": [
        r"\bresume\b",
        r"\bcurriculum vitae\b",
        r"\bprofessional summary\b",
        r"\bwork experience\b",
        r"\bexperience\b",
        r"\bskills\b",
        r"\btechnical skills\b",
        r"\beducation\b",
        r"\blinkedin\b",
        r"\bgithub\b",
        r"\bobjective\b",
    ],
    "Invoice": [
        r"\binvoice\b",
        r"\binvoice no\b",
        r"\binvoice number\b",
        r"\bpayment due\b",
        r"\bamount due\b",
        r"\btotal amount due\b",
        r"\bsubtotal\b",
        r"\bservices rendered\b",
        r"\bclient details\b",
        r"\bbill to\b",
        r"\bpayment instructions\b",
    ],
    "Utility Bill": [
        r"\butility bill\b",
        r"\belectricity bill\b",
        r"\bwater bill\b",
        r"\bgas bill\b",
        r"\bkwh\b",
        r"\bmeter reading\b",
        r"\bbilling period\b",
        r"\brate plan\b",
        r"\bservice address\b",
        r"\bunits consumed\b",
        r"\benergy charge\b",
    ],
    "Other": [
        r"\bcontract\b",
        r"\bagreement\b",
        r"\bletter\b",
        r"\breport\b",
        r"\bproposal\b",
        r"\bterms and conditions\b",
    ],
}


def _get_model():
    global _tokenizer, _model
    if _model is None:
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification

        print("[Classifier] Loading NLI model (first time only)...")
        _tokenizer = AutoTokenizer.from_pretrained(NLI_MODEL)
        _model = AutoModelForSequenceClassification.from_pretrained(NLI_MODEL)
        _model.eval()
        print("[Classifier] Model ready.\n")
    return _tokenizer, _model


def classify_document(doc: dict) -> dict:
    """
    Classify a single document dict (must have 'text' key).

    Returns updated dict with added keys:
        'class'             : str  (e.g., "Invoice")
        'classification_scores': dict (label → score)
    """
    # Use the full text for keyword scoring, and keep the opening section for NLI.
    text = doc["text"]
    snippet = text[:1200].strip()

    keyword_scores = {label: _keyword_score(text, patterns) for label, patterns in CLASS_KEYWORDS.items()}
    best_keyword_label = max(keyword_scores, key=keyword_scores.__getitem__)
    keyword_ranking = sorted(keyword_scores.values(), reverse=True)
    best_keyword_score = keyword_ranking[0]
    second_keyword_score = keyword_ranking[1] if len(keyword_ranking) > 1 else 0

    # Strong content cues should win outright. This avoids brittle NLI-only mistakes.
    if best_keyword_score >= 3 and best_keyword_score >= second_keyword_score + 1:
        doc["class"] = best_keyword_label
        doc["classification_scores"] = keyword_scores
        doc["classification_method"] = "keyword"
        return doc

    tokenizer, model = _get_model()

    # Build (premise, hypothesis) pairs for each candidate class
    hypotheses = {
        "Invoice": "This document is a financial invoice with invoice number, billing details, and total amount.",
        "Resume": "This document is a personal resume or curriculum vitae with work experience and contact information.",
        "Utility Bill": "This document is a utility bill for electricity, water, or gas service with usage and payment due.",
        "Other": "This document is a general purpose document such as a letter, report, or contract.",
    }

    scores = {}
    import torch
    import torch.nn.functional as F

    with torch.no_grad():
        for label, hypothesis in hypotheses.items():
            inputs = tokenizer(
                snippet,
                hypothesis,
                return_tensors="pt",
                truncation=True,
                max_length=512,
                padding=True,
            )
            logits = model(**inputs).logits
            # NLI labels: contradiction=0, neutral=1, entailment=2
            probs = F.softmax(logits, dim=-1)
            entailment_score = probs[0, 2].item()   # P(entailment)
            scores[label] = round(entailment_score, 4)

    best_label = max(scores, key=scores.__getitem__)
    best_score = scores[best_label]

    # If the model is uncertain, fall back to the keyword winner when it has
    # at least one clear signal. Otherwise keep the document unclassifiable.
    if best_score >= SCORE_THRESHOLD:
        doc["class"] = best_label
    elif best_keyword_score >= 2:
        doc["class"] = best_keyword_label
    else:
        doc["class"] = "Unclassifiable"

    doc["classification_scores"] = scores
    doc["classification_method"] = "nli"
    return doc


def classify_all(docs: list[dict]) -> list[dict]:
    """Classify a list of document dicts. Prints results."""
    print("[Classifier] Classifying documents...")
    for doc in docs:
        classify_document(doc)
        print(f"  {doc['filename']:40s} → {doc['class']:15s}  "
              f"(score: {max(doc['classification_scores'].values()):.3f})")
    print()
    return docs


def _keyword_score(text: str, patterns: list[str]) -> int:
    """Count how many strong category cues appear in the document text."""
    score = 0
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE | re.MULTILINE):
            score += 1
    return score