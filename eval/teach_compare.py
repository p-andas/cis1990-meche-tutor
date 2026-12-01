"""Does strict teaching mode make the Explainer follow the revision-guide spec better? (dev topics only)

    python eval/teach_compare.py
Runs each topic with the default agent and with STRICT_TEACHING, scores the final answer with
agent/teach_check.py (10 spec rules), and records revisions, tokens and time.
→ eval/results/dev/extensions/teach_compare.jsonl and a printed table.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agent import config, teach_check            # noqa: E402
from agent.agents import orchestrator            # noqa: E402

TOPICS = ["teach me the Rankine cycle", "teach me Mohr's circle for plane stress",
          "teach me the Biot number and lumped capacitance", "teach me the method of joints for trusses",
          "teach me Bernoulli's equation", "teach me bearing stress in pinned connections"]   # none are test-set topics
OUT = ROOT / "eval" / "results" / "dev" / "extensions" / "teach_compare.jsonl"


def run(topic: str, strict: bool) -> dict:
    config.STRICT_TEACHING = strict
    t0 = time.perf_counter()
    state = orchestrator.run(topic)
    config.STRICT_TEACHING = False
    calls = [e for e in state.trace if e["type"] == "llm"]
    c = teach_check.checks(state.draft) if state.draft else {}
    return {"topic": topic, "strict": strict, "score": round(teach_check.score(state.draft), 2) if state.draft else 0,
            "missed": [k for k, (ok, _) in c.items() if not ok], "status": state.status,
            "explainer_calls": sum(e["agent"] == "explainer" for e in calls), "llm_calls": len(calls),
            "tokens_in": sum(e["tokens_in"] or 0 for e in calls), "wall_s": round(time.perf_counter() - t0, 1),
            "output": state.draft}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for topic in TOPICS:
        for strict in (False, True):
            r = run(topic, strict)
            rows.append(r)
            with OUT.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(r) + "\n")
            print(f"{'strict ' if strict else 'default'} {r['score']:.0%}  {r['explainer_calls']} drafts  "
                  f"{r['wall_s']:5.1f}s  {topic[:40]:40s} missed={r['missed']}")
    for strict in (False, True):
        rs = [r for r in rows if r["strict"] == strict]
        print(f"\n{'STRICT ' if strict else 'DEFAULT'}: mean spec score {sum(r['score'] for r in rs) / len(rs):.0%}, "
              f"design rationale present {sum('design_rationale' not in r['missed'] for r in rs)}/{len(rs)}, "
              f"mean drafts {sum(r['explainer_calls'] for r in rs) / len(rs):.1f}, "
              f"mean tokens in {sum(r['tokens_in'] for r in rs) / len(rs):.0f}, "
              f"mean time {sum(r['wall_s'] for r in rs) / len(rs):.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
