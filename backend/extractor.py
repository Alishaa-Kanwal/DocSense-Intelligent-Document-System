"""
extractor.py — Structured field extraction per document class.

Strategy:
  - Regex patterns are the primary extraction method (fast, offline, precise)
  - Patterns are ordered most-specific → most-general (first match wins)
  - For experience_years, we use a heuristic counting years on resume
  - Returns only the fields required by spec; None if not found
"""

import re
from typing import Optional


# ── Invoice extraction ───────────────────────────────────────────────────────

def extract_invoice(text: str) -> dict:
    return {
        "invoice_number": _extract_invoice_number(text),
        "date":           _extract_date(text),
        "company":        _extract_company(text),
        "total_amount":   _extract_total_amount(text),
    }


def _extract_invoice_number(text: str) -> Optional[str]:
    patterns = [
        r"Invoice\s*(?:#|No\.?|Number)[\s:]*([A-Z0-9\-]{3,20})",
        r"INV[-\s]?([A-Z0-9\-]{3,15})",
        r"Bill\s*(?:No\.?|Number)[\s:]*([A-Z0-9\-]{3,20})",
    ]
    return _first_match(patterns, text)


def _extract_date(text: str) -> Optional[str]:
    patterns = [
        # ISO: 2025-01-15
        r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2})\b",
        # US: 01/15/2025 or 1-15-2025
        r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4})\b",
        # Written: January 15, 2025 or Jan 15 2025
        r"\b((?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
        r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|"
        r"Dec(?:ember)?)\s+\d{1,2},?\s+\d{4})\b",
    ]
    return _first_match(patterns, text)


def _extract_company(text: str) -> Optional[str]:
    # Look for company in first 400 chars (header area)
    header = text[:400]
    patterns = [
        r"(?:Company|Vendor|From|Bill From|Billed By)[\s:]+([A-Za-z0-9 &.,'-]{3,50})",
        r"^([A-Z][A-Za-z0-9 &.,'-]{2,49})\s*(?:Ltd|LLC|Inc|Corp|Co\b|GmbH|PLC)",
    ]
    for pattern in patterns:
        m = re.search(pattern, header, re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).strip()
    # Fallback: first ALL-CAPS line in header (often the company name)
    for line in header.split("\n"):
        line = line.strip()
        if 3 <= len(line) <= 50 and line.isupper() and " " in line:
            return line.title()
    return None


def _extract_total_amount(text: str) -> Optional[float]:
    patterns = [
        r"(?:Total\s*(?:Amount|Due|Payable)|Grand\s*Total|Amount\s*Due)"
        r"[\s:$£€]*(\d[\d,]*\.?\d*)",
        r"(?:TOTAL|Total)[\s:$£€]*(\d[\d,]*\.\d{2})\b",
    ]
    raw = _first_match(patterns, text)
    if raw:
        try:
            return float(raw.replace(",", ""))
        except ValueError:
            pass
    return None


# ── Resume extraction ────────────────────────────────────────────────────────

def extract_resume(text: str) -> dict:
    return {
        "name":             _extract_name(text),
        "email":            _extract_email(text),
        "phone":            _extract_phone(text),
        "experience_years": _extract_experience_years(text),
    }


def _extract_name(text: str) -> Optional[str]:
    # Name is almost always on the first 1-2 lines
    first_lines = text.strip().split("\n")[:5]
    for line in first_lines:
        line = line.strip()
        # Skip lines that look like job titles, emails, phones
        if re.search(r"@|http|\d{5,}|resume|cv\b", line, re.IGNORECASE):
            continue
        # Title-case words, 2-4 tokens
        tokens = line.split()
        if 2 <= len(tokens) <= 4 and all(t[0].isupper() for t in tokens if t.isalpha()):
            return line
    return None


def _extract_email(text: str) -> Optional[str]:
    m = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    return m.group(0) if m else None


def _extract_phone(text: str) -> Optional[str]:
    patterns = [
        r"\+?\d[\d\s\-().]{8,16}\d",
    ]
    m = re.search(patterns[0], text)
    if m:
        phone = re.sub(r"[\s]", "-", m.group(0).strip())
        return phone
    return None


