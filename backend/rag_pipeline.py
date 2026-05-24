"""
rag_pipeline.py — The core RAG (Retrieval-Augmented Generation) pipeline.

Flow:
  1. Embed the user query
  2. Retrieve top-K relevant chunks via MMR (vector_store.py)
  3. Build a grounded prompt with retrieved context
  4. Call local LLM (Ollama) with strict "only answer from context" instruction
  5. Return the answer + source citations

Off-topic queries (no relevant context found, or similarity too low)
result in a polite "I don't have information about this" response.
"""

from vector_store import query as vector_query
from llm_engine import generate
from config import TOP_K
from pathlib import Path

# Similarity score below this → treat as "no relevant document found"
MIN_RELEVANCE_SCORE = 0.25


def answer_query(user_query: str) -> dict:
    """
    Full RAG pipeline for a user question.

    Returns:
        {
            "answer": str,
            "sources": [{"filename": str, "doc_class": str, "snippet": str}],
            "has_context": bool,
        }
    """
    # ── Step 1: Retrieve ─────────────────────────────────────────────────────
    chunks = vector_query(user_query, top_k=TOP_K)
    is_binary_question = _is_binary_question(user_query)

    # Filter by minimum relevance threshold
    relevant_chunks = [c for c in chunks if c["score"] >= MIN_RELEVANCE_SCORE]

    if not relevant_chunks:
        if is_binary_question:
            return {
                "answer": (
                    "No. Actual info: I could not find supporting evidence in the "
                    "provided documents."
                ),
                "sources": [],
                "has_context": False,
            }
        return {
            "answer": (
                "I'm sorry, I don't have information regarding that in the "
                "provided documents. Please try rephrasing your question or "
                "ask about the content of the uploaded documents."
            ),
            "sources": [],
            "has_context": False,
        }

    selected_chunks = _select_source_chunks(relevant_chunks, user_query)

    # ── Step 2: Build context ─────────────────────────────────────────────────
    context_blocks = []
    for i, chunk in enumerate(selected_chunks, 1):
        context_blocks.append(
            f"[Source {i}: {chunk['filename']} ({chunk['doc_class']})]\n{chunk['text']}"
        )
    context = "\n\n---\n\n".join(context_blocks)

    # ── Step 3: Build prompt ──────────────────────────────────────────────────
    system_prompt = (
        "You are DocSense, an expert document assistant. "
        "You ONLY answer questions using the provided document excerpts below. "
        "If the answer is not in the excerpts, respond: "
        "'I'm sorry, I don't have information regarding that in the provided documents.' "
        "Be concise, factual, and cite which source you used."
    )

    if is_binary_question:
        system_prompt += (
            " If the user asks a yes/no question, answer in the format: "
            "'Yes. Actual info: ...' or 'No. Actual info: ...' using only the excerpts."
        )

    user_prompt = (
        f"Document excerpts:\n\n{context}\n\n"
        f"User question: {user_query}\n\n"
        "Answer strictly based on the excerpts above:"
    )

    # ── Step 4: Generate ──────────────────────────────────────────────────────
    llm_error = None
    try:
        answer = generate(system_prompt=system_prompt, user_prompt=user_prompt)
    except RuntimeError as e:
        # Keep answering from retrieved evidence even if Ollama is temporarily down.
        llm_error = str(e)
        answer = _build_extractive_fallback_answer(user_query, selected_chunks)

    if is_binary_question:
        answer = _format_binary_answer(user_query, answer, selected_chunks)

    # ── Step 5: Build source citations ────────────────────────────────────────
    # De-duplicate sources, keeping the best snippet per file
    seen_files = {}
    for chunk in selected_chunks:
        fn = chunk["filename"]
        if fn not in seen_files or chunk["score"] > seen_files[fn]["score"]:
            seen_files[fn] = chunk

    sources = [
        {
            "filename": c["filename"],
            "doc_class": c["doc_class"],
            "snippet": c["text"][:200] + ("..." if len(c["text"]) > 200 else ""),
            "score": round(c["score"], 3),
        }
        for c in seen_files.values()
    ]

    if llm_error:
        answer = (
            f"{answer}\n\n"
            "Note: Local LLM generation is temporarily unavailable, so this response "
            "is based on direct extracted evidence from the indexed documents."
        )

    return {
        "answer": answer,
        "sources": sources,
        "has_context": True,
    }


