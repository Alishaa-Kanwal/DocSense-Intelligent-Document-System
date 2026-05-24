"""
config.py — Loads all configuration from .env file.
Never hardcode secrets or paths here.
"""

import os
from pathlib import Path

try:
	from dotenv import load_dotenv
except Exception:
	load_dotenv = None

# Load .env from the backend folder
if load_dotenv is not None:
	load_dotenv(Path(__file__).parent / ".env")


def _csv_env(name: str, default: list[str]) -> list[str]:
	raw_value = os.getenv(name)
	if not raw_value:
		return default
	values = [item.strip() for item in raw_value.split(",") if item.strip()]
	return values or default


def _set_env(name: str, default: set[str]) -> set[str]:
	return set(_csv_env(name, sorted(default)))

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR       = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR  = Path(os.getenv("DOCUMENTS_DIR", str(BASE_DIR / "documents")))
CHROMA_DIR     = Path(os.getenv("CHROMA_DIR",    str(BASE_DIR / "chroma_db")))
OUTPUT_JSON    = Path(os.getenv("OUTPUT_JSON",   str(BASE_DIR / "output.json")))

# ── API ──────────────────────────────────────────────────────────────────────
ALLOWED_ORIGINS = _csv_env("ALLOWED_ORIGINS", ["http://localhost:3000"])

# ── ChromaDB ─────────────────────────────────────────────────────────────────
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "docsense_chunks")

# ── Embedding model ───────────────────────────────────────────────────────────
EMBED_MODEL = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")

# ── Classification model ──────────────────────────────────────────────────────
NLI_MODEL       = os.getenv("NLI_MODEL", "cross-encoder/nli-deberta-v3-small")
DOC_CLASSES     = _csv_env("DOC_CLASSES", ["Invoice", "Resume", "Utility Bill", "Other"])
SCORE_THRESHOLD = float(os.getenv("SCORE_THRESHOLD", "0.35"))

# ── Chunking ──────────────────────────────────────────────────────────────────
CHUNK_SIZE    = int(os.getenv("CHUNK_SIZE",    "512"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "64"))

# ── Retrieval ─────────────────────────────────────────────────────────────────
TOP_K      = int(os.getenv("TOP_K",       "5"))
MMR_LAMBDA = float(os.getenv("MMR_LAMBDA", "0.7"))

# ── Ollama LLM ────────────────────────────────────────────────────────────────
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL",    "phi3:mini")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
LLM_MAX_TOKENS  = int(os.getenv("LLM_MAX_TOKENS",    "1024"))

# ── Supported extensions ──────────────────────────────────────────────────────
SUPPORTED_EXTENSIONS = _set_env("SUPPORTED_EXTENSIONS", {".pdf", ".txt", ".docx"})