"""
api.py — FastAPI REST API for DocSense.

Endpoints:
  POST /query          → RAG query → answer + sources
  GET  /documents      → list all indexed documents
  POST /documents/add  → upload + ingest a new document
  DELETE /documents/{filename} → remove a document from index
  GET  /health         → health check
"""

import json
import shutil
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import DOCUMENTS_DIR, OUTPUT_JSON, ALLOWED_ORIGINS, SUPPORTED_EXTENSIONS, OLLAMA_MODEL
from document_loader import load_document
from classifier import classify_document
from extractor import extract_fields
from vector_store import (
    add_document,
    delete_document,
    list_indexed_documents,
    reset_collection,
)
from rag_pipeline import answer_query
from llm_engine import check_ollama_available

# ── App setup ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="DocSense API",
    description="Local AI document intelligence — classification, extraction & RAG",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response models ─────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str

class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    has_context: bool


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Check if API and Ollama are running."""
    ollama_ok = check_ollama_available()
    return {
        "status": "ok",
        "ollama": "connected" if ollama_ok else "unavailable",
        "model": OLLAMA_MODEL,
    }


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    """
    Main RAG endpoint.
    Retrieves relevant document chunks and generates a grounded answer.
    """
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        result = answer_query(req.query)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    return result


@app.get("/documents")
def get_documents():
    """List all documents currently indexed in ChromaDB."""
    return {"documents": list_indexed_documents()}


@app.post("/documents/add")
async def add_new_document(file: UploadFile = File(...)):
    """
    Upload a new document (PDF, TXT, DOCX), process it, and add to index.
    Also updates output.json.
    """
    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    # Save to documents folder
    save_path = DOCUMENTS_DIR / file.filename
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Process
    doc = load_document(save_path)
    if not doc:
        raise HTTPException(status_code=422, detail="Could not extract text from file.")

    classify_document(doc)
    extract_fields(doc)

    # Replace old vectors when re-uploading a file with the same name.
    delete_document(doc["filename"])
    n_chunks = add_document(doc)

    # Update output.json
    _update_output_json(doc)

    return {
        "filename": doc["filename"],
        "class": doc["class"],
        "chunks_added": n_chunks,
        "message": "Document successfully added to index.",
    }


@app.delete("/documents/{filename}")
def remove_document(filename: str):
    """Remove a document from the vector index (does not delete the file)."""
    n_deleted = delete_document(filename)
    if n_deleted == 0:
        raise HTTPException(status_code=404, detail=f"'{filename}' not found in index.")
    return {"filename": filename, "chunks_deleted": n_deleted}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _update_output_json(doc: dict) -> None:
    """Append or update a document entry in output.json."""
    output = {}
    if OUTPUT_JSON.exists():
        try:
            output = json.loads(OUTPUT_JSON.read_text())
        except json.JSONDecodeError:
            output = {}

    # Build the clean output entry (only spec fields)
    entry = {"class": doc.get("class")}
    doc_class = doc.get("class")
    if doc_class == "Invoice":
        for key in ["invoice_number", "date", "company", "total_amount"]:
            entry[key] = doc.get(key)
    elif doc_class == "Resume":
        for key in ["name", "email", "phone", "experience_years"]:
            entry[key] = doc.get(key)
    elif doc_class == "Utility Bill":
        for key in ["account_number", "date", "usage_kwh", "amount_due"]:
            entry[key] = doc.get(key)

    output[doc["filename"]] = entry
    OUTPUT_JSON.write_text(json.dumps(output, indent=2, ensure_ascii=False))