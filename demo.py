"""Demo helper: run one eval case by id, show the answer, its grade and where the trace is.

    python demo.py dev_001
    python demo.py test_007 --system single
    python demo.py dev_004 --fault wiki_down
Does not write to eval/results (so demos never change the reported evidence).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "eval"))

from agent import faults                           # noqa: E402
from agent.agents import orchestrator              # noqa: E402
from agent.fields import strip_footer              # noqa: E402
from graders import grade                          # noqa: E402
from run_eval import SYSTEMS                       # noqa: E402


def find_case(case_id: str) -> dict:
    for path in (ROOT / "eval" / "cases").glob(f"*/{case_id}.json"):
        return json.loads(path.read_text(encoding="utf-8"))
    raise SystemExit(f"no case {case_id!r} in eval/cases/*/")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case_id")
    ap.add_argument("--system", default="agent", choices=sorted(SYSTEMS))
    ap.add_argument("--fault", action="append", default=[], choices=sorted(faults.NAMES))
    args = ap.parse_args()
    faults.ACTIVE.update(args.fault)

    case = find_case(args.case_id)
    print(f"{case['id']} ({case['grader']}) on {args.system}: {case['request']}\n")
    state = SYSTEMS[args.system](case)
    trace = orchestrator.save_trace(state)
    passed, detail = grade(case, state.fields, state.draft)

    print(strip_footer(state.draft) if state.draft else "(no answer)")
    print("\n" + "=" * 70)
    print("FIELDS:", json.dumps(state.fields))
    print(f"STATUS: {state.status}   GRADE: {'PASS' if passed else 'FAIL'} — {detail}")
    for e in state.errors:
        print("NOTE:", e)
    print(f"TRACE: {trace}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
