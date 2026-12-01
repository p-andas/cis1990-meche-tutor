"""Run eval cases through one system and grade them. Saved results are the evidence; stats.py reads them.

    python eval/run_eval.py --split dev  --system agent
    python eval/run_eval.py --split test --system baseline
    python eval/run_eval.py --split test --system agent --repeat 3 --cases test_001 test_007 ...
    python eval/run_eval.py --split dev  --system agent --fault wiki_down

Systems:  agent    = Orchestrator → Researcher → Explainer ⇄ Critic   (the final design)
          baseline = same retrieval → one Explainer call               (agent/agents/baseline.py)
          single   = one LLM with all tools, no handoffs               (agent/agents/single.py)

Output:   eval/results/<split>/<system>/primary.jsonl   one row per case (the pass-rate denominator)
                                        repeats.jsonl   --repeat N: extra runs, kept separate
                                        fault_<name>.jsonl
                                        traces/<case>_<kind>.jsonl   full trace per run
Resume:   rows already saved are skipped, so an interrupted run continues where it stopped.
Memory:   each case starts from eval/memory_snapshot.json, so runs don't depend on earlier runs.
"""
import argparse
import datetime
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                    # so `agent` imports when run as a script

from agent import config, faults, llm            # noqa: E402
from agent.agents import baseline, orchestrator, single   # noqa: E402
from agent.memory import session   # noqa: E402
from graders import grade                        # noqa: E402

def with_settings(run, **overrides):
    """Wrap a system so it runs with some config values changed (restored afterwards)."""
    def wrapped(case):
        saved = {k: getattr(config, k) for k in overrides}
        for k, v in overrides.items():
            setattr(config, k, v)
        try:
            state = run(case)
            state.log("settings_override", **overrides)   # so the saved row shows the real settings
            return state
        finally:
            for k, v in saved.items():
                setattr(config, k, v)
    return wrapped


def with_memory(mode: str):
    """F2 systems: replay the case's earlier turns into a fresh session, then ask the final question."""
    def run(case):
        s, trace = session.new(case["id"]), []
        for turn in case.get("turns", []):
            session.add_turn(s, "user", turn)
        ctx = session.context(s, mode, trace)
        state = orchestrator.run(session.with_context(ctx, case["request"]))
        state.trace = trace + state.trace              # summary call (if any) counts toward this case
        state.log("memory_context", mode=mode, context_tokens=session.tokens(ctx), summarised=bool(trace))
        return state
    return run


def agent(case):
    return orchestrator.run(case["request"])


SYSTEMS = {
    "agent": agent,                                                       # final design
    "baseline": lambda case: baseline.run(case["request"]),               # one-call RAG (§4.2 baseline)
    "single": lambda case: single.run(case["request"]),                   # F3: one agent, all tools
    "agent_opt": with_settings(agent, COMPACT_SPEC=True),                 # F7: smaller Explainer prompt
    "agent_norag": with_settings(agent, RETRIEVAL_ENABLED=False),         # F1: no retrieval
    "agent_strict": with_settings(agent, STRICT_TEACHING=True),           # post-freeze: strict teaching
    "memory_none": with_memory("none"),                                   # F2 configs
    "memory_full": with_memory("full"),
    "memory_summary": with_memory("summary"),
}
SNAPSHOT = ROOT / "eval" / "memory_snapshot.json"
MEMORY_TMP = ROOT / "eval" / ".memory_tmp.json"
CALL_FIELDS = ("agent", "model", "temperature", "thinking_level", "tokens_in", "tokens_out", "tokens_thinking",
               "latency_s", "retries", "wait_s", "fallback")


def git_info() -> dict:
    run = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"),
            "dirty": bool(run("status", "--porcelain", "--", ".", ":!eval/results", ":!agent/memory"))}


def settings() -> dict:
    keys = ["GEN_MODEL", "FAST_MODEL", "FALLBACK_MODEL", "EMBED_MODEL", "THINKING_LEVEL", "MAX_STEPS",
            "MAX_REVISIONS", "MAX_RETRIES", "BACKOFF_BASE_S", "REQUEST_TIMEOUT_MS", "RETRIEVAL_MODE", "TOP_K",
            "WIKI_THRESHOLD", "WIKI_RETRIES", "NUMERIC_TOL", "COMPACT_SPEC",
            "RETRIEVAL_ENABLED", "CONTEXT_BUDGET_TOKENS", "KEEP_TURNS"]
    return {k: getattr(config, k) for k in keys}


def load_cases(split: str, only: list[str] | None) -> list[dict]:
    paths = sorted((ROOT / "eval" / "cases" / split).glob("*.json"))
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in paths if not p.name.startswith("_")]
    cases = [c for c in cases if c.get("grader")]          # retrieval questions without a grader are hit@5-only
    return [c for c in cases if not only or c["id"] in only]


