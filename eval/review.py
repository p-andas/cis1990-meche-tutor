"""Helpers for the failure analysis and F3 write-up, from saved results only.

    python eval/review.py --split test
→ eval/failures_auto.md    every failed case (all systems) with a one-line suspected cause, for manual categorising
→ eval/f3_diffs_auto.md    cases where agent and single-agent results differ, with trace paths
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
from stats import SYSTEMS, load   # noqa: E402


def suspected_cause(r: dict) -> str:
    """First guess only — the author confirms and names the category by reading the trace."""
    f = r["fields"]
    if r["status"] == "error":
        return f"run error: {'; '.join(r['errors'])[:100]}"
    if f is None:
        return "format failure: footer missing"
    if r["grader"] == "needs_info":
        return f"answered instead of asking for the missing input (ANSWER={f['answer']})"
    if r["grader"] == "numeric_tolerance":
        if f["needs_info"]:
            return "said information was missing although the question is complete"
        if f["answer"] is None:
            return "no numeric ANSWER given"
        checks = [v.get("numeric_check") for v in r.get("critic_verdicts") or []]
        return f"wrong value: {r['detail'][:90]}" + (f" (critic checks: {checks})" if checks else "")
    if r["grader"] == "citation_present":
        if not f["citations"]:
            return "no citations"
        wiki = [s for s in r["sources"] if s.startswith("wiki:")]
        return (f"cited the wrong source; retrieved {len(r['sources'])} excerpts "
                f"({len(wiki)} from Wikipedia): {r['detail'][:80]}")
    return r["detail"][:100]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    args = ap.parse_args()
    suffix = "" if args.split == "test" else f"_{args.split}"

    lines = [f"# Failed cases — {args.split} split (primary runs)", "",
             "Suspected cause is an automatic first guess; fill in **Category** after reading the trace.", "",
             "| System | Case | Grader | Status | Suspected cause | Category | Trace |", "|---|---|---|---|---|---|---|"]
    for s in SYSTEMS:
        for r in sorted(load(args.split, s, "primary"), key=lambda r: r["id"]):
            if not r["passed"]:
                lines.append(f"| {s} | {r['id']} | {r['grader']} | {r['status']} | "
                             f"{suspected_cause(r).replace('|', '/')} |  | `{r['trace']}` |")
    (ROOT / "eval" / f"failures_auto{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    agent = {r["id"]: r for r in load(args.split, "agent", "primary")}
    single = {r["id"]: r for r in load(args.split, "single", "primary")}
    diff = ["# Agent vs single-agent: cases with different outcomes", "",
            "| Case | Agent | Single | Agent steps / LLM calls | Single steps / LLM calls | Agent trace | Single trace |",
            "|---|---|---|---|---|---|---|"]
    for cid in sorted(set(agent) & set(single)):
        a, b = agent[cid], single[cid]
        if a["passed"] != b["passed"]:
            diff.append(f"| {cid} | {'pass' if a['passed'] else 'fail'} | {'pass' if b['passed'] else 'fail'} | "
                        f"{a['steps']} / {len(a['calls'])} | {b['steps']} / {len(b['calls'])} | "
                        f"`{a['trace']}` | `{b['trace']}` |")
    (ROOT / "eval" / f"f3_diffs_auto{suffix}.md").write_text("\n".join(diff) + "\n", encoding="utf-8")
    print("\n" + "\n".join(diff))
    return 0


if __name__ == "__main__":
    sys.exit(main())