def _select_source_chunks(relevant_chunks: list[dict], user_query: str) -> list[dict]:
    """Use one source for specific queries and multiple sources for broad ones."""
    if not relevant_chunks:
        return []

    best_by_file = {}
    for chunk in relevant_chunks:
        fn = chunk["filename"]
        if fn not in best_by_file or chunk["score"] > best_by_file[fn]["score"]:
            best_by_file[fn] = chunk

    ranked = sorted(best_by_file.values(), key=lambda c: c["score"], reverse=True)
    if _is_people_profile_query(user_query):
        profile_like = [chunk for chunk in ranked if _looks_like_profile_chunk(chunk)]
        if profile_like:
            ranked = profile_like + [chunk for chunk in ranked if chunk not in profile_like]

    if len(ranked) == 1:
        return ranked

    query_tokens = _tokens(user_query)
    best = ranked[0]
    best_name_tokens = _tokens(Path(best["filename"]).stem.replace("_", " "))
    overlap = len(query_tokens & best_name_tokens)

    matching_files = [
        chunk for chunk in ranked
        if any(
            token in chunk["filename"].lower()
            for token in query_tokens
            if len(token) > 2
        )
    ]

    # If the query asks to identify people, keep multiple profile sources.
    if _is_people_list_query(user_query):
        profile_ranked = [chunk for chunk in ranked if _looks_like_profile_chunk(chunk)]
        source_pool = profile_ranked if profile_ranked else ranked
        selected_files = [chunk["filename"] for chunk in source_pool[:3]]
    # If the query clearly names one document/person, keep the context narrow.
    elif _targets_single_profile(user_query, matching_files, overlap):
        target = max(
            matching_files if matching_files else [best],
            key=lambda chunk: chunk["score"],
        )
        selected_files = [target["filename"]]
    else:
        selected_files = [chunk["filename"] for chunk in ranked[:3]]

    return _expand_selected_files(selected_files, relevant_chunks)


def _expand_selected_files(selected_files: list[str], relevant_chunks: list[dict]) -> list[dict]:
    """Keep only the best relevant chunks for the selected files."""
    selected = []
    by_file = {}
    for chunk in relevant_chunks:
        by_file.setdefault(chunk["filename"], []).append(chunk)

    for filename in selected_files:
        chunks = by_file.get(filename, [])
        ranked_chunks = sorted(chunks, key=lambda chunk: chunk["score"], reverse=True)
        selected.extend(ranked_chunks[:2])

    return sorted(selected, key=lambda chunk: chunk["score"], reverse=True)


def _targets_single_profile(user_query: str, matching_files: list[dict], overlap: int) -> bool:
    """Detect questions that likely refer to one specific person/document."""
    if _is_people_list_query(user_query):
        return False

    if overlap >= 2 or bool(matching_files):
        return True

    query = user_query.lower()
    markers = (
        "about ",
        " of ",
        " for ",
        "regarding ",
        "experience of",
        "qualification of",
    )
    return any(marker in query for marker in markers)


def _is_people_profile_query(user_query: str) -> bool:
    """Detect profile/resume questions where non-profile docs should be de-prioritized."""
    query = user_query.lower()
    terms = (
        "who",
        "person",
        "candidate",
        "experience",
        "qualification",
        "skills",
        "resume",
        "cv",
        "engineer",
        "developer",
        "analyst",
    )
    return any(term in query for term in terms)


def _is_people_list_query(user_query: str) -> bool:
    """Detect broad questions asking to identify one or more people."""
    query = user_query.lower()
    patterns = (
        "which person",
        "who has",
        "who have",
        "which candidate",
        "list the people",
        "tell me who",
    )
    return any(pattern in query for pattern in patterns)


def _looks_like_profile_chunk(chunk: dict) -> bool:
    """Heuristic to identify profile/resume-like chunks."""
    if chunk.get("doc_class") == "Resume":
        return True

    filename = chunk.get("filename", "").lower()
    if any(term in filename for term in ("resume", "cv", "profile")):
        return True

    text = chunk.get("text", "").lower()
    cues = [
        "experience",
        "skills",
        "education",
        "summary",
        "linkedin",
        "github",
        "objective",
    ]
    score = sum(1 for cue in cues if cue in text)
    return score >= 2


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in "".join(ch.lower() if ch.isalnum() else " " for ch in text).split()
        if len(token) > 1
    }


