"""Tool: search over the ingested course PDFs. Used only by the Researcher (and the single agent)."""
from agent import config, faults, kb, llm


def kb_search(query: str, k: int = config.TOP_K, mode: str = config.RETRIEVAL_MODE,
              course: str | None = None, source: str | None = None) -> dict:
    """Returns {"results": [...], "top_similarity": float} or {"error": "..."} — never raises."""
    try:
        if "kb_raise" in faults.ACTIVE:
            raise RuntimeError("injected fault: index read failed")
        backup = None
        try:
            qvec = None if mode == "bm25" else llm.embed([query], task_type="RETRIEVAL_QUERY")[0]
        except llm.LLMError as e:
            if "per day" not in str(e).lower():
                raise
            qvec, mode, backup = None, "bm25", "embedding quota used up → BM25 word search"   # no API needed
        hits = kb.search(qvec, k=k, query_text=query, mode=mode, course=course, source=source)
    except Exception as e:
        return {"error": f"kb_search failed: {type(e).__name__}: {e}"}
    if not hits:
        return {"error": "no matching chunks (index empty or filter too narrow) — run: python ingest.py data/*.pdf"}
    sims = [h["similarity"] for h in hits if h["similarity"] is not None]
    return {"results": hits, "top_similarity": max(sims) if sims else None, **({"backup": backup} if backup else {})}
