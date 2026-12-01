"""Statistics from SAVED results only (no model calls). Writes eval/report.md.

    python eval/stats.py              # test split (default)
    python eval/stats.py --split dev

Implements handout §4.2: pass counts + Wilson 95% CI per system; paired counts and a paired bootstrap
95% CI (10,000 resamples of whole cases) for each comparison with the agent; mean and p95 latency with and
without retry waits; repeat spread; cost per task at list prices; cost/latency by step type (F7);
injected-fault runs.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "eval" / "results"
PRICES = json.loads((ROOT / "eval" / "prices.json").read_text(encoding="utf-8"))
SYSTEMS = ["agent", "baseline", "single", "agent_opt"]


def load(split: str, system: str, kind: str) -> list[dict]:
    """Rows of one results file; if a case was re-run, the last row for (id, rep) wins."""
    path = RESULTS / split / system / f"{kind}.jsonl"
    if not path.exists():
        return []
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            rows[(r["id"], r["rep"])] = r
    return list(rows.values())


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score 95% interval for a proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def paired_bootstrap(a: np.ndarray, b: np.ndarray, n_boot: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """95% CI for mean(a) - mean(b), resampling whole case pairs with replacement."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    diffs = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    return (float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5)))


def call_cost(c: dict) -> float:
    """Input tokens x input price + (output + thinking) tokens x output price."""
    p = PRICES["models"].get(c["model"])
    if p is None:
        return float("nan")
    out_tokens = (c["tokens_out"] or 0) + (c["tokens_thinking"] or 0)
    return ((c["tokens_in"] or 0) * p["input"] + out_tokens * p["output"]) / 1e6


def row_cost(r: dict) -> float:
    return sum(call_cost(c) for c in r["calls"])


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def section_pass_rates(split: str, primary: dict, title: str = "Primary pass rates") -> list[str]:
    out = [f"## {title}", "",
           "One primary run per case per system. 95% CI = Wilson score interval.", "",
           "| System | Passed | n | Pass rate | 95% CI |", "|---|---|---|---|---|"]
    for s, rows in primary.items():
        k, n = sum(r["passed"] for r in rows), len(rows)
        lo, hi = wilson(k, n)
        out.append(f"| {s} | {k} | {n} | {pct(k / n) if n else '-'} | {pct(lo)} – {pct(hi)} |")
    return out + [""]


def section_paired(primary: dict, base: str = "agent", others=("baseline", "single", "agent_opt"),
                   title: str = "Paired comparisons with the agent") -> list[str]:
    out = [f"## {title}", "",
           f"Same cases for both systems. Difference = {base} pass rate − other pass rate; "
           "95% CI from a paired bootstrap (10,000 resamples of whole cases, seed 0). "
           "If the CI includes 0 the comparison is **inconclusive**.", "",
           f"| Comparison | Both pass | {base} only | Other only | Both fail | Diff | 95% CI | Verdict |",
           "|---|---|---|---|---|---|---|---|"]
    agent = {r["id"]: r["passed"] for r in primary.get(base, [])}
    for other in others:
        oth = {r["id"]: r["passed"] for r in primary.get(other, [])}
        ids = sorted(set(agent) & set(oth))
        if not ids:
            continue
        a = np.array([agent[i] for i in ids], dtype=float)
        b = np.array([oth[i] for i in ids], dtype=float)
        both, a_only = int(((a == 1) & (b == 1)).sum()), int(((a == 1) & (b == 0)).sum())
        b_only, neither = int(((a == 0) & (b == 1)).sum()), int(((a == 0) & (b == 0)).sum())
        lo, hi = paired_bootstrap(a, b)
        verdict = "inconclusive" if lo <= 0 <= hi else (f"{base} better" if lo > 0 else f"{other} better")
        out.append(f"| {base} vs {other} (n={len(ids)}) | {both} | {a_only} | {b_only} | {neither} | "
                   f"{pct(a.mean() - b.mean())} | {pct(lo)} – {pct(hi)} | {verdict} |")
    return out + [""]


