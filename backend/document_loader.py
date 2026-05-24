"""
document_loader.py — Load and clean text from PDF, TXT, and DOCX files.

Design:
  - pdfplumber for PDF (layout-aware, handles tables)
  - python-docx for DOCX
  - plain open() for TXT
  - Returns a uniform dict structure per file
"""

import re
import pdfplumber
import docx as docx
from pathlib import Path
from typing import Optional
from config import SUPPORTED_EXTENSIONS


def load_document(file_path: Path) -> Optional[dict]:
    """
    Load a single document and return a normalized dict.

    Returns:
        {
            "filename": str,
            "path": str,
            "text": str,          # cleaned full text
            "extension": str,
        }
        or None if unsupported / unreadable.
    """
    ext = file_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return None

    text = ""
    try:
        if ext == ".pdf":
            text = _load_pdf(file_path)
        elif ext == ".docx":
            text = _load_docx(file_path)
        elif ext == ".txt":
            text = _load_txt(file_path)
    except Exception as e:
        print(f"  [WARN] Could not read {file_path.name}: {e}")
        return None

    cleaned = _clean_text(text)
    if len(cleaned.strip()) < 20:
        # Almost empty — skip
        return None

    return {
        "filename": file_path.name,
        "path": str(file_path),
        "text": cleaned,
        "extension": ext,
    }


def load_all_documents(folder: Path) -> list[dict]:
    """
    Recursively load all supported documents from a folder.
    Prints a summary table.
    """
    docs = []
    all_files = [
        f for f in folder.rglob("*")
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    print(f"\n[Loader] Found {len(all_files)} files in '{folder}'")

    for fp in all_files:
        doc = load_document(fp)
        if doc:
            docs.append(doc)
            print(f"  ✓  {fp.name}  ({len(doc['text'])} chars)")
        else:
            print(f"  ✗  {fp.name}  (skipped)")

    print(f"[Loader] Successfully loaded {len(docs)} documents.\n")
    return docs


# ── Private helpers ──────────────────────────────────────────────────────────

def _load_pdf(path: Path) -> str:
    """Extract text from PDF using pdfplumber (layout-aware)."""
    pages = []
    with pdfplumber.open(str(path)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text(x_tolerance=2, y_tolerance=2)
            if page_text:
                pages.append(page_text)
    return "\n".join(pages)


def _load_docx(path: Path) -> str:
    """Extract text from DOCX preserving paragraph order."""
    doc = docx.Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _load_txt(path: Path) -> str:
    """Read plain text file with encoding fallback."""
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return ""


def _clean_text(text: str) -> str:
    """
    Normalize whitespace, remove non-printable characters,
    and collapse repeated blank lines.
    """
    # Remove non-printable except newlines/tabs
    text = re.sub(r"[^\x09\x0A\x0D\x20-\x7E\u00A0-\uFFFF]", " ", text)
    # Collapse multiple spaces
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse more than 2 consecutive newlines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()