def _build_extractive_fallback_answer(user_query: str, chunks: list[dict]) -> str:
    """Build a grounded fallback response from retrieved chunks without LLM."""
    if not chunks:
        return (
            "I'm sorry, I don't have information regarding that in the provided documents."
        )

    lines = [
        "I could not use the local generation model right now, but here is what the indexed documents show:",
    ]

    for i, chunk in enumerate(chunks[:3], 1):
        snippet = _pick_relevant_snippet(chunk["text"], user_query)
        lines.append(f"{i}. {snippet} (Source: {chunk['filename']})")

    return "\n".join(lines)


def _is_binary_question(user_query: str) -> bool:
    """Detect questions that expect a yes/no style answer."""
    query = user_query.strip().lower()
    if not query:
        return False

    if query.startswith(("can you", "could you", "would you", "will you")):
        return False

    non_binary_markers = (
        "which",
        "who",
        "what",
        "where",
        "when",
        "why",
        "how",
        "tell me",
        "list",
        "show",
    )
    if any(marker in query for marker in non_binary_markers):
        return False

    starters = (
        "is ",
        "are ",
        "was ",
        "were ",
        "do ",
        "does ",
        "did ",
        "has ",
        "have ",
        "had ",
    )
    if query.startswith(starters):
        return True

    if query.endswith("?"):
        binary_terms = (
            "yes or no",
            "whether",
            "is there",
            "does she",
            "does he",
            "did she",
            "did he",
            "have they",
            "has she",
            "has he",
        )
        return any(term in query for term in binary_terms)

    return False


def _format_binary_answer(user_query: str, answer: str, chunks: list[dict]) -> str:
    """Force a yes/no style response while preserving the evidence-based explanation."""
    verdict = _infer_binary_verdict(user_query, answer, chunks)
    evidence = _binary_evidence_summary(user_query, chunks)
    return f"{verdict}. Actual info: {evidence}"


def _infer_binary_verdict(user_query: str, answer: str, chunks: list[dict]) -> str:
    """Infer a yes/no verdict from the retrieved evidence and model answer."""
    normalized = " ".join(answer.split()).lower()
    if normalized.startswith("yes"):
        return "Yes"
    if normalized.startswith("no"):
        return "No"

    negative_cues = (
        "no information",
        "not mention",
        "does not mention",
        "not available",
        "cannot confirm",
        "don't have information",
        "do not have information",
    )
    if any(cue in normalized for cue in negative_cues):
        return "No"

    evidence_text = " ".join(chunk["text"].lower() for chunk in chunks)
    query_terms = [
        token for token in _tokens(user_query)
        if token not in {
            "is", "are", "was", "were", "do", "does", "did", "can", "could",
            "will", "would", "has", "have", "had", "what", "who", "where",
            "when", "why", "how", "the", "a", "an", "of", "in", "on", "to",
            "for", "and", "or", "with", "experience"
        }
    ]

    if query_terms and any(term in evidence_text for term in query_terms):
        return "Yes"

    return "No"


def _binary_evidence_summary(user_query: str, chunks: list[dict]) -> str:
    """Build a short evidence summary for binary answers."""
    if not chunks:
        return "I could not find supporting evidence in the provided documents."

    best_chunk = max(chunks, key=lambda chunk: chunk["score"])
    snippet = _pick_relevant_snippet(best_chunk["text"], user_query, max_length=220)
    return snippet or "The retrieved document does not provide a clear matching statement."


def _pick_relevant_snippet(text: str, user_query: str, max_length: int = 260) -> str:
    """Pick the most query-relevant snippet from a document body."""
    cleaned_lines = [" ".join(line.split()) for line in text.splitlines()]
    cleaned_lines = [line for line in cleaned_lines if line]
    if not cleaned_lines:
        return ""

    query_tokens = _tokens(user_query)

    section_weights = {
        "education": 4,
        "qualification": 4,
        "degree": 4,
        "experience": 3,
        "summary": 3,
        "objective": 3,
        "skills": 3,
        "specialization": 3,
        "specification": 3,
    }

    best_index = 0
    best_score = -1
    for index, line in enumerate(cleaned_lines):
        lower_line = line.lower()
        token_hits = sum(1 for token in query_tokens if token in lower_line)
        section_bonus = sum(weight for term, weight in section_weights.items() if term in lower_line)
        score = token_hits * 2 + section_bonus

        if score > best_score:
            best_score = score
            best_index = index

    start = max(0, best_index - 1)
    end = min(len(cleaned_lines), best_index + 3)
    snippet = " ".join(cleaned_lines[start:end])
    snippet = " ".join(snippet.split())
    if len(snippet) > max_length:
        snippet = snippet[:max_length].rstrip() + "..."
    return snippet