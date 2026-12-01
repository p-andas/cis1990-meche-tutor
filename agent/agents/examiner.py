"""Examiner (practice mode):  python run.py --mode practice "<concept>" [--n 3]

1. kb_search finds course excerpts for the concept.
2. One LLM call writes n graded problems (Core / Applied / Stretch) citing those excerpts. Numeric problems
   come with pint code; python_exec runs it to get the reference answer (the LLM's own number is never used).
3. Each problem is asked, the answer graded (numbers: ±2 % and units, in code; concepts: LLM with a rubric).
4. Mastery is updated per answer (agent/memory/store.record_result: +1 / −1, clamp 0–5).
"""
import json

from agent import grading, llm
from agent.memory import store
from agent.state import RunState
from agent.tools.kb_search import kb_search

LEVELS = ["Core", "Applied", "Stretch"]
WRITER = """You write practice problems for a mechanical-engineering undergraduate, grounded in the EXCERPTS.
Return JSON only: {"problems": [
 {"level": "Core|Applied|Stretch", "kind": "numeric|conceptual", "question": "...",
  "citations": ["<chunk_id from the excerpts>"],
  "code": "numeric only: Python computing the answer from the numbers in the question. Q_ (pint) and math are
           predefined, e.g. P = Q_(20, 'kN'). Last line: print('RESULT:', result)",
  "unit": "numeric only: unit the answer should be given in, e.g. MPa",
  "rubric": "conceptual only: 1-3 points a correct answer must contain",
  "model_answer": "worked solution or ideal answer"}]}
Core = recall/define (usually conceptual). Applied = use on a new case (numeric, concrete values with units).
Stretch = explain, extend or find a limit (numeric or conceptual). Every numeric question states all its inputs. In code, give EVERY input units with Q_ so RESULT has units."""


def write_problems(concept: str, n: int, state: RunState) -> list[dict]:
    found = kb_search(concept)
    state.log("tool", agent="examiner", tool="kb_search", query=concept, ok="results" in found, error=found.get("error"))
    state.sources = found.get("results", [])
    excerpts = "\n\n".join(f"[{s['chunk_id']}]\n{s['text']}" for s in state.sources) or "(none found)"
    levels = [LEVELS[i % 3] for i in range(n)]
    raw = llm.generate(f"CONCEPT: {concept}\nWRITE {n} PROBLEMS WITH LEVELS: {levels}\n\nEXCERPTS:\n{excerpts}",
                       system=WRITER, agent="examiner", trace=state.trace, temperature=0.4, json_mode=True)
    problems = json.loads(raw).get("problems", [])[:n]

    valid_ids = {s["chunk_id"] for s in state.sources}
    for p in problems:
        p["citations"] = [c for c in p.get("citations", []) if c in valid_ids]     # drop invented ids
        if p.get("kind") == "numeric":
            p["reference"] = grading.reference(p.get("code", ""), state.trace, "examiner", p.get("unit", ""))
            if p["reference"] is None:                                            # code failed → can't grade a number
                p["kind"] = "conceptual"
                p["rubric"] = p.get("rubric") or "Method matches the model answer."
                state.errors.append(f"reference code failed; '{p['question'][:40]}…' graded conceptually")
    return problems


def grade(p: dict, answer: str, state: RunState) -> dict:
    if p["kind"] == "numeric":
        return grading.grade_numeric(answer, p["reference"])
    return grading.grade_concept(p["question"], p.get("rubric", ""), p.get("model_answer", ""), answer,
                                 state.trace, "examiner")


def practice(concept: str, n: int = 3, ask=input, show=print) -> dict:
    """ask(prompt, problem) returns the student's answer; show(text) prints. Both can be replaced for scripted checks."""
    state = RunState(request=f"practice: {concept}")
    before = store.load().get(concept.strip().lower(), {}).get("score")
    try:
        problems = write_problems(concept, n, state)
    except (llm.LLMError, json.JSONDecodeError, TypeError) as e:
        show(f"Could not write problems: {e}")
        return {"state": state, "problems": [], "results": [], "markdown": ""}

    md = [f"# Practice: {concept}", ""]
    results = []
    for i, p in enumerate(problems, start=1):
        cites = f" (sources: {', '.join(p['citations'])})" if p["citations"] else ""
        show(f"\nQ{i} [{p['level']}] {p['question']}{cites}")
        answer = ask(f"Your answer to Q{i}: ", p)
        verdict = grade(p, answer, state)
        entry = store.record_result(concept, verdict["correct"], verdict.get("misconception"))
        show(f"  {'✅ correct' if verdict['correct'] else '❌ not yet'} ({verdict['graded_by']}) — {verdict['feedback']}")
        show(f"  Model answer: {p.get('model_answer', '')}")
        results.append({"level": p["level"], "kind": p["kind"], "answer": answer, **verdict,
                        "reference": grading.fmt(p["reference"]) if p.get("reference") is not None else None,
                        "mastery_after": entry["score"]})
        md += [f"## Q{i} · {p['level']} · {p['kind']}", "", p["question"] + cites, "",
               f"**Your answer:** {answer}", "",
               f"**Grade:** {'correct' if verdict['correct'] else 'not yet'} ({verdict['graded_by']}) — {verdict['feedback']}",
               "", f"**Model answer:** {p.get('model_answer', '')}", ""]
    after = store.load().get(concept.strip().lower(), {})
    summary = (f"Score {sum(r['correct'] for r in results)}/{len(results)} · mastery score "
               f"{before if before is not None else 'new'} → {after.get('score')} ({after.get('mastery')})")
    show("\n" + summary)
    md.append(f"**Result:** {summary}")
    state.log("practice_end", concept=concept, results=results)
    return {"state": state, "problems": problems, "results": results, "markdown": "\n".join(md),
            "mastery_before": before, "mastery_after": after.get("score")}
