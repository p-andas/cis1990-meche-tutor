"""Grading shared by practice mode (Examiner) and interview mode.

Reference numbers are computed by running the generated pint code in python_exec — never taken from the LLM.
Numeric answers are compared in Python; only conceptual answers are judged by the LLM (and marked as such).
"""
import json
import math
import re
import time

from agent import config, llm
from agent.tools.python_exec import python_exec
from agent.units import close, parse_quantity

CONCEPT_GRADER = """You grade a student's short answer against a rubric. Return JSON only:
{"correct": true|false, "feedback": "<one or two sentences>", "misconception": "<short phrase, or empty>"}
Mark correct only if the answer covers the rubric points (wording may differ). Accept engineering
shorthand and abbreviations when the meaning is clear (e.g. "equil" = equilibrium, "compat eqs" = compatibility equations)."""


def reference(code: str, trace: list, agent: str, unit: str = "") -> object | None:
    """Run generated pint code; return the RESULT quantity, or None if it fails.
    If the code forgot units but the problem declares one, the declared unit is attached."""
    # python_exec already defines ureg/Q_; a model-written "Q_ = pint.UnitRegistry()" would break units
    code = "\n".join(ln for ln in code.splitlines() if not re.match(r"\s*(import pint|from pint|Q_\s*=|ureg\s*=)", ln))
    t0 = time.perf_counter()
    out = python_exec(code)
    trace.append({"type": "tool", "agent": agent, "tool": "python_exec", "code": code, "result": out,
                  "ok": out.get("returncode") == 0, "latency_s": round(time.perf_counter() - t0, 2)})
    lines = [ln for ln in out.get("stdout", "").splitlines() if ln.startswith("RESULT:")]
    q = parse_quantity(lines[-1].removeprefix("RESULT:")) if lines else None
    if q is not None and q.dimensionless and unit:
        q = parse_quantity(f"{q.magnitude} {unit}") or q
    return q


def fmt(q) -> str:
    """A quantity as text the student (and pint) can read, e.g. '176.8 MPa'."""
    return f"{q.magnitude:.4g} {q.units:~}"


def grade_numeric(answer: str, ref, tol: float = config.NUMERIC_TOL) -> dict:
    """±tol and the right unit. A bare number without a unit is marked wrong."""
    got = parse_quantity(answer)
    if got is None:
        return {"correct": False, "feedback": "No number found in the answer.", "graded_by": "code"}
    if got.dimensionless and not ref.dimensionless:
        return {"correct": False, "feedback": f"Give units — expected something in {ref.units:~}.", "graded_by": "code"}
    ok, why = close(got, ref, tol)
    return {"correct": ok, "feedback": f"Reference {fmt(ref)}; {why}.", "graded_by": "code"}


def grade_fermi(answer: str, ref) -> dict:
    """Order-of-magnitude check: within a factor of 10 of the reference estimate."""
    got = parse_quantity(answer)
    if got is None or (got.dimensionless and not ref.dimensionless) or got.dimensionality != ref.dimensionality:
        return {"correct": False, "feedback": f"Need a number with units comparable to {fmt(ref)}.", "graded_by": "code"}
    a, b = abs(got.to_base_units().magnitude), abs(ref.to_base_units().magnitude)
    factor = math.inf if a == 0 or b == 0 else 10 ** abs(math.log10(a / b))
    return {"correct": factor <= 10, "graded_by": "code",
            "feedback": f"Reference estimate {fmt(ref)}; yours is off by a factor of {factor:.1f} (≤ 10 passes)."}


def grade_concept(question: str, rubric: str, model_answer: str, answer: str, trace: list, agent: str) -> dict:
    prompt = (f"QUESTION:\n{question}\n\nRUBRIC:\n{rubric}\n\nMODEL ANSWER:\n{model_answer}\n\n"
              f"STUDENT ANSWER:\n{answer or '(no answer)'}")
    try:
        out = json.loads(llm.generate(prompt, system=CONCEPT_GRADER, agent=agent, trace=trace,
                                      temperature=0.0, json_mode=True))
        return {"correct": bool(out.get("correct")), "feedback": out.get("feedback", ""),
                "misconception": out.get("misconception") or None, "graded_by": "LLM (rubric)"}
    except (llm.LLMError, json.JSONDecodeError, TypeError) as e:
        return {"correct": False, "feedback": f"Could not grade automatically ({type(e).__name__}).",
                "graded_by": "LLM (failed)"}
