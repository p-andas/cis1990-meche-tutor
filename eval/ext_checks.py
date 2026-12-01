"""Dev checks for the post-freeze extensions (scripted inputs, no test cases).

    python eval/ext_checks.py                # eval/cases/dev_ext/*.json → eval/results/dev/extensions/checks.jsonl
    python eval/ext_checks.py --regression   # 4 dev cases through the evaluated agent → regression_agent.jsonl
Scripted answers: "correct" gives the python_exec reference (numbers) or the model answer (concepts);
"wrong" gives 100× the reference (outside even the ×10 Fermi band) or "I am not sure". Memory starts from each case's "seed" in a temp file.
"""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from agent import config, export, faults, grading           # noqa: E402
from agent.agents import diagram, examiner, interviewer     # noqa: E402
from agent.fields import strip_footer                       # noqa: E402
from agent.memory import store                              # noqa: E402
import run_eval as R                                         # noqa: E402

OUT = ROOT / "eval" / "results" / "dev" / "extensions"
MEMORY_TMP = ROOT / "eval" / ".memory_tmp.json"


def scripted(script: str):
    """Return an ask(prompt, item) function that answers without a human."""
    def ask(prompt, item):
        ref = item.get("reference")
        if script == "correct":
            return grading.fmt(ref) if ref is not None and not item.get("follow_up_asked") else item.get("model_answer", "")
        return grading.fmt(ref * 100) if ref is not None and not item.get("follow_up_asked") else "I am not sure."
    return ask


def check_practice(c: dict, trace: list) -> tuple[bool, dict]:
    concept = c["args"]["concept"]
    r = examiner.practice(concept, n=c["args"]["n"], ask=scripted(c["script"]), show=lambda *_: None)
    trace += r["state"].trace
    correct = [x["correct"] for x in r["results"]]
    went = (r["mastery_after"] or 0) - (r["mastery_before"] or 0)
    ok = bool(correct) and (all(correct) and went > 0 if c["script"] == "correct" else not any(correct) and went < 0)
    return ok, {"graded": [(x["kind"], x["graded_by"], x["correct"]) for x in r["results"]],
                "references": [x["reference"] for x in r["results"]],
                "mastery": f"{r['mastery_before']} -> {r['mastery_after']}", "errors": r["state"].errors}


def check_interview(c: dict, trace: list) -> tuple[bool, dict]:
    a = c["args"]
    r = interviewer.interview(a["topic"], a["company"], n=a["n"], ask=scripted(c["script"]), show=lambda *_: None)
    trace += r["state"].trace
    scores = [x["score"] for x in r["results"]]
    debrief = r["path"] and (ROOT / r["path"]).exists()
    if c["script"] == "correct":
        ok = bool(scores) and all(s == 2 for s in scores) and debrief
    else:
        ok = bool(scores) and all(x["follow_up"] for x in r["results"]) and debrief and \
            (not a["company"] or len(r["state"].sources) > 0)
    return ok, {"kinds": [x["kind"] for x in r["results"]], "scores": scores, "debrief": r["path"],
                "wiki_sources": len(r["state"].sources), "errors": r["state"].errors}


def check_diagram(c: dict, trace: list) -> tuple[bool, dict]:
    d = diagram.run(c["args"]["concept"], c["args"]["explanation"], trace)
    best = max([x["score"] for x in d["selected"]], default=None)
    if c["id"] == "ext_plot_1":                       # plottable relation → generated plot file
        ok = d["plot"] is not None and Path(d["plot"]["path"]).stat().st_size > 1000
    elif c["id"] == "ext_plot_2":                     # procedure → no plot, clear message
        ok = d["plot"] is None and "not a plottable relation" in d["markdown"]
    elif c.get("fault"):
        ok = not d["selected"] and "Diagrams" in d["markdown"]
    else:
        ok = best is not None and best >= 2
    return ok, {"candidates": [(x["title"], x.get("score")) for x in d["candidates"]],
                "selected": [x["title"] for x in d["selected"]], "plot": d["plot"], "message": d["markdown"][-140:],
                "errors": d["errors"][:3]}


