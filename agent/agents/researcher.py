"""Researcher: finds course excerpts for the request. Tools: kb_search (web_search later).

Deterministic for now — no LLM call — so it is fast and its output is reproducible.
"""
from agent.state import RunState
from agent.tools.kb_search import kb_search


def run(state: RunState) -> None:
    query = state.plan.get("search_query") or state.request
    result = kb_search(query)
    state.log("tool", agent="researcher", tool="kb_search", query=query,
              ok="results" in result, n=len(result.get("results", [])), error=result.get("error"))
    if "error" in result:
        state.errors.append(result["error"])    # carry on: Explainer is told no sources were found
        state.sources = []
        return
    state.sources = [{k: h[k] for k in ("chunk_id", "source", "page", "course", "score", "text")}
                     for h in result["results"]]
