"""
vector_store.py — ChromaDB interface for DocSense.

Responsibilities:
  1. Initialize / load persistent ChromaDB collection
  2. Chunk documents using RecursiveCharacterTextSplitter
  3. Embed chunks with SentenceTransformers (all-MiniLM-L6-v2)
  4. Add / delete / query chunks
  5. Expose MMR-based retrieval for the RAG pipeline

ChromaDB persists to disk at CHROMA_DIR.
No external servers required — it's a pure Python embedded database.
"""

import uuid
from pathlib import Path
import chromadb
from chromadb import Settings
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import (
    CHROMA_DIR, CHROMA_COLLECTION, DOCUMENTS_DIR,
    EMBED_MODEL, CHUNK_SIZE, CHUNK_OVERLAP, TOP_K, MMR_LAMBDA,
)
from classifier import CLASS_KEYWORDS, _keyword_score


# ── Singleton embedding model ─────────────────────────────────────────────────
_embedder: SentenceTransformer | None = None


def _get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        print("[VectorStore] Loading embedding model...")
        _embedder = SentenceTransformer(EMBED_MODEL)
        print("[VectorStore] Embedder ready.")
    return _embedder


# ── ChromaDB client ───────────────────────────────────────────────────────────
# NOTE: chromadb.PersistentClient is a callable factory in some versions,
# not a runtime type, so avoid using it in variable annotations.
_chroma_client = None
_collection = None


def _get_collection():
    global _chroma_client, _collection
    if _collection is None:
        _chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
        _collection = _chroma_client.get_or_create_collection(
            name=CHROMA_COLLECTION,
            metadata={"hnsw:space": "cosine"},   # cosine similarity
        )
    return _collection


# ── Splitter ──────────────────────────────────────────────────────────────────
_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    length_function=len,
    separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""],
)


# ── Public API ────────────────────────────────────────────────────────────────

def add_document(doc: dict) -> int:
    """
    Chunk, embed, and add a document to ChromaDB.

    Args:
        doc: document dict with at minimum 'filename', 'text', 'class'

    Returns:
        Number of chunks added.
    """
    collection = _get_collection()
    embedder = _get_embedder()

    chunks = _splitter.split_text(doc["text"])
    if not chunks:
        return 0

    ids = [f"{doc['filename']}::{i}::{uuid.uuid4().hex[:8]}" for i in range(len(chunks))]
    embeddings = embedder.encode(chunks, show_progress_bar=False).tolist()
    metadatas = [
        {
            "filename": doc["filename"],
            "doc_class": doc.get("class", "Unknown"),
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=chunks,
        metadatas=metadatas,
    )
    return len(chunks)


def add_all_documents(docs: list[dict]) -> None:
    """Add multiple documents. Skips already-indexed files."""
    collection = _get_collection()
    existing_sources = _get_indexed_filenames(collection)

    print("[VectorStore] Indexing chunks...")
    total_chunks = 0
    for doc in docs:
        if doc["filename"] in existing_sources:
            print(f"  [SKIP] {doc['filename']}  (already indexed)")
            continue
        n = add_document(doc)
        total_chunks += n
        print(f"  [+] {doc['filename']:40s} → {n} chunks")

    print(f"[VectorStore] Total new chunks indexed: {total_chunks}\n")


def delete_document(filename: str) -> int:
    """
    Remove all chunks belonging to a specific file.
    Returns number of chunks deleted.
    """
    collection = _get_collection()
    results = collection.get(where={"filename": filename})
    if not results["ids"]:
        return 0
    collection.delete(ids=results["ids"])
    return len(results["ids"])


def reset_collection() -> None:
    """
    Completely wipe the ChromaDB collection.
    Called before re-ingesting a new dataset.
    """
    global _collection
    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False),
    )
    try:
        client.delete_collection(CHROMA_COLLECTION)
    except Exception:
        pass
    _collection = None
    print("[VectorStore] Collection reset. All chunks deleted.\n")


def query(query_text: str, top_k: int = TOP_K) -> list[dict]:
    """
    Retrieve top-K most relevant chunks using MMR-style retrieval.

    Returns list of dicts:
        [{"text": ..., "filename": ..., "doc_class": ..., "score": ...}, ...]
    """
    collection = _get_collection()
    embedder = _get_embedder()

    if collection.count() == 0:
        return []

    query_embedding = embedder.encode([query_text], show_progress_bar=False).tolist()

    # Fetch more candidates than needed for MMR diversification
    n_candidates = min(top_k * 3, collection.count())
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=n_candidates,
        include=["documents", "metadatas", "distances"],
    )

    candidates = [
        {
            "text": results["documents"][0][i],
            "filename": results["metadatas"][0][i]["filename"],
            "doc_class": _infer_document_class(
                results["metadatas"][0][i]["filename"],
                results["metadatas"][0][i]["doc_class"],
                results["documents"][0][i],
            ),
            "score": 1 - results["distances"][0][i],  # cosine similarity
        }
        for i in range(len(results["documents"][0]))
    ]

    return _mmr_select(query_embedding[0], candidates, top_k)


