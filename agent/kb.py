"""Tiny persisted vector index: index/embeddings.npy + index/chunks.json.

Row i of the matrix is the embedding of chunks[i]. Search = cosine similarity.
"""
import json

import numpy as np

from agent import config

EMB_PATH = config.INDEX_DIR / "embeddings.npy"
CHUNKS_PATH = config.INDEX_DIR / "chunks.json"


def save(chunks: list[dict], vectors: list[list[float]]) -> None:
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors — refusing to save a misaligned index")
    config.INDEX_DIR.mkdir(exist_ok=True)
    mat = np.asarray(vectors, dtype=np.float32)
    mat /= np.linalg.norm(mat, axis=1, keepdims=True)   # normalise once → dot product = cosine
    np.save(EMB_PATH, mat)
    CHUNKS_PATH.write_text(json.dumps(chunks, indent=1), encoding="utf-8")


def load() -> tuple[list[dict], np.ndarray]:
    if not CHUNKS_PATH.exists():
        return [], np.zeros((0, 0), dtype=np.float32)
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    return chunks, np.load(EMB_PATH)


def search(query_vec: list[float], k: int = config.TOP_K) -> list[dict]:
    chunks, mat = load()
    if not chunks:
        return []
    q = np.asarray(query_vec, dtype=np.float32)
    q /= np.linalg.norm(q)
    scores = mat @ q
    top = np.argsort(-scores)[:k]
    return [{**chunks[i], "score": round(float(scores[i]), 3)} for i in top]


def chunk_ids() -> set[str]:
    """All valid chunk_ids — the Critic uses this to check citations exist."""
    chunks, _ = load()
    return {c["chunk_id"] for c in chunks}
