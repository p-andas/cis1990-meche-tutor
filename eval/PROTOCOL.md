# Evaluation protocol

Follows CIS 1990 handout §4.2. Fields marked **TO FILL** are completed when the event happens.

## Cases and authorship
| Split | Location | Count | Written by | Use |
|---|---|---|---|---|
| dev | `eval/cases/dev/` | 4 | dev_001–003 drafted with Claude Code and checked by me; dev_004 (Wikipedia) drafted with Claude Code | used while changing code and prompts |
| test | `eval/cases/test/` | **TO FILL** (≥25) | me | held out; run only after the freeze below |
| retrieval | `eval/cases/retrieval/` | **TO FILL** (20) | me (gold source labels) | F1 retrieval comparison |

Test answers never appear in prompts, retrieval data or code. They are read only by `eval/graders.py` after a run.

## Freeze
- Design, prompts and grading rules frozen at commit **TO FILL**, tagged `eval-freeze` (`git tag eval-freeze`).
- Test results inspected: **TO FILL** times (each `stats.py` run = one inspection).
- Changes after first inspecting test results: **TO FILL** (none / list). Any case tuned on is relabelled dev
  and replaced with a fresh test case.

## Systems compared (same cases, same information, same limits)
| System | What it is | Command |
|---|---|---|
| agent | Orchestrator → Researcher → Explainer ⇄ Critic (≤ 2 revisions, MAX_STEPS 8) | `--system agent` |
| baseline | same retrieval (course index + same Wikipedia rule) → one Explainer call; no plan, no Critic | `--system baseline` |
| single | one LLM with kb_search, wikipedia, python_exec via function calling; ≤ 8 model turns | `--system single` |
| agent_norag | agent with retrieval switched off (F1 ablation) | `--system agent_norag` |

Baseline justification: it is the standard RAG pipeline a student would build first, and gets the same model,
index, Wikipedia rule and output format; it removes only planning and verification. See `agent/agents/baseline.py`.

## Model and run settings
| Setting | Value |
|---|---|
| All generation (Orchestrator, Explainer, Critic, baseline, single) | `gemini-3.5-flash-lite` (provider alias; no fixed version exposed) |
| 503 fallback | `gemini-3.1-flash-lite` (each call logs which model actually answered) |
| Why not `gemini-3.5-flash` | free tier = 20 requests/day (error message 2026-11-30 also showed the alias is served as `gemini-3.6-flash`); the first dev runs used it and are archived in `eval/results/legacy/dev_gemini-3.5-flash/` |
| Embeddings | `gemini-embedding-2` |
| Temperature | Orchestrator 0.0, Critic 0.0, Explainer 0.3, baseline 0.3, single 0.3 |
| Thinking | `thinking_level = low` for all calls |
| Retry policy | up to 6 retries on 429 / 5xx / network errors, waits 2, 4, 8, 16, 32, 64 s; a per-day quota 429 is not retried; on 503 switch to the fallback model; 60 s timeout per request; SDK retries off. Wikipedia: 2 retries (1 s, 2 s), 10 s timeout |
| Wikipedia data version | live MediaWiki API (en.wikipedia.org), accessed on the run dates below |
| Course index | 18 PDFs → 341 chunks (`ingest.py`, 1200-char chunks, 200 overlap, page-bounded) |
| Run dates | **TO FILL** (also stored per row as `run_date`) |

Every row in `eval/results/<split>/<system>/*.jsonl` stores the commit hash, a dirty flag, all settings above,
per-call model / temperature / tokens / retries, and a trace path.

## Runs
- **Primary**: one run per case per system → `primary.jsonl` (the pass-rate denominator).
- **Repeats**: 5 representative cases × 3 extra runs per system → `repeats.jsonl`, reported separately.
  Cases chosen: **TO FILL** (reason: one per grader type + one Wikipedia + one long numeric).
- **Injected faults** (agent): `wiki_down`, `kb_raise`, `critic_llm_fail`, `bad_footer` → `fault_<name>.jsonl`.
- Interrupted runs resume from the last saved row. A case that ended in an API error stays in the results
  as a failure (it is not silently re-run).

## Latency method
Wall-clock per case with `time.perf_counter()` around the system call in `run_eval.py`. Included: loading the
index from disk on each search, Wikipedia calls, retries and rate-limit sleeps. Excluded: Python start-up,
grading, writing results. Time spent sleeping in retry back-off is summed separately (`wait_s`) and reported
both with and without it. All runs on the free tier, so waits reflect free-tier rate limits.

## Statistics (`python eval/stats.py`)
Wilson 95% interval per pass rate; paired counts (both / agent-only / other-only / neither); paired bootstrap
95% interval on the pass-rate difference (10,000 resamples of whole cases, seed 0) — inconclusive if it contains 0;
mean and p95 latency; cost per task at list prices from `eval/prices.json` (source and date there).

## Known deviations
- Dev runs on 2026-11-30 were partly made while `run_eval.py` was being edited, so some dev rows are marked
  `dirty: true`. Dev results are not reported as held-out evidence.