def list_indexed_documents() -> list[dict]:
    """Return a list of all indexed documents with chunk counts."""
    collection = _get_collection()
    all_meta = collection.get(include=["metadatas"])["metadatas"]

    counts: dict[str, dict] = {}
    for m in all_meta:
        fn = m["filename"]
        if fn not in counts:
            counts[fn] = {
                "filename": fn,
                "doc_class": _infer_document_class(fn, m["doc_class"], _load_source_text(fn)),
                "chunks": 0,
            }
        counts[fn]["chunks"] += 1

    return sorted(counts.values(), key=lambda x: x["filename"])


# ── Internal: MMR selection ───────────────────────────────────────────────────

def _mmr_select(query_vec: list[float], candidates: list[dict], k: int) -> list[dict]:
    """
    Maximal Marginal Relevance (MMR) re-ranking.
    Balances relevance to query vs. diversity among selected chunks.

    λ (MMR_LAMBDA): 1.0 = pure relevance, 0.0 = pure diversity.
    """
    import numpy as np
    from config import MMR_LAMBDA

    if not candidates:
        return []

    embedder = _get_embedder()
    candidate_texts = [c["text"] for c in candidates]
    candidate_embeddings = embedder.encode(
        candidate_texts, show_progress_bar=False, normalize_embeddings=True
    )
    query_norm = np.array(query_vec) / (np.linalg.norm(query_vec) + 1e-10)

    selected_indices = []
    remaining = list(range(len(candidates)))

    for _ in range(min(k, len(candidates))):
        if not remaining:
            break

        # Score = λ * relevance - (1-λ) * max_similarity_to_selected
        best_idx = None
        best_score = -float("inf")

        for i in remaining:
            relevance = float(np.dot(query_norm, candidate_embeddings[i]))
            if selected_indices:
                sim_to_selected = max(
                    float(np.dot(candidate_embeddings[i], candidate_embeddings[j]))
                    for j in selected_indices
                )
            else:
                sim_to_selected = 0.0

            score = MMR_LAMBDA * relevance - (1 - MMR_LAMBDA) * sim_to_selected

            if score > best_score:
                best_score = score
                best_idx = i

        selected_indices.append(best_idx)
        remaining.remove(best_idx)

    return [candidates[i] for i in selected_indices]


# ── Internal utility ──────────────────────────────────────────────────────────

def _get_indexed_filenames(collection) -> set[str]:
    """Return set of filenames already present in the collection."""
    all_meta = collection.get(include=["metadatas"])["metadatas"]
    return {m["filename"] for m in all_meta}


def _load_source_text(filename: str) -> str:
    """Load source document text when available so labels can be normalized."""
    path = DOCUMENTS_DIR / filename
    if not path.exists():
        return ""

    if path.suffix.lower() == ".txt":
        for encoding in ("utf-8", "latin-1", "cp1252"):
            try:
                return path.read_text(encoding=encoding)
            except UnicodeDecodeError:
                continue
        return ""

    try:
        from document_loader import load_document

        loaded = load_document(path)
        return loaded["text"] if loaded else ""
    except Exception:
        return ""


def _infer_document_class(filename: str, stored_class: str, text: str = "") -> str:
    """Prefer a strong keyword-based class over stale stored metadata."""
    if text:
        keyword_scores = {label: _keyword_score(text, patterns) for label, patterns in CLASS_KEYWORDS.items()}
        best_label = max(keyword_scores, key=keyword_scores.__getitem__)
        ranking = sorted(keyword_scores.values(), reverse=True)
        best_score = ranking[0]
        second_score = ranking[1] if len(ranking) > 1 else 0

        if best_score >= 3 and best_score >= second_score + 1:
            return best_label

    lower_name = filename.lower()
    if "resume" in lower_name:
        return "Resume"
    if "invoice" in lower_name:
        return stored_class if stored_class in {"Invoice", "Utility Bill"} else "Invoice"
    if "utility" in lower_name or "bill" in lower_name:
        return "Utility Bill"
    if "contract" in lower_name or "agreement" in lower_name:
        return "Other"

    return stored_class