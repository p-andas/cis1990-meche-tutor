"""Ask the tutor something.

    python run.py "teach me the method of joints"
    python run.py "A 50 mm punch ... find the average shear stress" --style revision
"""
import argparse
import json
import sys

from agent import faults
from agent.agents import orchestrator
from agent.fields import strip_footer
from agent.memory import session


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)  # cp1252 on Windows; show progress live
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request")
    ap.add_argument("--style", choices=["revision2", "revision"], default="revision2",
                    help="format spec in prompts/ (default revision2)")
    ap.add_argument("--fault", action="append", default=[], choices=sorted(faults.NAMES),
                    help="inject a failure to test recovery (repeatable)")
    ap.add_argument("--session", help="continue a multi-turn session (saved in agent/memory/sessions/<id>.json)")
    ap.add_argument("--memory", choices=["summary", "full", "none"], default="summary",
                    help="how earlier turns are passed in a session (default summary)")
    args = ap.parse_args()
    faults.ACTIVE.update(args.fault)

    print(f"… working (style={args.style}{f', session={args.session}' if args.session else ''})\n")
    request, sess = args.request, None
    if args.session:
        sess = session.load(args.session)                       # survives restarts
        request = session.with_context(session.context(sess, args.memory), args.request)
    state = orchestrator.run(request, style=args.style)
    trace_path = orchestrator.save_trace(state)
    if sess is not None:
        session.add_turn(sess, "user", args.request)
        answer = (state.fields or {}).get("answer") or "no single numeric answer"
        session.add_turn(sess, "assistant", f"(explained; ANSWER: {answer}) {strip_footer(state.draft)[:300]}")
        print(f"SESSION: saved → {session.save(sess)}")

    if state.draft:
        print(strip_footer(state.draft))
    print("\n" + "=" * 70)
    print("FIELDS:", json.dumps(state.fields) if state.fields else "MISSING → format failure")
    for i, v in enumerate(state.critic_verdicts):
        extra = f" | recomputed {v['recomputed']} vs {v['given']}" if "recomputed" in v else ""
        print(f"CRITIC round {i + 1}: {'PASS' if v['passed'] else 'FAIL'} "
              f"(numeric: {v['numeric_check']}){extra}")
        for issue in v["issues"]:
            print(f"   - {issue}")
    print("STATUS:", state.status)
    for e in state.errors:
        print("NOTE:", e)
    s = orchestrator.summary(state)
    print(f"TRACE: {' → '.join(s['agents'])}")
    print(f"       steps {s['steps']} · {s['llm_calls']} LLM calls · tokens in/out/thinking "
          f"{s['tokens_in']}/{s['tokens_out']}/{s['tokens_thinking']} · LLM {s['llm_latency_s']}s · "
          f"wall {s['wall_s']}s")
    print(f"       saved → {trace_path}")
    return 0 if state.status in ("passed", "unverified") else 1


if __name__ == "__main__":
    sys.exit(main())
