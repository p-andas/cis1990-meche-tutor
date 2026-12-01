"""Mock interview:  python run.py --mode interview [--topic X] [--company "Name"] [--n 5]

1. If a company is given, the wikipedia tool fetches excerpts about it so questions fit its domain (cited).
2. One LLM call writes n questions: "why" concept questions, hand calcs and Fermi estimates, each with a
   follow-up probe. Hand calcs and Fermi estimates come with pint code → python_exec gives the reference.
3. One question at a time. Concept answers: LLM with rubric. Hand calcs: ±2 % + units. Fermi: within ×10.
   A wrong first answer gets ONE follow-up probe (graded by rubric).
4. Score per question: 2 = right first time, 1 = recovered on the follow-up, 0 = missed.
   Mastery: 2 → +1, 0 → −1, 1 → unchanged (same store rule as practice mode).
5. Debrief (scores, gaps, model answers) saved to output/interviews/<timestamp>.md.
"""
import datetime
import json

from agent import config, grading, llm
from agent.memory import store
from agent.state import RunState
from agent.tools.wikipedia import wikipedia

WRITER = """You run a mechanical/hardware engineering technical interview. Return JSON only: {"questions": [
 {"kind": "concept|handcalc|fermi", "concept": "<short lowercase concept name>", "question": "...",
  "code": "handcalc/fermi only: Python computing the reference from stated or assumed values; Q_ (pint) and math
           predefined; give EVERY input units with Q_. For Fermi, state assumptions as comments.
           Last line: print('RESULT:', result)", "unit": "handcalc/fermi only: unit of the answer, e.g. kW",
  "rubric": "1-3 points a strong answer contains", "model_answer": "what a strong candidate would say",
  "follow_up": "one probing question to ask if the first answer is weak",
  "follow_up_rubric": "1-2 points a good answer to the follow-up contains",
  "citations": ["wiki:... ids from COMPANY CONTEXT, if used"]}]}
Mix the kinds (roughly: 2 concept, 2 handcalc, 1 fermi per 5). Hand calcs state every input with units.
Fermi questions ask for an estimate with units (e.g. "estimate the power of ..."). Tailor to the company context if given."""


def write_questions(topic: str, company: str | None, n: int, state: RunState) -> list[dict]:
    context = ""
    if company:
        found = wikipedia(company)
        state.log("tool", agent="interviewer", tool="wikipedia", query=company, ok="results" in found,
                  error=found.get("error"))
        state.sources = found.get("results", [])
        context = "\n\n".join(f"[{s['chunk_id']}]\n{s['text']}" for s in state.sources)
        if not context:
            state.errors.append(f"no Wikipedia context for {company!r}; questions are not company-specific")
    prompt = (f"TOPIC: {topic or 'general mechanical engineering'}\nNUMBER OF QUESTIONS: {n}\n"
              f"COMPANY: {company or 'none'}\n\nCOMPANY CONTEXT:\n{context or '(none)'}")
    raw = llm.generate(prompt, system=WRITER, agent="interviewer", trace=state.trace, temperature=0.5, json_mode=True)
    questions = json.loads(raw).get("questions", [])[:n]
    valid_ids = {s["chunk_id"] for s in state.sources}
    for q in questions:
        q["citations"] = [c for c in q.get("citations", []) if c in valid_ids]
        if q.get("kind") in ("handcalc", "fermi"):
            q["reference"] = grading.reference(q.get("code", ""), state.trace, "interviewer", q.get("unit", ""))
            if q["reference"] is None:
                q["kind"] = "concept"
                state.errors.append(f"reference code failed; '{q['question'][:40]}…' graded by rubric")
    return questions


def grade(q: dict, answer: str, state: RunState) -> dict:
    if q["kind"] == "handcalc":
        return grading.grade_numeric(answer, q["reference"])
    if q["kind"] == "fermi":
        return grading.grade_fermi(answer, q["reference"])
    return grading.grade_concept(q["question"], q.get("rubric", ""), q.get("model_answer", ""), answer,
                                 state.trace, "interviewer")


