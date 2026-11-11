"""Run every eval case in eval/cases/<split>/ through the agent and grade it.

    python eval/run_eval.py              # dev split
    python eval/run_eval.py --only dev_001
Results → eval/results/<timestamp>.jsonl
"""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                    # so `agent` imports when run as a script

from agent.agents import orchestrator         # noqa: E402
from graders import grade                     # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--only", help="run a single case id")
    args = ap.parse_args()

    cases = [json.loads(p.read_text(encoding="utf-8"))
             for p in sorted((ROOT / "eval" / "cases" / args.split).glob("*.json"))]
    cases = [c for c in cases if not args.only or c["id"] == args.only]
    out = ROOT / "eval" / "results" / f"{datetime.datetime.now():%Y%m%d-%H%M%S}.jsonl"
    out.parent.mkdir(exist_ok=True)

    rows = []
    for case in cases:
        print(f"\n▶ {case['id']} ({case['grader']}): {case['request'][:70]}")
        t0 = time.perf_counter()
        state = orchestrator.run(case["request"])
        trace = orchestrator.save_trace(state)
        try:
            passed, detail = grade(case, state.fields)
        except Exception as e:                    # a broken grader must not kill the whole eval
            passed, detail = False, f"grader error: {type(e).__name__}: {e}"
        row = {"id": case["id"], "grader": case["grader"], "passed": passed, "detail": detail,
               "status": state.status, "fields": state.fields, "steps": state.step_count,
               "seconds": round(time.perf_counter() - t0, 1), "trace": trace, "errors": state.errors}
        rows.append(row)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f"  {'PASS' if passed else 'FAIL'} — {detail}  [{row['seconds']}s, status={state.status}]")

    n_pass = sum(r["passed"] for r in rows)
    print(f"\n{'=' * 60}\n{n_pass}/{len(rows)} passed   → {out.relative_to(ROOT)}")
    for r in rows:
        print(f"  {'✅' if r['passed'] else '❌'} {r['id']:10s} {r['grader']:18s} {r['seconds']:6.1f}s")
    return 0 if n_pass == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
