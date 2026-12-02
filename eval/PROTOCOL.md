# Evaluation protocol

Follows CIS 1990 handout §4.2.

## Cases and authorship
| Split | Location | Count | Written by | Use |
|---|---|---|---|---|
| dev | `eval/cases/dev/` | 4 | Drafted with Claude Code (AI assistant) at Andreas's direction; reviewed and verified by Andreas. dev_001 load (100 kN) chosen because the slide gives it only in a figure | used while changing code and prompts |
| test | `eval/cases/test/` | 25 (10 numeric, 8 cite-a-course-PDF, 4 need-Wikipedia, 3 missing-input) | Generated with Claude Code at Andreas's direction by `eval/answer_scripts/make_cases.py`, before the freeze; every case and answer reviewed and verified by Andreas | held out; run only after the freeze below |
| retrieval | `eval/cases/retrieval/` | 20 (gold source + pages; keyword answer check) | Generated with Claude Code by the same script; gold pages from keyword hits in the index; reviewed and verified by Andreas | F1 retrieval comparison and with/without retrieval |
| memory | `eval/cases/memory/` | 15 (5 with a corrected value) | Generated with Claude Code by the same script; reviewed and verified by Andreas | F2 memory comparison |

Numeric answers are computed independently with pint in `eval/answer_scripts/make_cases.py` (never imported by
the agent). Andreas reviewed and verified every case and answer; the script can be rerun to
reproduce the numbers. Retrieval gold pages = pages of the gold PDF containing the topic keyword. All case files are checked
by `python eval/validate_cases.py` without running the agent.

Test answers never appear in prompts, retrieval data or code. They are read only by `eval/graders.py` after a run.

## Freeze
- Design, prompts and grading rules frozen at commit `ca14c7179c67e18faf807b1426423b6be2e76144`, tagged `eval-freeze` (2026-11-30).
- Test results inspected: 5 times — 1 progress check of saved rows during the run, then `stats.py` and `review.py`
  twice each after all runs finished (plus reading individual failed traces for the failure analysis).
- Changes after first inspecting test results: **none to the agent, prompts, cases or graders.** Analysis-only
  changes: `stats.py` presentation (median column, outlier note, Wilson bounds clamped to [0, 1], column labels) and
  `review.py` output file names. No case was tuned on.
- Results commits: 212 rows at `ad17801`, 22 rows at `2bc068b` (resumed run, flagged dirty because `DECISIONS.md`
  was being edited). `git diff eval-freeze 2bc068b -- agent prompts eval/graders.py eval/run_eval.py run.py ingest.py`
  is empty: the evaluated code is identical to the freeze. Post-freeze commits add only `eval/run_all.py`
  (orchestration) and documentation.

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
| Wikipedia data version | live MediaWiki API (en.wikipedia.org), accessed 2026-11-30 and 2026-12-01 |
| Course index | 18 PDFs → 341 chunks (`ingest.py`, 1200-char chunks, 200 overlap, page-bounded) |
| Run dates | test / retrieval / memory runs 2026-11-30 23:45 to 2026-12-01 10:28 (local time; per row `run_date`); dev runs 2026-11-30 |

Every row in `eval/results/<split>/<system>/*.jsonl` stores the commit hash, a dirty flag, all settings above,
per-call model / temperature / tokens / retries, and a trace path.

## Runs
- **Primary**: one run per case per system → `primary.jsonl` (the pass-rate denominator).
- **Repeats**: 5 representative cases × 3 extra runs per system → `repeats.jsonl`, reported separately.
  Cases chosen before any test run: test_001 (thermal numeric), test_004 (statics numeric), test_011 (cite L06),
  test_019 (needs Wikipedia), test_023 (missing input) — one per grader type plus both courses.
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

## Prices
`eval/prices.json`: Gemini Developer API paid Standard tier, checked 2026-11-30 at
https://ai.google.dev/gemini-api/docs/pricing. flash-lite $0.30 / $2.50 per 1M input / output tokens (thinking billed
as output). Actual spend $0 (free tier).

## Known deviations
- Network outage overnight 2026-11-30/12-01: the run driver crashed at memory_summary mem_013 (unsaved, re-run after
  the network returned); mem_012 was saved as an `error` row and counts as a failure; agent_opt test_004 includes
  a 31,308 s Wikipedia call (kept; reported with and without it). See `eval/failures.md` categories 7–8.
- Dev runs on 2026-11-30 were partly made while `run_eval.py` was being edited, so some dev rows are marked
  `dirty: true`. Dev results are not reported as held-out evidence.

## Post-freeze extensions (not part of the reported results)
Branch `extensions` adds practice mode (Examiner), mock interview, Diagram agent and PDF export — all opt-in.
- **Check 1 — diff of evaluated pipeline files vs `eval-freeze`** (`orchestrator, researcher, explainer, critic,
  baseline, single, llm, kb, config, fields, units, state, faults, tools/, memory/store, memory/session, prompts/,
  run.py, eval/run_eval.py, eval/graders.py, ingest.py`): 3 files changed, 83 insertions, 1 deletion —
  `faults.py` (+4 fault names), `memory/store.py` (+`record_result`, existing functions unchanged), `run.py`
  (+opt-in modes/flags; the only removed line makes the `request` argument optional, and learn mode errors if it is
  missing). No change to any agent, tool, prompt, grader or the eval runner. **PASS**
- **Check 2 — agent on the 4 dev cases** (`uv run python eval/ext_checks.py --regression`, commit `590b158`,
  2026-12-01 12:31 ET): **3/4** — dev_001, dev_002, dev_003 pass; dev_004 failed because both its kb_search and its
  Wikipedia call hit the Gemini free-tier **embedding quota** (HTTP 429, "exceeded your current quota"), not because of
  a code change (`eval/results/dev/extensions/regression_agent.jsonl`, trace `traces/regression_dev_004.jsonl`).
  **Waiver (author's decision, 2026-12-01):** merged on the strength of check 1 (additive-only diff) plus 3/4 with the
  4th failing on infrastructure. Merge commit `93f68d3`. Rerun after the quota resets; if it is not 4/4, revert it.
- Extension dev checks: `eval/results/dev/extensions/checks.jsonl` — 12/13 pass; ext_interview_2 (company-tailored
  interview) blocked by the embedding quota and a Wikimedia HTTP 429 rate limit.
- Strict teaching mode (added after the merge): flag-guarded hooks in `explainer.py` and `critic.py`
  (`if config.STRICT_TEACHING:` — default False), new `agent/teach_check.py`, `--strict` in run.py, `agent_strict`
  in run_eval. The only modified lines are two import lines that also import teach_check; default behaviour
  unchanged. Dev-only comparison:
  `eval/results/dev/extensions/teach_compare.jsonl`.
- Automatic backups (failure path only): `llm.call` backup chain on daily-quota 429 / 404 / 503, BM25 backup in
  `kb_search` and Wikipedia ranking when the embedding quota is used up. None of the 254 evaluated rows hit a
  daily-quota or 404 error (checked), so reported results are unaffected; under normal conditions behaviour is identical.
- Case metadata (2026-12-01, after all runs): the `author` field in the test, retrieval and memory case files and in
  `make_cases.py` changed from "Claude Code (drafted) — verify" to "Claude Code (drafted); reviewed and verified by
  Andreas", recording the review above. No grader or agent reads this field; questions, expected answers and
  graders are unchanged, and nothing was rerun.