def interview(topic: str = "", company: str | None = None, n: int = 5, ask=input, show=print) -> dict:
    state = RunState(request=f"interview: {topic} {company or ''}".strip())
    try:
        questions = write_questions(topic, company, n, state)
    except (llm.LLMError, json.JSONDecodeError, TypeError) as e:
        show(f"Could not prepare the interview: {e}")
        return {"state": state, "questions": [], "results": [], "path": None}

    results = []
    for i, q in enumerate(questions, start=1):
        show(f"\nQ{i} ({q['kind']}) {q['question']}")
        answer = ask(f"Your answer to Q{i}: ", q)
        first = grade(q, answer, state)
        score, follow, follow_grade = (2, None, None) if first["correct"] else (0, None, None)
        if not first["correct"]:
            show(f"  Not quite — {first['feedback']}")
            follow = q.get("follow_up") or "Can you walk me through your reasoning?"
            show(f"  Follow-up: {follow}")
            follow_answer = ask("Your answer to the follow-up: ", {**q, "follow_up_asked": True})
            # judged on the follow-up's own rubric, with both answers in view (not the full original rubric)
            follow_grade = grading.grade_concept(
                f"{q['question']}\nFOLLOW-UP QUESTION: {follow}",
                q.get("follow_up_rubric") or "A sound, relevant answer to the follow-up question.",
                q.get("model_answer", ""), f"First answer: {answer}\nFollow-up answer: {follow_answer}",
                state.trace, "interviewer")
            score = 1 if follow_grade["correct"] else 0
            show(f"  Follow-up {'✅ recovered' if score else '❌ missed'} — {follow_grade['feedback']}")
        if score != 1:
            store.record_result(q.get("concept", topic or "interview"), score == 2, first.get("misconception"))
        show(f"  Score {score}/2" + (f" — {first['feedback']}" if score == 2 else ""))
        results.append({"kind": q["kind"], "concept": q.get("concept"), "question": q["question"], "answer": answer,
                        "first": first, "follow_up": follow, "follow_up_grade": follow_grade, "score": score,
                        "reference": grading.fmt(q["reference"]) if q.get("reference") is not None else None,
                        "model_answer": q.get("model_answer", ""), "citations": q["citations"]})

    path = save_debrief(topic, company, results, state)
    total = sum(r["score"] for r in results)
    show(f"\nInterview score {total}/{2 * len(results)}. Debrief (Ctrl+click): {(config.ROOT / path).as_uri()}")
    state.log("interview_end", results=results, path=path)
    return {"state": state, "questions": questions, "results": results, "path": path,
            "markdown": (config.ROOT / path).read_text(encoding="utf-8")}


def save_debrief(topic: str, company: str | None, results: list[dict], state: RunState) -> str:
    total = sum(r["score"] for r in results)
    gaps = sorted({r["concept"] for r in results if r["score"] < 2 and r["concept"]})
    md = [f"# Mock interview debrief — {company or 'general'}{f' · {topic}' if topic else ''}",
          f"{datetime.datetime.now():%Y-%m-%d %H:%M} · score **{total}/{2 * len(results)}**", "",
          "| # | Kind | Concept | Score |", "|---|---|---|---|"]
    md += [f"| {i} | {r['kind']} | {r['concept']} | {r['score']}/2 |" for i, r in enumerate(results, start=1)]
    md += ["", f"**Gaps to review:** {', '.join(gaps) if gaps else 'none'}", ""]
    for i, r in enumerate(results, start=1):
        md += [f"## Q{i} · {r['kind']}", "", r["question"], "", f"**Your answer:** {r['answer']}", "",
               f"**Feedback ({r['first']['graded_by']}):** {r['first']['feedback']}"]
        if r["reference"]:
            md.append(f"**Reference value:** {r['reference']} (computed in python_exec)")
        if r["follow_up"]:
            md.append(f"**Follow-up:** {r['follow_up']} → {'recovered' if r['score'] == 1 else 'missed'}"
                      f" ({r['follow_up_grade']['graded_by']}: {r['follow_up_grade']['feedback']})")
        md += [f"**Model answer:** {r['model_answer']}", ""]
        if r["citations"]:
            md += [f"Sources: {', '.join(r['citations'])}", ""]
    out_dir = config.ROOT / "output" / "interviews"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{datetime.datetime.now():%Y%m%d-%H%M%S}.md"
    path.write_text("\n".join(md), encoding="utf-8")
    return str(path.relative_to(config.ROOT))
