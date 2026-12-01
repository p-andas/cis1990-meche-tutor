"""Run every post-freeze evaluation job in priority order (handout §4.2 runs), resumably.

    python eval/run_all.py
Uses run_eval.py's own functions, so rows and traces are identical to running run_eval.py job by job.
Differences: git state is recorded once at the start, and if a run hits a PER-DAY quota error the row is NOT
saved (it would otherwise be recorded as a failure and skipped on resume) — the script stops and writes
STATUS_QUOTA.txt so the job can be resumed after the quota resets.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
import run_eval as R    # noqa: E402

REPEAT_CASES = ["test_001", "test_004", "test_011", "test_019", "test_023"]   # fixed before any test run
JOBS = [  # (split, system, kind, case ids or None for all, reps, fault) — priority order
    ("test", "agent", "primary", None, [0], None),
    ("test", "baseline", "primary", None, [0], None),
    ("test", "agent", "repeats", REPEAT_CASES, [1, 2, 3], None),
    ("test", "baseline", "repeats", REPEAT_CASES, [1, 2, 3], None),
    ("test", "single", "primary", None, [0], None),
    ("test", "agent_opt", "primary", None, [0], None),
    ("retrieval", "agent", "primary", None, [0], None),
    ("retrieval", "agent_norag", "primary", None, [0], None),
    ("memory", "memory_none", "primary", None, [0], None),
    ("memory", "memory_full", "primary", None, [0], None),
    ("memory", "memory_summary", "primary", None, [0], None),
    ("test", "single", "repeats", REPEAT_CASES, [1, 2, 3], None),
    ("test", "agent", "fault_wiki_down", ["test_019"], [0], "wiki_down"),
    ("test", "agent", "fault_kb_raise", ["test_011"], [0], "kb_raise"),
    ("test", "agent", "fault_critic_llm_fail", ["test_001"], [0], "critic_llm_fail"),
    ("test", "agent", "fault_bad_footer", ["test_001"], [0], "bad_footer"),
]


def quota_hit(row: dict) -> bool:
    return any("per day" in e.lower() for e in row["errors"])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    git = R.git_info()
    for split, system, kind, only, reps, fault in JOBS:
        R.faults.ACTIVE.clear()
        if fault:
            R.faults.ACTIVE.add(fault)
        out_dir = ROOT / "eval" / "results" / split / system
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{kind}.jsonl"
        done = R.done_keys(out)
        todo = [(c, r) for c in R.load_cases(split, only) for r in reps if (c["id"], r) not in done]
        print(f"\n=== {split}/{system}/{kind}: {len(todo)} runs to do")
        for case, rep in todo:
            trace = out_dir / "traces" / f"{case['id']}_{kind}{f'_r{rep}' if rep else ''}.jsonl"
            row = R.run_case(case, system, rep, trace, git)
            if quota_hit(row):
                note = f"Stopped at {split}/{system}/{kind} {case['id']} rep {rep}: per-day quota. Re-run eval/run_all.py after the reset."
                (ROOT / "STATUS_QUOTA.txt").write_text(note + "\n" + "\n".join(row["errors"]), encoding="utf-8")
                print("QUOTA:", note)
                return 3
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, default=str) + "\n")
            print(f"  {case['id']} r{rep}: {'PASS' if row['passed'] else 'FAIL'} [{row['wall_s']}s] {row['detail'][:80]}")
    print("\nALL JOBS DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
