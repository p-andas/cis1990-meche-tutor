"""Ask the tutor something.

    python run.py "teach me the method of joints"
    python run.py "A 50 mm punch ... find the average shear stress" --style revision

Post-freeze extensions (all opt-in; the default learn path above is unchanged):
    python run.py "teach me bending stress" --diagrams --pdf      # Commons diagrams + PDF export
    python run.py --mode practice "bending stress" --n 3          # graded practice problems (Examiner)
    python run.py --mode interview --company "Boston Dynamics"    # mock interview + debrief
"""
import argparse
import datetime
import json
import re
import sys

from agent import faults
from agent.agents import orchestrator
from agent.fields import strip_footer
from agent.memory import session
from agent import config, export
from agent.agents import diagram, examiner, interviewer


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)  # cp1252 on Windows; show progress live
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request", nargs="?", default="", help="question (learn), concept (practice) or topic (interview)")
    ap.add_argument("--style", choices=["revision2", "revision"], default="revision2",
                    help="format spec in prompts/ (default revision2)")
    ap.add_argument("--fault", action="append", default=[], choices=sorted(faults.NAMES),
                    help="inject a failure to test recovery (repeatable)")
    ap.add_argument("--session", help="continue a multi-turn session (saved in agent/memory/sessions/<id>.json)")
    ap.add_argument("--memory", choices=["summary", "full", "none"], default="summary",
                    help="how earlier turns are passed in a session (default summary)")
    ap.add_argument("--mode", choices=["learn", "practice", "interview"], default="learn",
                    help="learn = the evaluated tutor (default); practice = Examiner; interview = mock interview")
    ap.add_argument("--n", type=int, default=None, help="number of practice problems (3) or interview questions (5)")
    ap.add_argument("--topic", default="", help="interview topic")
    ap.add_argument("--company", help="interview: tailor questions to this company (uses Wikipedia)")
    ap.add_argument("--diagrams", action="store_true", help="learn: add Wikimedia Commons diagrams (vision-checked)")
    ap.add_argument("--pdf", action="store_true", help="also save the output as a PDF in output/")
    ap.add_argument("--strict", action="store_true", help="learn: enforce the revision-guide checklist (format checks + revisions)")
    args = ap.parse_args()
    faults.ACTIVE.update(args.fault)
    config.STRICT_TEACHING = args.strict
    if args.mode == "practice":
        return run_practice(args)
    if args.mode == "interview":
        return run_interview(args)
    if not args.request:
        ap.error("a question is required in learn mode")

    print(f"… working (style={args.style}{f', session={args.session}' if args.session else ''})\n")
    request, sess = args.request, None
    if args.session:
        sess = session.load(args.session)                       # survives restarts
        request = session.with_context(session.context(sess, args.memory), args.request)
    state = orchestrator.run(request, style=args.style)
    diagrams = None
    if args.diagrams and state.draft:                           # opt-in extension, after the evaluated pipeline
        diagrams = diagram.run(state.plan.get("concept") or args.request, strip_footer(state.draft), state.trace)
        state.errors += diagrams["errors"]
    trace_path = orchestrator.save_trace(state)
    if sess is not None:
        session.add_turn(sess, "user", args.request)
        answer = (state.fields or {}).get("answer") or "no single numeric answer"
        session.add_turn(sess, "assistant", f"(explained; ANSWER: {answer}) {strip_footer(state.draft)[:300]}")
        print(f"SESSION: saved → {session.save(sess)}")

    if state.draft:
        print(strip_footer(state.draft))
    if diagrams:
        print("\n" + diagrams["markdown"])
    if args.pdf and state.draft:
        body = strip_footer(state.draft) + ("\n\n" + diagrams["markdown"] if diagrams else "")
        print("PDF:", export.to_pdf(body, output_path("learn", args.request), args.request)[1])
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


def output_path(kind: str, text: str):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower())[:40].strip("-") or kind
    return config.ROOT / "output" / f"{datetime.datetime.now():%Y%m%d-%H%M%S}_{kind}_{slug}.md"


def ask(prompt: str, _item=None) -> str:
    return input(prompt)


def run_practice(args) -> int:
    if not args.request:
        print('practice mode needs a concept, e.g. run.py --mode practice "bending stress"')
        return 2
    result = examiner.practice(args.request, n=args.n or 3, ask=ask)
    print(f"TRACE: saved → {orchestrator.save_trace(result['state'])}")
    if args.pdf and result["markdown"]:
        print("PDF:", export.to_pdf(result["markdown"], output_path("practice", args.request), args.request)[1])
    return 0 if result["results"] else 1


def run_interview(args) -> int:
    result = interviewer.interview(args.topic or args.request, args.company, n=args.n or 5, ask=ask)
    print(f"TRACE: saved → {orchestrator.save_trace(result['state'])}")
    if args.pdf and result.get("markdown"):
        print("PDF:", export.to_pdf(result["markdown"], config.ROOT / result["path"], "Mock interview debrief")[1])
    return 0 if result["results"] else 1


if __name__ == "__main__":
    sys.exit(main())
