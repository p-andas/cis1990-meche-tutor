"""Tool: semantic search over the ingested course PDFs. Used only by the Researcher."""
from agent import config, kb, llm


def kb_search(query: str, k: int = config.TOP_K) -> dict:
    """Returns {"results": [...]} or {"error": "..."} — never raises."""
    try:
        qvec = llm.embed([query], task_type="RETRIEVAL_QUERY")[0]
        hits = kb.search(qvec, k=k)
    except Exception as e:
        return {"error": f"kb_search failed: {e}"}
    if not hits:
        return {"error": "index is empty — run: python ingest.py data/*.pdf"}
    return {"results": hits}