def section_latency_cost(primary: dict) -> list[str]:
    out = ["## Latency and cost per task (primary runs)", "",
           "Latency = wall-clock time of one case from request to final answer, measured with "
           "`time.perf_counter()` in run_eval.py. It **includes** index loading from disk, Wikipedia calls, "
           "retries and rate-limit waits; the second pair of columns subtracts the time spent sleeping in "
           "retry back-off. It excludes Python start-up and grading. p95 uses numpy's linear interpolation; "
           "with ~25 cases it is close to the slowest runs — a sample estimate, not a guarantee.", "",
           f"Cost = tokens × list price ({PRICES['source']}, checked {PRICES['checked']}); thinking tokens are "
           "billed as output. Embedding calls are excluded (token counts not returned). " + PRICES["free_tier"], "",
           "| System | n | Mean latency (s) | Median (s) | p95 (s) | Mean excl. waits (s) | p95 excl. waits (s) | "
           "Mean LLM calls | Mean tokens in / out / thinking | Cost per task (USD) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for s, rows in primary.items():
        if not rows:
            continue
        w = np.array([r["wall_s"] for r in rows])
        nw = np.array([r["wall_minus_wait_s"] for r in rows])
        cost = np.array([row_cost(r) for r in rows])
        tin, tout, tth = (np.mean([r[k] for r in rows]) for k in ("tokens_in", "tokens_out", "tokens_thinking"))
        out.append(f"| {s} | {len(rows)} | {w.mean():.1f} | {np.median(w):.1f} | {np.percentile(w, 95):.1f} | {nw.mean():.1f} | "
                   f"{np.percentile(nw, 95):.1f} | {np.mean([len(r['calls']) for r in rows]):.1f} | "
                   f"{tin:.0f} / {tout:.0f} / {tth:.0f} | ${cost.mean():.5f} |")
    flagged = [r for rows in primary.values() for r in rows if r["wall_s"] > 600]
    for r in flagged:
        rest = [x["wall_s"] for x in primary[r["system"]] if x is not r]
        out += ["", f"⚠️ {r['system']} {r['id']} took {r['wall_s']:.0f} s (a tool call hung across a network outage / "
                f"machine sleep). It stays in the primary results; {r['system']} mean excluding it = "
                f"{np.mean(rest):.1f} s, p95 = {np.percentile(rest, 95):.1f} s."]
    out += ["", "Prices used:", ""]
    for m, p in PRICES["models"].items():
        out.append(f"- `{m}`: ${p['input']} in" + (f" / ${p['output']} out" if "output" in p else "") +
                   f" per 1M tokens — {p['note']}")
    return out + [""]


def section_by_step(primary: dict) -> list[str]:
    out = ["## Cost and latency by step type (F7)", "",
           "From the per-call records of the **agent** primary runs.", "",
           "| Step | Calls | Mean latency (s) | Share of LLM time | Mean tokens in | Mean tokens out+thinking | "
           "Share of cost |", "|---|---|---|---|---|---|---|"]
    calls = [c for r in primary.get("agent", []) for c in r["calls"]]
    if not calls:
        return out + ["", "(no agent results)", ""]
    total_t = sum(c["latency_s"] for c in calls) or 1
    total_c = sum(call_cost(c) for c in calls) or 1
    by = defaultdict(list)
    for c in calls:
        by[c["agent"]].append(c)
    for step, cs in by.items():
        lat = [c["latency_s"] for c in cs]
        out.append(f"| LLM: {step} | {len(cs)} | {np.mean(lat):.1f} | {pct(sum(lat) / total_t)} | "
                   f"{np.mean([c['tokens_in'] or 0 for c in cs]):.0f} | "
                   f"{np.mean([(c['tokens_out'] or 0) + (c['tokens_thinking'] or 0) for c in cs]):.0f} | "
                   f"{pct(sum(call_cost(c) for c in cs) / total_c)} |")
    tools = defaultdict(list)
    for r in primary.get("agent", []):
        for t in r["tools"]:
            tools[t["tool"]].append(t)
    for name, ts in tools.items():
        lat = [t["latency_s"] or 0 for t in ts]
        fails = sum(1 for t in ts if t["ok"] is False)
        out.append(f"| tool: {name} | {len(ts)} ({fails} failed) | {np.mean(lat):.2f} | – | – | – | – |")
    return out + [""]


def section_repeats(split: str) -> list[str]:
    out = ["## Repeat runs (variability check, not in the pass-rate denominator)", "",
           "| System | Case | Primary | Repeats passed | Latency min / mean / max (s) |", "|---|---|---|---|---|"]
    any_rows = False
    for s in SYSTEMS:
        reps = load(split, s, "repeats")
        prim = {r["id"]: r for r in load(split, s, "primary")}
        by = defaultdict(list)
        for r in reps:
            by[r["id"]].append(r)
        for cid, rs in sorted(by.items()):
            any_rows = True
            runs = rs + ([prim[cid]] if cid in prim else [])
            w = [r["wall_s"] for r in runs]
            out.append(f"| {s} | {cid} | {'pass' if prim.get(cid, {}).get('passed') else 'fail'} | "
                       f"{sum(r['passed'] for r in rs)}/{len(rs)} | {min(w):.1f} / {np.mean(w):.1f} / {max(w):.1f} |")
    return out + ([""] if any_rows else ["", "(no repeat runs yet)", ""])


def section_faults(split: str) -> list[str]:
    out = ["## Injected-fault runs (agent)", "",
           "| Fault | Case | Run completed? | Status | Graded pass | Notes |", "|---|---|---|---|---|---|"]
    found = False
    for split_name in sorted({split, "dev"}):
        for path in sorted((RESULTS / split_name / "agent").glob("fault_*.jsonl")):
            for r in load(split_name, "agent", path.stem):
                found = True
                completed = r["status"] != "error"
                out.append(f"| {', '.join(r['faults'])} | {r['id']} | {'yes' if completed else 'no'} | {r['status']} | "
                           f"{'yes' if r['passed'] else 'no'} | {'; '.join(r['errors'])[:120]} |")
    return out + ([""] if found else ["", "(no fault runs yet)", ""])


def section_f1() -> list[str]:
    rows = {s: load("retrieval", s, "primary") for s in ("agent", "agent_norag")}
    rows = {s: r for s, r in rows.items() if r}
    if not rows:
        return ["## F1: answer correctness with vs without retrieval", "", "(not run)", ""]
    out = section_pass_rates("retrieval", rows, "F1: answer correctness with vs without retrieval "
                             "(20 retrieval questions, keywords grader)")
    out += section_paired(rows, "agent", ("agent_norag",), "F1: paired, with retrieval vs without")
    lat = ["| System | Mean latency (s) | Mean tokens in | Cost per task (USD) |", "|---|---|---|---|"]
    for s_, r in rows.items():
        lat.append(f"| {s_} | {np.mean([x['wall_s'] for x in r]):.1f} | {np.mean([x['tokens_in'] for x in r]):.0f} | "
                   f"${np.mean([row_cost(x) for x in r]):.5f} |")
    return out + lat + [""]


def section_f2() -> list[str]:
    configs = ("memory_none", "memory_full", "memory_summary")
    rows = {s: load("memory", s, "primary") for s in configs}
    rows = {s: r for s, r in rows.items() if r}
    if not rows:
        return ["## F2: memory configurations", "", "(not run)", ""]
    out = section_pass_rates("memory", rows, "F2: memory configurations (15 multi-turn tasks)")
    out += section_paired(rows, "memory_summary", ("memory_none", "memory_full"), "F2: paired, summary vs others")
    out += ["| Config | Mean context tokens (est.) | Mean tokens in (all calls) | Corrections passed | Cost per task (USD) |",
            "|---|---|---|---|---|"]
    corrected = {p.stem for p in (ROOT / "eval" / "cases" / "memory").glob("mem_*.json")
                 if json.loads(p.read_text(encoding="utf-8")).get("correction")}
    for s_, r in rows.items():
        ctx = [e.get("context_tokens", 0) for x in r for e in _trace_events(x, "memory_context")]
        corr = [x for x in r if x["id"] in corrected]
        out.append(f"| {s_} | {np.mean(ctx) if ctx else 0:.0f} | {np.mean([x['tokens_in'] for x in r]):.0f} | "
                   f"{sum(x['passed'] for x in corr)}/{len(corr)} | ${np.mean([row_cost(x) for x in r]):.5f} |")
    return out + [""]


def _trace_events(row: dict, kind: str) -> list[dict]:
    path = ROOT / row["trace"]
    if not path.exists():
        return []
    return [e for e in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if e.get("type") == kind]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    args = ap.parse_args()
    primary = {s: load(args.split, s, "primary") for s in SYSTEMS}
    primary = {s: rows for s, rows in primary.items() if rows}
    if not primary:
        print(f"No results in eval/results/{args.split}/")
        return 1

    commits = sorted({r["commit"][:7] + (" (dirty)" if r["dirty"] else "")
                      for rows in primary.values() for r in rows})
    dates = sorted(r["run_date"][:10] for rows in primary.values() for r in rows)
    lines = [f"# Evaluation report — {args.split} split", "",
             f"Generated by `python eval/stats.py --split {args.split}` from saved results only. "
             f"Commits: {', '.join(commits)}. Run dates: {dates[0]} to {dates[-1]}.", ""]
    lines += section_pass_rates(args.split, primary)
    lines += section_paired(primary)
    lines += section_latency_cost(primary)
    lines += section_by_step(primary)
    lines += section_repeats(args.split)
    lines += section_faults(args.split)
    if args.split == "test":
        lines += section_f1()
        lines += section_f2()

    out = ROOT / "eval" / ("report.md" if args.split == "test" else f"report_{args.split}.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\n→ {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
