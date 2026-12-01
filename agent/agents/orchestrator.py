"""Orchestrator: plans the run, routes between agents, enforces MAX_STEPS and the revision limit.

    plan → researcher → (explainer → critic) × up to 1 + MAX_REVISIONS → update concept store
"""
import datetime
import json
import re
import time
import traceback

from agent import config, llm
from agent.agents import critic, explainer, researcher
from agent.memory import store
from agent.state import RunState

PLAN_SYSTEM = """You plan runs for a mechanical-engineering tutor. Return JSON only:
{"concept": "<short lowercase noun phrase naming the main concept>",
 "task": "teach" | "solve",
 "search_query": "<query to find the relevant pages in course notes>",
 "prereqs": ["<up to 3 lowercase prerequisite concepts>"],
 "needs_external": <true if the question needs facts unlikely to be in undergraduate
                    statics/strength-of-materials or intro thermal-fluids course notes, else false>}"""


class StopRun(Exception):
    """Raised when the step budget is exhausted."""


def _step(state: RunState, agent: str) -> None:
    if state.step_count >= config.MAX_STEPS:
        raise StopRun
    state.step_count += 1
    state.log("step", agent=agent, n=state.step_count)
    print(f"  [{state.step_count}/{config.MAX_STEPS}] {agent}", flush=True)


def plan(state: RunState) -> None:
    fallback = {"concept": state.request[:60].lower(), "task": "teach", "search_query": state.request,
                "prereqs": [], "needs_external": False}
    raw = llm.generate(f"REQUEST: {state.request}", system=PLAN_SYSTEM, agent="orchestrator",
                       trace=state.trace, temperature=0.0, json_mode=True)
    try:
        p = json.loads(raw)
        state.plan = {**fallback, **{k: p[k] for k in fallback if k in p}}
    except (json.JSONDecodeError, TypeError):
        state.errors.append("plan was not valid JSON; using fallback plan")
        state.plan = fallback


def _final_status(state: RunState) -> str:
    if state.fields is None:
        return "format_failure"
    last = state.critic_verdicts[-1] if state.critic_verdicts else {}
    if not last.get("passed"):
        return "critic_failed"            # still delivered, but flagged
    return "unverified" if last.get("numeric_check") == "error" else "passed"


def run(request: str, style: str = "revision2") -> RunState:
    state = RunState(request=request, style=style)
    t0 = time.perf_counter()
    try:
        _step(state, "orchestrator")
        plan(state)
        _step(state, "researcher")
        researcher.run(state)
        feedback = None
        for _ in range(1 + config.MAX_REVISIONS):
            _step(state, "explainer")
            explainer.run(state, feedback)
            _step(state, "critic")
            verdict = critic.run(state)
            state.critic_verdicts.append(verdict)
            state.log("verdict", agent="critic", **verdict)
            if verdict["passed"]:
                break
            feedback = verdict["issues"]
        state.status = _final_status(state)
    except StopRun:
        state.status = "max_steps"
        state.errors.append(f"stopped: MAX_STEPS={config.MAX_STEPS} reached")
    except llm.LLMError as e:
        state.status = "error"
        state.errors.append(str(e))
    except Exception as e:                                   # never show a stack trace to the user …
        state.status = "error"
        state.errors.append(f"internal error: {type(e).__name__}: {e}")
        state.log("exception", traceback=traceback.format_exc())   # … but keep it in the trace

    if state.draft and state.plan.get("concept"):
        entry = store.mark_seen(state.plan["concept"], state.plan.get("prereqs", []))
        state.log("memory", concept=state.plan["concept"], entry=entry)
    state.log("run_end", status=state.status, wall_s=round(time.perf_counter() - t0, 2))
    return state


def save_trace(state: RunState) -> str:
    config.TRACES_DIR.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", state.request.lower())[:40].strip("-")
    path = config.TRACES_DIR / f"{datetime.datetime.now():%Y%m%d-%H%M%S}_{slug}.jsonl"
    header = {"type": "run", "request": state.request, "style": state.style, "status": state.status,
              "plan": state.plan, "fields": state.fields, "errors": state.errors,
              "steps": state.step_count, "sources": [s["chunk_id"] for s in state.sources]}
    with path.open("w", encoding="utf-8") as fh:
        for event in [header, *state.trace]:
            fh.write(json.dumps(event, default=str) + "\n")
    return str(path.relative_to(config.ROOT))


def summary(state: RunState) -> dict:
    calls = [e for e in state.trace if e["type"] == "llm"]
    end = next((e for e in state.trace if e["type"] == "run_end"), {})
    return {
        "agents": [e["agent"] for e in state.trace if e["type"] == "step"],
        "steps": f"{state.step_count}/{config.MAX_STEPS}",
        "llm_calls": len(calls),
        "tokens_in": sum(c.get("tokens_in") or 0 for c in calls),
        "tokens_out": sum(c.get("tokens_out") or 0 for c in calls),
        "tokens_thinking": sum(c.get("tokens_thinking") or 0 for c in calls),
        "llm_latency_s": round(sum(c["latency_s"] for c in calls), 1),
        "wall_s": end.get("wall_s"),
    }