def check_pdf(c: dict, trace: list) -> tuple[bool, dict]:
    case_id = c["args"]["source"].split(":")[1]
    rows = [json.loads(line) for line in (ROOT / "eval/results/dev/agent/primary.jsonl").read_text(encoding="utf-8").splitlines()]
    md = strip_footer(next(r["output"] for r in rows if r["id"] == case_id))
    pdf, msg = export.to_pdf(md, ROOT / "output" / "_dev-checks" / f"{c['id']}.md", c["id"])
    size = pdf.stat().st_size if pdf else 0
    html_ok = (ROOT / "output" / "_dev-checks" / f"{c['id']}.html").exists()
    ok = size > 1000 if not c.get("fault") else (pdf is None and html_ok)
    return ok, {"pdf_bytes": size, "html_kept": html_ok, "message": msg}


CHECKS = {"practice": check_practice, "interview": check_interview, "diagram": check_diagram, "pdf": check_pdf}


def run_checks(only: list[str] | None) -> int:
    git = R.git_info()
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / "checks.jsonl"
    rows = []
    for p in sorted((ROOT / "eval" / "cases" / "dev_ext").glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        if only and c["id"] not in only:
            continue
        MEMORY_TMP.write_text(json.dumps(c.get("seed", {})), encoding="utf-8")
        config.CONCEPTS_PATH = MEMORY_TMP
        faults.ACTIVE.clear()
        if c.get("fault"):
            faults.ACTIVE.add(c["fault"])
        trace, t0 = [], time.perf_counter()
        try:
            ok, details = CHECKS[c["feature"]](c, trace)
        except Exception as e:                       # a crash is a failed check, recorded — not hidden
            ok, details = False, {"crash": f"{type(e).__name__}: {e}"}
        calls = [e for e in trace if e.get("type") == "llm"]
        row = {"id": c["id"], "feature": c["feature"], "fault": c.get("fault"), "passed": ok, "expect": c["expect"],
               "details": details, "wall_s": round(time.perf_counter() - t0, 1), "llm_calls": len(calls),
               "tokens_in": sum(e.get("tokens_in") or 0 for e in calls), "run_date": datetime.datetime.now().isoformat(timespec="seconds"), **git}
        (OUT / "traces").mkdir(exist_ok=True)
        (OUT / "traces" / f"{c['id']}.jsonl").write_text("\n".join(json.dumps(e, default=str) for e in trace), encoding="utf-8")
        rows.append(row)
        print(f"{'PASS' if ok else 'FAIL'} {c['id']:20s} [{row['wall_s']}s, {row['llm_calls']} LLM calls] {json.dumps(details, default=str)[:160]}")
    with out.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")
    print(f"{sum(r['passed'] for r in rows)}/{len(rows)} checks passed → {out.relative_to(ROOT)}")
    return 0 if all(r["passed"] for r in rows) else 1


def run_regression() -> int:
    """Protection check: the evaluated agent on the 4 dev cases must still pass 4/4."""
    git, out = R.git_info(), OUT / "regression_agent.jsonl"
    OUT.mkdir(parents=True, exist_ok=True)
    faults.ACTIVE.clear()
    rows = []
    for case in R.load_cases("dev", None):
        row = R.run_case(case, "agent", 0, OUT / "traces" / f"regression_{case['id']}.jsonl", git)
        rows.append(row)
        print(f"{'PASS' if row['passed'] else 'FAIL'} {case['id']} [{row['wall_s']}s] {row['detail'][:90]}")
    with out.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")
    print(f"agent on dev: {sum(r['passed'] for r in rows)}/{len(rows)} → {out.relative_to(ROOT)}")
    return 0 if all(r["passed"] for r in rows) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--regression", action="store_true")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    sys.exit(run_regression() if args.regression else run_checks(args.only))
