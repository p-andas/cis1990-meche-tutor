"""Baseline system: fixed retrieve-then-answer pipeline (one LLM call).

    request → Researcher retrieval (kb_search + same Wikipedia rule) → ONE Explainer call → answer

Why this baseline (handout §4.2: "the strongest simple alternative"):
- It is what a student would build first: standard RAG with a good prompt.
- It gets exactly the same information and resources as the agent: the same course index, the same
  Wikipedia rule, the same model (GEN_MODEL), the same revision2 format spec and footer contract.
- It drops only what the multi-agent design adds: the Orchestrator's plan (search query, prereqs,
  needs_external) and the Critic's checks and revisions.
So agent-vs-baseline measures whether planning + verification are worth their extra calls.
"""
import time
import traceback

from agent import llm
from agent.agents import explainer, researcher
from agent.state import RunState


def run(request: str, style: str = "revision2") -> RunState:
    state = RunState(request=request, style=style)
    state.plan = {"concept": None, "task": None, "search_query": request, "prereqs": [], "needs_external": False}
    t0 = time.perf_counter()
    try:
        state.step_count = 2
        researcher.run(state)
        explainer.run(state)
        state.status = "answered" if state.fields else "format_failure"
    except llm.LLMError as e:
        state.status = "error"
        state.errors.append(str(e))
    except Exception as e:
        state.status = "error"
        state.errors.append(f"internal error: {type(e).__name__}: {e}")
        state.log("exception", traceback=traceback.format_exc())
    state.log("run_end", status=state.status, wall_s=round(time.perf_counter() - t0, 2))
    return state