def done_keys(path: Path) -> set:
    if not path.exists():
        return set()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {(r["id"], r["rep"]) for r in rows}


def run_case(case: dict, system: str, rep: int, trace_path: Path, git: dict) -> dict:
    shutil.copy(SNAPSHOT, MEMORY_TMP)                 # fixed starting memory for every case
    config.CONCEPTS_PATH = MEMORY_TMP
    llm.totals.update(retries=0, wait_s=0.0)

    t0 = time.perf_counter()
    state = SYSTEMS[system](case)
    wall = time.perf_counter() - t0                   # includes index loading, retries and rate-limit waits

    try:
        passed, detail = grade(case, state.fields, state.draft)
    except Exception as e:                            # a broken grader must not kill the eval
        passed, detail = False, f"grader error: {type(e).__name__}: {e}"

    trace_path.parent.mkdir(parents=True, exist_ok=True)
    with trace_path.open("w", encoding="utf-8") as fh:
        for event in state.trace:
            fh.write(json.dumps(event, default=str) + "\n")

    calls = [{k: e.get(k) for k in CALL_FIELDS} for e in state.trace if e["type"] == "llm"]
    overrides = {k: v for e in state.trace if e["type"] == "settings_override" for k, v in e.items()
                 if k not in ("t", "type")}
    tools = [{k: e.get(k) for k in ("agent", "tool", "ok", "error", "latency_s", "reason")}
             for e in state.trace if e["type"] == "tool"]
    return {
        "id": case["id"], "rep": rep, "system": system, "grader": case["grader"],
        "request": case["request"], "passed": passed, "detail": detail,
        "status": state.status, "fields": state.fields, "output": state.draft, "errors": state.errors,
        "steps": state.step_count, "critic_verdicts": state.critic_verdicts,
        "sources": [s["chunk_id"] for s in state.sources],
        "wall_s": round(wall, 2), "wait_s": round(llm.totals["wait_s"], 2),
        "wall_minus_wait_s": round(wall - llm.totals["wait_s"], 2), "retries": llm.totals["retries"],
        "calls": calls, "tools": tools,
        "tokens_in": sum(c["tokens_in"] or 0 for c in calls), "tokens_out": sum(c["tokens_out"] or 0 for c in calls),
        "tokens_thinking": sum(c["tokens_thinking"] or 0 for c in calls),
        "faults": sorted(faults.ACTIVE), "run_date": datetime.datetime.now().isoformat(timespec="seconds"),
        **git, "settings": {**settings(), **overrides}, "trace": str(trace_path.relative_to(ROOT)),
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="dev", choices=["dev", "test", "retrieval", "memory"])
    ap.add_argument("--system", default="agent", choices=sorted(SYSTEMS))
    ap.add_argument("--cases", nargs="*", help="only these case ids")
    ap.add_argument("--repeat", type=int, default=0, help="N extra runs per case → repeats.jsonl")
    ap.add_argument("--fault", choices=sorted(faults.NAMES), help="inject one failure → fault_<name>.jsonl")
    args = ap.parse_args()

    faults.ACTIVE.clear()
    if args.fault:
        faults.ACTIVE.add(args.fault)
    kind = f"fault_{args.fault}" if args.fault else ("repeats" if args.repeat else "primary")
    reps = range(1, args.repeat + 1) if args.repeat else [0]
    out_dir = ROOT / "eval" / "results" / args.split / args.system
    out = out_dir / f"{kind}.jsonl"
    out_dir.mkdir(parents=True, exist_ok=True)
    done, git = done_keys(out), git_info()
    if git["dirty"]:
        print("WARNING: uncommitted code changes — results will be marked dirty=true")

    cases = load_cases(args.split, args.cases)
    todo = [(c, r) for c in cases for r in reps if (c["id"], r) not in done]
    print(f"{args.system} on {args.split}/{kind}: {len(cases)} cases, {len(todo)} runs to do "
          f"({len(cases) * len(reps) - len(todo)} already saved) → {out.relative_to(ROOT)}")

    for case, rep in todo:
        print(f"\n▶ {case['id']} rep {rep} ({case['grader']}): {case['request'][:70]}")
        trace = out_dir / "traces" / f"{case['id']}_{kind}{f'_r{rep}' if rep else ''}.jsonl"
        row = run_case(case, args.system, rep, trace, git)
        with out.open("a", encoding="utf-8") as fh:            # append immediately → safe to interrupt
            fh.write(json.dumps(row, default=str) + "\n")
        print(f"  {'PASS' if row['passed'] else 'FAIL'} — {row['detail']}  "
              f"[{row['wall_s']}s, waits {row['wait_s']}s, status={row['status']}]")

    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
    n_pass = sum(r["passed"] for r in rows)
    print(f"\n{'=' * 60}\n{args.system} {args.split}/{kind}: {n_pass}/{len(rows)} passed  → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
