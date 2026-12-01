"""Critic: checks the Explainer's draft. Tools: python_exec.

Checks, in order:
  1. footer present and parseable
  2. every cited chunk_id exists in the index AND was one of the excerpts supplied
  3. NEEDS_INFO / ANSWER consistent
  4. numeric ANSWER: the LLM writes a pint script from the problem givens, python_exec runs it,
     and Python (not the LLM) compares the result with ANSWER to ±2 %
Returns a verdict dict; issues are fed back to the Explainer as revision instructions.
"""
import re
import time

from agent import config, faults, kb, llm, teach_check
from agent.fields import strip_footer
from agent.state import RunState
from agent.tools.python_exec import python_exec
from agent.units import close, parse_quantity

CODE_SYSTEM = """You are the Critic's calculator. Write a short Python script that INDEPENDENTLY computes
the quantity the PROBLEM asks for, using only values stated in the PROBLEM (do not copy intermediate
numbers from the draft; use the draft only to see which quantity is wanted).
`ureg` (pint UnitRegistry), `Q_` (= ureg.Quantity) and `math` are already defined; you may import numpy.
Attach units to every given, e.g. P = Q_(100, 'kN').
The last line MUST be: print('RESULT:', result)   where result is a pint Quantity.
Output only the code — no markdown fences, no explanation."""


def _code_from(text: str) -> str:
    m = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL)
    return (m.group(1) if m else text).strip()


def _recompute(state: RunState) -> dict:
    """Ask the LLM for a script, run it; one retry with the error message if it fails."""
    prompt = f"PROBLEM:\n{state.request}\n\nDRAFT (for context only):\n{strip_footer(state.draft)[:4000]}"
    for attempt in range(2):
        code = _code_from(llm.generate(prompt, system=CODE_SYSTEM, agent="critic", trace=state.trace,
                                       temperature=0.0))
        t0 = time.perf_counter()
        out = python_exec(code)
        state.log("tool", agent="critic", tool="python_exec", code=code, result=out,
                  ok=out.get("returncode") == 0, error=out.get("error"), latency_s=round(time.perf_counter() - t0, 2))
        result_lines = [ln for ln in out.get("stdout", "").splitlines() if ln.startswith("RESULT:")]
        q = parse_quantity(result_lines[-1].removeprefix("RESULT:")) if result_lines else None
        if q is not None:
            return {"quantity": q, "code": code}
        error = out.get("error") or out.get("stderr") or "no parseable 'RESULT:' line printed"
        prompt += f"\n\nYour previous script failed:\n{code}\n\nError:\n{error[-800:]}\nFix it."
    return {"error": error}


def run(state: RunState) -> dict:
    f = state.fields
    if f is None:
        return {"passed": False, "numeric_check": "skipped",
                "issues": ["Footer missing or malformed. End with exactly the four lines "
                           "ANSWER / CITATIONS / PREREQ_GAPS / NEEDS_INFO."]}
    issues = []

    supplied = {s["chunk_id"] for s in state.sources}       # course chunks + wiki:<title>#<n> excerpts
    valid = kb.chunk_ids() | supplied
    unknown = [c for c in f["citations"] if c not in valid]
    unsupplied = [c for c in f["citations"] if c in valid and c not in supplied]
    if unknown:
        issues.append(f"These cited chunk_ids do not exist: {unknown}. Cite only excerpt ids.")
    if unsupplied:
        issues.append(f"These chunk_ids were not in the excerpts you were given: {unsupplied}.")

    if f["needs_info"] and f["answer"]:
        issues.append("NEEDS_INFO is true but an ANSWER was given; set ANSWER: NONE or NEEDS_INFO: false.")

    verdict = {"numeric_check": "skipped"}
    if f["answer"]:
        given = parse_quantity(f["answer"])
        if given is None:
            issues.append(f"ANSWER {f['answer']!r} is not parseable; write '<number> <unit>', e.g. 63.7 MPa.")
        else:
            try:
                if "critic_llm_fail" in faults.ACTIVE:
                    raise llm.LLMError("injected fault: Critic LLM call failed")
                rc = _recompute(state)
            except llm.LLMError as e:           # can't verify → mark unverified, but keep the answer
                rc = {"error": str(e)}
                state.errors.append(f"critic recompute failed: {e}")
            if "error" in rc:
                verdict.update(numeric_check="error", recompute_error=rc["error"][-300:])
            else:
                ok, why = close(given, rc["quantity"], config.NUMERIC_TOL)
                verdict.update(numeric_check="match" if ok else "mismatch",
                               recomputed=f"{rc['quantity']:~P}", given=f["answer"], detail=why)
                if not ok:
                    issues.append(f"Independent recomputation gives {rc['quantity']:~P}, but ANSWER is "
                                  f"{f['answer']} ({why}). Re-check the calculation and units.")

    if config.STRICT_TEACHING and not f["needs_info"]:       # opt-in: spec format checks → revision issues
        issues += teach_check.issues(state.draft)
    return {"passed": not issues, "issues": issues, **verdict}
