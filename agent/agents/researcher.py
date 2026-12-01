"""Researcher: finds excerpts for the request. Tools: kb_search (course PDFs), wikipedia.

Rule: always search the course notes; also search Wikipedia when the best course-notes match is weak
(similarity < WIKI_THRESHOLD) or the Orchestrator's plan says outside facts are needed.
Deterministic — no LLM call — so it is fast and reproducible.
"""
import time

from agent import config
from agent.state import RunState
from agent.tools.kb_search import kb_search
from agent.tools.wikipedia import wikipedia

FIELDS = ("chunk_id", "source", "page", "course", "score", "similarity", "text", "url")


def _tool(state: RunState, name: str, fn, query: str, **why) -> dict:
    t0 = time.perf_counter()
    result = fn(query)
    state.log("tool", agent="researcher", tool=name, query=query, ok="results" in result,
              n=len(result.get("results", [])), error=result.get("error"),
              latency_s=round(time.perf_counter() - t0, 2), **why)
    if "error" in result:
        state.errors.append(result["error"])     # carry on with whatever else we have
    return result


def run(state: RunState) -> None:
    if not config.RETRIEVAL_ENABLED:                 # F1 ablation: answer from the model's own knowledge
        state.log("tool", agent="researcher", tool="none", ok=True, reason="retrieval disabled")
        state.sources = []
        return
    query = state.plan.get("search_query") or state.request
    kb_result = _tool(state, "kb_search", kb_search, query)
    sources = kb_result.get("results", [])

    top = kb_result.get("top_similarity") or 0.0
    if "backup" in kb_result:                        # BM25 backup has no similarity → rely on the plan only
        state.errors.append(f"course search: {kb_result['backup']}")
        top = config.WIKI_THRESHOLD
    if top < config.WIKI_THRESHOLD or state.plan.get("needs_external"):
        why = {"reason": f"kb top similarity {top:.3f} < {config.WIKI_THRESHOLD}"
               if top < config.WIKI_THRESHOLD else "plan.needs_external"}
        sources = sources + _tool(state, "wikipedia", wikipedia, query, **why).get("results", [])

    state.sources = [{k: s.get(k) for k in FIELDS} for s in sources]
