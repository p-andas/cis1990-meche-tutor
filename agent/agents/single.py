"""Single-agent system (F3 comparison): ONE LLM with ALL tools, no handoffs.

The model decides itself when to call kb_search, wikipedia and python_exec, in a loop of at most
MAX_STEPS model turns. Same model as the Explainer, same format spec + footer contract.
No Orchestrator plan, no separate Critic: verification happens only if the model chooses to run python_exec.
"""
import json
import time
import traceback

from google.genai import types

from agent import config, llm
from agent.agents.explainer import CONTRACT, load_spec
from agent.fields import parse_fields
from agent.state import RunState
from agent.tools.kb_search import kb_search
from agent.tools.python_exec import python_exec
from agent.tools.wikipedia import wikipedia

TOOL_GUIDE = """

=== TOOLS ===
You may call tools before answering:
- kb_search(query): search the student's course notes (MEAM 2020 thermal-fluids, MEAM 2100 statics). Use first.
- wikipedia(query): search Wikipedia when the course notes do not cover the topic.
- python_exec(code): run Python to check a numeric answer. `ureg`, `Q_` (pint) and `math` are predefined;
  print('RESULT:', quantity).
Cite excerpts by the chunk_id each tool returns. When done, write the final answer with the footer.
"""

_STR = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
TOOLS = types.Tool(function_declarations=[
    types.FunctionDeclaration(name="kb_search", description="Search the course notes.", parameters_json_schema=_STR),
    types.FunctionDeclaration(name="wikipedia", description="Search Wikipedia.", parameters_json_schema=_STR),
    types.FunctionDeclaration(name="python_exec", description="Run a short Python/pint calculation.",
                              parameters_json_schema={"type": "object", "properties": {"code": {"type": "string"}},
                                                      "required": ["code"]}),
])


def _excerpts(result: dict) -> dict:
    """Trim tool output to what the model needs (keeps token use comparable to the agent)."""
    if "results" not in result:
        return result
    return {"results": [{"chunk_id": h["chunk_id"], "source": h["source"], "page": h.get("page"),
                         "text": h["text"]} for h in result["results"]]}


def _run_tool(state: RunState, name: str, args: dict) -> dict:
    t0 = time.perf_counter()
    if name == "kb_search":
        out = _excerpts(kb_search(args.get("query", "")))
    elif name == "wikipedia":
        out = _excerpts(wikipedia(args.get("query", "")))
    elif name == "python_exec":
        out = python_exec(args.get("code", ""))
    else:
        out = {"error": f"unknown tool {name}"}
    for h in out.get("results", []):          # remember what was supplied, for citation checks/grading
        state.sources.append(h)
    state.log("tool", agent="single", tool=name, args=args, ok="error" not in out, error=out.get("error"),
              n=len(out.get("results", [])), latency_s=round(time.perf_counter() - t0, 2))
    return out


def run(request: str, style: str = "revision2") -> RunState:
    state = RunState(request=request, style=style)
    cfg = llm.config_for(system=CONTRACT + load_spec(style) + TOOL_GUIDE, temperature=0.3, tools=[TOOLS])
    contents = [types.Content(role="user", parts=[types.Part(text=f"REQUEST:\n{request}")])]
    t0 = time.perf_counter()
    try:
        while True:
            if state.step_count >= config.MAX_STEPS:
                state.status = "max_steps"
                state.errors.append(f"stopped: MAX_STEPS={config.MAX_STEPS} reached")
                break
            state.step_count += 1
            state.log("step", agent="single", n=state.step_count)
            print(f"  [{state.step_count}/{config.MAX_STEPS}] single", flush=True)
            resp = llm.call(contents, cfg, "single", state.trace, log_input=f"turn {state.step_count}")
            calls = resp.function_calls or []
            if not calls:                                       # no tool requested → final answer
                state.draft = resp.text or ""
                state.fields = parse_fields(state.draft)
                state.status = "answered" if state.fields else "format_failure"
                break
            contents.append(resp.candidates[0].content)         # keep the model turn (incl. thought signatures)
            parts = [types.Part.from_function_response(name=c.name, response=_run_tool(state, c.name, dict(c.args or {})))
                     for c in calls]
            contents.append(types.Content(role="user", parts=parts))
    except llm.LLMError as e:
        state.status = "error"
        state.errors.append(str(e))
    except Exception as e:
        state.status = "error"
        state.errors.append(f"internal error: {type(e).__name__}: {e}")
        state.log("exception", traceback=traceback.format_exc())
    state.log("run_end", status=state.status, wall_s=round(time.perf_counter() - t0, 2))
    return state


if __name__ == "__main__":                                     # quick manual check
    s = run("What is the average shear stress when a 50 mm punch goes through a 10 mm plate with 100 kN?")
    print(json.dumps({"status": s.status, "fields": s.fields, "steps": s.step_count}, indent=1))
