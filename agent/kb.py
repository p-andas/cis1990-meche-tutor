"""Tiny persisted vector index: index/embeddings.npy + index/chunks.json.

Row i of the matrix is the embedding of chunks[i].
Search modes:  "embed"  cosine similarity of Gemini embeddings
               "bm25"   word-matching score (no API call)
               "hybrid" reciprocal-rank fusion of the two rankings
Optional metadata filters: course="MEAM 2100", source="<file>.pdf".
"""
import json
import math
import re
from collections import Counter

import numpy as np

from agent import config

EMB_PATH = config.INDEX_DIR / "embeddings.npy"
CHUNKS_PATH = config.INDEX_DIR / "chunks.json"
RRF_K = 60          # standard reciprocal-rank-fusion constant: score = 1/(60 + rank)


def chunk_text(text: str, size: int = config.CHUNK_CHARS, overlap: int = config.CHUNK_OVERLAP) -> list[str]:
    """Split text into ~size-char windows, breaking at whitespace where possible."""
    text = re.sub(r"\s+", " ", text).strip()
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):                      # back up to a space so words aren't cut
            space = text.rfind(" ", start + size // 2, end)
            end = space if space != -1 else end
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap
    return [c for c in chunks if len(c) > 40]    # drop near-empty fragments


def _unit(mat) -> np.ndarray:
    mat = np.asarray(mat, dtype=np.float32)
    return mat / np.linalg.norm(mat, axis=-1, keepdims=True)


def cosine_rank(query_vec, vectors, k: int) -> list[tuple[int, float]]:
    """(index, score) of the k vectors most similar to query_vec."""
    scores = _unit(vectors) @ _unit(query_vec)
    return [(int(i), float(scores[i])) for i in np.argsort(-scores)[:k]]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def bm25_scores(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    """Okapi BM25: rewards query words that are rare overall but frequent in the passage."""
    toks = [Counter(tokenize(d)) for d in docs]
    lengths = np.array([sum(t.values()) for t in toks], dtype=float)
    avgdl = lengths.mean() if len(docs) else 1.0
    df = Counter(w for t in toks for w in t)                      # documents containing each word
    scores = np.zeros(len(docs))
    for w in set(tokenize(query)):
        if w not in df:
            continue
        idf = math.log((len(docs) - df[w] + 0.5) / (df[w] + 0.5) + 1)
        tf = np.array([t[w] for t in toks], dtype=float)
        scores += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths / avgdl))
    return scores


def save(chunks: list[dict], vectors: list[list[float]]) -> None:
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} vectors — refusing to save a misaligned index")
    config.INDEX_DIR.mkdir(exist_ok=True)
    np.save(EMB_PATH, _unit(vectors))                     # normalise once → dot product = cosine
    CHUNKS_PATH.write_text(json.dumps(chunks, indent=1), encoding="utf-8")


def load() -> tuple[list[dict], np.ndarray]:
    if not CHUNKS_PATH.exists():
        return [], np.zeros((0, 0), dtype=np.float32)
    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    return chunks, np.load(EMB_PATH)


def search(query_vec=None, k: int = config.TOP_K, query_text: str = "", mode: str = "embed",
           course: str | None = None, source: str | None = None) -> list[dict]:
    """Top-k chunks. Each result carries "score" (rank score) and "similarity" (embedding cosine, if computed)."""
    chunks, mat = load()
    keep = [i for i, c in enumerate(chunks)                               # metadata filter first
            if (course is None or c["course"] == course) and (source is None or c["source"] == source)]
    if not keep:
        return []
    sim = mat[keep] @ _unit(query_vec) if query_vec is not None else None
    if mode == "embed":
        score = sim
    elif mode == "bm25":
        score = bm25_scores(query_text, [chunks[i]["text"] for i in keep])
    elif mode == "hybrid":
        bm = bm25_scores(query_text, [chunks[i]["text"] for i in keep])
        rank_e = np.argsort(np.argsort(-sim))                             # 0 = best
        rank_b = np.argsort(np.argsort(-bm))
        score = 1 / (RRF_K + rank_e) + 1 / (RRF_K + rank_b)
    else:
        raise ValueError(f"unknown search mode {mode!r}")
    top = np.argsort(-score)[:k]
    return [{**chunks[keep[j]], "score": round(float(score[j]), 4),
             "similarity": None if sim is None else round(float(sim[j]), 3)} for j in top]


def chunk_ids() -> set[str]:
    """All valid chunk_ids — the Critic uses this to check citations exist."""
    chunks, _ = load()
    return {c["chunk_id"] for c in chunks}