def _extract_experience_years(text: str) -> Optional[int]:
    # Pattern 1: explicit mention "5 years of experience"
    m = re.search(
        r"(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp\b)",
        text,
        re.IGNORECASE,
    )
    if m:
        return int(m.group(1))

    # Pattern 2: count year ranges (e.g., "2019 – 2024", "Jan 2020 - Present")
    year_ranges = re.findall(
        r"\b(20\d{2}|19\d{2})\s*[-–—]\s*(20\d{2}|19\d{2}|[Pp]resent|[Cc]urrent)\b",
        text,
    )
    if year_ranges:
        import datetime
        current_year = datetime.datetime.now().year
        total = 0
        for start, end in year_ranges:
            try:
                s = int(start)
                e = current_year if end.lower() in ("present", "current") else int(end)
                total += max(0, e - s)
            except ValueError:
                pass
        return total if total > 0 else None

    return None


# ── Utility Bill extraction ──────────────────────────────────────────────────

def extract_utility_bill(text: str) -> dict:
    return {
        "account_number": _extract_account_number(text),
        "date":           _extract_date(text),
        "usage_kwh":      _extract_usage_kwh(text),
        "amount_due":     _extract_amount_due(text),
    }


def _extract_account_number(text: str) -> Optional[str]:
    patterns = [
        r"Account\s*(?:No\.?|Number|#)[\s:]*([A-Z0-9\-]{4,20})",
        r"Acct\.?\s*#?[\s:]*([A-Z0-9\-]{4,20})",
        r"Customer\s*(?:No\.?|ID)[\s:]*([A-Z0-9\-]{4,20})",
    ]
    return _first_match(patterns, text)


def _extract_usage_kwh(text: str) -> Optional[float]:
    patterns = [
        r"(?:Total\s*)?(?:Energy\s*)?[Uu]sage[\s:]*(\d+\.?\d*)\s*[kK][wW][hH]",
        r"(\d+\.?\d*)\s*[kK][wW][hH]\s*(?:used|consumed|total)",
        r"[Uu]nits?\s*[Cc]onsumed[\s:]*(\d+\.?\d*)",
    ]
    raw = _first_match(patterns, text)
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    return None


def _extract_amount_due(text: str) -> Optional[float]:
    patterns = [
        r"(?:Amount|Balance|Total)\s*[Dd]ue[\s:$£€]*(\d[\d,]*\.?\d*)",
        r"[Pp]lease\s*[Pp]ay[\s:$£€]*(\d[\d,]*\.?\d*)",
        r"[Tt]otal\s*[Pp]ayable[\s:$£€]*(\d[\d,]*\.?\d*)",
    ]
    raw = _first_match(patterns, text)
    if raw:
        try:
            return float(raw.replace(",", ""))
        except ValueError:
            pass
    return None


# ── Dispatcher ───────────────────────────────────────────────────────────────

def extract_fields(doc: dict) -> dict:
    """
    Extract structured fields based on document class.
    Adds extracted fields directly to the doc dict.
    """
    doc_class = doc.get("class", "Unclassifiable")
    text = doc.get("text", "")

    if doc_class == "Invoice":
        doc.update(extract_invoice(text))
    elif doc_class == "Resume":
        doc.update(extract_resume(text))
    elif doc_class == "Utility Bill":
        doc.update(extract_utility_bill(text))
    # Other / Unclassifiable → no extraction required per spec

    return doc


def extract_all(docs: list[dict]) -> list[dict]:
    """Extract fields for all classified documents."""
    print("[Extractor] Extracting structured fields...")
    for doc in docs:
        extract_fields(doc)
        print(f"  {doc['filename']:40s} [{doc['class']}]")
    print()
    return docs


# ── Utility ───────────────────────────────────────────────────────────────────

def _first_match(patterns: list[str], text: str) -> Optional[str]:
    """Return the first regex match from a list of patterns."""
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).strip()
    return None