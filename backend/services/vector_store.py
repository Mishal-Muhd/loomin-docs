"""
Vector store — FAISS index with sentence-transformers (all-MiniLM-L6-v2)
Air-gapped: model loaded from local path, no internet required.
"""

import json
import logging
import os
import pickle
import re
from pathlib import Path
from typing import List, Tuple

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# Paths
VECTOR_DIR = Path("/mnt/uploads/.vector_store")
INDEX_PATH = VECTOR_DIR / "faiss.index"
META_PATH  = VECTOR_DIR / "metadata.pkl"

# Local model path (sideloaded in air-gapped env)
MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
LOCAL_MODEL_PATH = Path(os.getenv("LOCAL_MODEL_DIR", "/models/embeddings")) / MODEL_NAME

_model: SentenceTransformer = None
_index: faiss.IndexFlatL2  = None
_metadata: List[dict]       = []   # [{chunk, source, file_id, user_id, start_char}]

CHUNK_SIZE    = 512
CHUNK_OVERLAP = 64
EMBED_DIM     = 384   # all-MiniLM-L6-v2


def init_vector_store():
    global _model, _index, _metadata
    VECTOR_DIR.mkdir(parents=True, exist_ok=True)

    # Load embedding model (prefer local path for air-gapped)
    model_path = str(LOCAL_MODEL_PATH) if LOCAL_MODEL_PATH.exists() else MODEL_NAME
    logger.info("Loading embedding model from: %s", model_path)
    _model = SentenceTransformer(model_path)

    # Load or create FAISS index
    if INDEX_PATH.exists() and META_PATH.exists():
        logger.info("Loading existing FAISS index.")
        _index = faiss.read_index(str(INDEX_PATH))
        with open(META_PATH, "rb") as f:
            _metadata = pickle.load(f)
        logger.info("Loaded %d chunks.", len(_metadata))
    else:
        logger.info("Creating new FAISS index.")
        _index = faiss.IndexFlatL2(EMBED_DIM)
        _metadata = []
        _save()


def _save():
    faiss.write_index(_index, str(INDEX_PATH))
    with open(META_PATH, "wb") as f:
        pickle.dump(_metadata, f)


def _chunk_text(text: str, source: str, file_id: str, user_id: str) -> List[dict]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    clean = re.sub(r"\s+", " ", text).strip()
    while start < len(clean):
        end = start + CHUNK_SIZE
        chunk = clean[start:end]
        chunks.append({
            "chunk":      chunk,
            "source":     source,
            "file_id":    file_id,
            "user_id":    user_id,
            "start_char": start,
        })
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


def index_file(text: str, source: str, file_id: str, user_id: str):
    """Chunk, embed, and add a file to the FAISS index."""
    global _metadata
    if not text.strip():
        return

    # Remove existing chunks for this file
    _metadata = [m for m in _metadata if m["file_id"] != file_id]

    chunks = _chunk_text(text, source, file_id, user_id)
    if not chunks:
        return

    texts = [c["chunk"] for c in chunks]
    embeddings = _model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
    embeddings = np.array(embeddings, dtype="float32")

    # Rebuild index (simple approach; for large corpora use IndexIDMap)
    all_meta = _metadata + chunks
    all_texts = [m["chunk"] for m in _metadata] + texts

    new_index = faiss.IndexFlatL2(EMBED_DIM)
    if all_texts:
        all_embeddings = _model.encode(all_texts, show_progress_bar=False, normalize_embeddings=True)
        new_index.add(np.array(all_embeddings, dtype="float32"))

    global _index
    _index    = new_index
    _metadata = all_meta
    _save()
    logger.info("Indexed %d chunks for file %s", len(chunks), file_id)


def remove_file(file_id: str):
    """Remove all chunks for a file and rebuild index."""
    global _index, _metadata
    _metadata = [m for m in _metadata if m["file_id"] != file_id]
    new_index = faiss.IndexFlatL2(EMBED_DIM)
    if _metadata:
        texts = [m["chunk"] for m in _metadata]
        embs  = _model.encode(texts, normalize_embeddings=True)
        new_index.add(np.array(embs, dtype="float32"))
    _index = new_index
    _save()


def retrieve(query: str, user_id: str, top_k: int = 5) -> List[dict]:
    """Retrieve top-k chunks relevant to query, filtered by user."""
    if _index.ntotal == 0:
        return []

    q_emb = _model.encode([query], normalize_embeddings=True)
    q_emb = np.array(q_emb, dtype="float32")

    k     = min(top_k * 3, _index.ntotal)
    D, I  = _index.search(q_emb, k)

    results = []
    for dist, idx in zip(D[0], I[0]):
        if idx < 0 or idx >= len(_metadata):
            continue
        meta = _metadata[idx]
        if meta["user_id"] != user_id:
            continue
        results.append({**meta, "score": float(dist)})
        if len(results) >= top_k:
            break

    return results


def count_tokens_approx(text: str) -> int:
    """Rough token count (4 chars ≈ 1 token)."""
    return len(text) // 4


def get_index_stats() -> dict:
    return {
        "total_chunks": len(_metadata),
        "index_size":   _index.ntotal,
    }
