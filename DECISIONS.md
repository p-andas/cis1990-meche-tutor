# Decisions log

One line each: decision — reason. Newest at the bottom.

## Budget (2026-11-30)
- Free-tier daily limit for `gemini-3.5-flash-lite` is not published (rate-limit page lists no free-tier rows; per-project limits only in AI Studio). `gemini-3.5-flash` returned "limit: 20 requests/day". Assume flash-lite is higher but unknown — run in priority order and stop cleanly on a per-day 429.
- Estimated LLM calls (from dev averages: agent 2.5/case, baseline 1, single 3.8, agent_opt 2.5):
  test primary 4 systems × 25 ≈ 246 · repeats 5 cases × 3 × (agent, baseline, single) ≈ 110 · F1 agent + agent_norag on 20 ≈ 100 ·
  F2 15 tasks × 3 configs ≈ 128 · test faults 2 cases × 4 ≈ 20 · dev checks ≈ 25 → **≈ 630 calls** (+ embedding calls, separate quota).
- Priority if the quota runs out: agent, baseline primary > repeats (agent, baseline) > single primary > agent_opt primary > F1 with/without > F2 > single repeats > test faults.

## Design and scope
- Switched every generation step to `gemini-3.5-flash-lite` — `gemini-3.5-flash` free tier is 20 requests/day (hit on 2026-11-30); flash-lite passed all dev cases.
- 503 fallback = `gemini-3.1-flash-lite` — a different model with its own quota; every call logs which model answered.
- A per-day 429 is not retried — sleeping cannot fix a daily quota and only inflated latency (126–188 s waits seen on dev).
- F7 bottleneck = Explainer prompt size — dev traces: Explainer = 88.7% of LLM time and 98.5% of cost; ~half its 5.4k input tokens are §11 worked examples of the format spec. Fix: `COMPACT_SPEC` flag (system `agent_opt`) drops §11.
- F2 token count = characters / 4 — Gemini does not return token counts for arbitrary text without an extra API call; 4 chars/token is the usual English estimate and is only used for the budget check.
- F2 conflicting facts: the summariser is told to keep only corrected values, facts are stored with a timestamp and a later summary overwrites the same name; recent turns are sent verbatim and the prompt says they override the facts table.
- F2 eval replays only the student's earlier turns (no assistant replies) — keeps cost at one agent run per task; the final answer still depends on the earlier turns.
- F2 session file keeps turns/summary/facts; mastery stays in the shared `agent/memory/concepts.json` — mastery is about the student, not one conversation.
- F1 correctness with vs without retrieval uses a `keywords` grader (required terms, '|' alternatives) on the 20 retrieval questions — citation graders would trivially fail without retrieval; keyword checks are programmatic per §4.2.
- F1 hybrid search (BM25 + embeddings, reciprocal-rank fusion) and course/source filters already existed (`agent/kb.py`); default mode stays `embed` until the retrieval comparison is in.

## Cases
- Test mix 10 numeric / 8 course-citation / 4 Wikipedia / 3 needs-info — matches the requested ~10/~8/3–4/3–4 and covers both courses and both data sources.
- Wikipedia topics = fatigue/S-N, creep, Charpy, Carnot — each has 0 keyword hits in the course index, so a correct answer must come from Wikipedia.
- Numeric cases use textbook relations from the course topics with round inputs; answers computed with pint in `eval/answer_scripts/make_cases.py`.
- Retrieval gold pages come from keyword hits in `index/chunks.json` — objective and reproducible instead of hand-picked.
- Memory tasks: facts each followed by 5 filler turns plus 6 trailing filler turns — guarantees history > 1500-token budget and that facts are not in the last 2 turns, so the summary must carry them.
- Repeat cases fixed before any test run: test_001, test_004, test_011, test_019, test_023 — one per grader type, both courses, one Wikipedia case.
- PROTOCOL case-authorship lines left as "TODO (Andreas)" as instructed.

## Runs and analysis
- `eval/run_all.py` added after the freeze (orchestration only) — a per-day 429 must not be saved as a failed case, and run_eval.py could not be changed post-freeze.
- Git state recorded once at the start of run_all — writing docs while runs are in progress must not mark result rows dirty.
- F1 retrieval comparison: TF-IDF 20/20, BM25 20/20, hybrid 20/20, embed 19/20 — ceiling effect; gold pages were labelled by keyword, which favours word-matching methods (stated as a limitation, not hidden). Default retrieval mode stays `embed` (frozen design).
- Run interrupted at memory/memory_summary case 13 by a network outage (DNS `getaddrinfo failed`); the session summariser (`session.compress`) does not catch `LLMError`, so the driver crashed before saving that row. Resumed after the network returned instead of changing frozen code — the unsaved case simply ran again; the unhandled error is recorded as an observed failure (F2 / error handling) for the write-up.
- agent_opt test_004 took 31,313 s: one Wikipedia call lasted 31,308 s (run spanned the overnight network outage / laptop sleep). Kept as the primary run (no cherry-picking); latency reported as raw mean, median and mean excluding this flagged run. Finding: `requests` timeout is per socket read, not a total deadline.
- dist/ is gitignored — it holds the archive of a commit, so committing it would make the archive stale immediately; regenerate locally and upload.

## Extensions after the freeze (2026-12-01)
- My earlier "not started" note was wrong: Git Bash ignored `TZ=America/New_York`, so 15:47 UTC was read as ET. Work restarted at 10:49 ET on branch `extensions`.
- All four features opt-in (`--mode practice|interview`, `--diagrams`, `--pdf`); default learn path and `eval/run_eval.py` untouched — protects the evaluated results.
- Mastery score 0–5 stored next to the existing level (`record_result`: +1 correct, −1 wrong); level derived from the score so the Explainer's PREREQ_GAPS logic works unchanged; first update starts from the current level's index.
- Interview mastery: score 2 → +1, 0 → −1, 1 (recovered on follow-up) → unchanged — a recovered answer is neither mastery nor a miss.
- One LLM call writes all problems/questions (with pint code) — keeps calls low on the free tier; references always from python_exec.
- Generated reference code: lines redefining `Q_`/`ureg`/importing pint are stripped (seen in dev: `Q_ = pint.UnitRegistry()` broke the sandbox's registry); a unitless RESULT gets the problem's declared unit — otherwise the unit check is meaningless.
- Fermi grading: within a factor of 10 of the reference estimate (order-of-magnitude band).
- Diagrams: Wikimedia Commons (free, licensed, attributable); vision score = count of 3 yes/no checks (deterministic from the JSON); keep ≤ 2 with score ≥ 2.
- Plot fallback (added on request): if no image qualifies (or Commons is down) and the LLM says the concept is a numeric relation, it writes numpy code that only prints xs/ys; python_exec runs it; matplotlib (pinned) draws locally — model code never touches files.
- PDF: markdown → HTML → PDF with Playwright driving the Edge browser that ships with Windows (no browser download, no GTK/LaTeX); KaTeX from jsDelivr for equations; HTML kept if rendering fails.
- `output/` gitignored — generated PDFs, debriefs and cached images are user output, not source.
- Dev-check "wrong" answers use 100× the reference — 3× was still inside the ×10 Fermi band (a check-script bug found in the first run).
- Embedding quota (gemini-embedding-2, free tier 1,000 requests/day) exhausted ~12:14 ET; a probe at 12:30 succeeded but the regression run hit 429 again on dev_004; Wikimedia also returned HTTP 429. Not bypassed (extra projects/keys or rotating requests would break the providers' terms).
- Merged to master with a logged waiver (author's choice): check 1 PASS (additive diff), check 2 = 3/4 with dev_004 failing on the quota 429 only. To be rerun after the reset; revert the merge if not 4/4.
- Interview follow-ups (fixed after a live test): the follow-up is graded on its own rubric with both answers in view, its feedback is shown, and the grader accepts engineering shorthand ('equil', 'compat eqs') — the first version showed the first answer's feedback and judged a correct follow-up against the full original rubric.
- Diagram images in PDFs (fixed after a live test): file type taken from the URL path (Commons thumbnails carry ?utm_ query strings), and local images are embedded as base64 data URIs so spaces in the project path can't break them; PDF/HTML/debrief locations are printed as file:/// links (Ctrl+click opens them).
- Strict teaching (`--strict`, opt-in): flash-lite drops subtle spec rules in a 13k-char prompt (saved test answers: mean spec score 0.73; design-rationale Tip missing in 24/25). Fix in the harness, not the model: a 10-item checklist at the END of the system prompt (recency) + code checks of the same rules turned into Critic revision issues. Rules are text checks (cheap, deterministic, explainable); skipped when NEEDS_INFO is true. Dev result: 82% → 100%, rationale 0/6 → 6/6, drafts 1.7 → 1.8.
- Automatic backups (after a live run died on the flash-lite daily quota, 500 requests/day): generation tries the agent's model then `FALLBACK_MODELS` (gemini-3.1-flash-lite, gemini-3.8-flash, gemini-3.5-flash — each has its own free quota). Daily-quota 429 or 404 → model skipped for the rest of the run; 503 → skipped for this call; if every model is busy, wait 2, 4, 8 … s and go round the chain again (the first version waited ~2 min on the last model while an earlier one had recovered). Course search falls back to BM25 when the embedding quota is gone (index vectors are gemini-embedding-2, so another embedding model can't be mixed in); Wikipedia excerpts are ranked by BM25 in that case. Using each model's own published quota is normal use, not circumvention.
- Diagram legend (after a live test where a Rankine schematic was unreadable without knowing its symbols): the vision call also returns diagram type, a key for every visible label (non-English labels translated, 'unclear' instead of guessing) and how to read it; rendered under each image. No extra API calls.
- Output layout (after a usability complaint): output/<learn|practice|interviews>/<Topic>/<Label> (YYYY-MM-DD HH-MM).pdf|md, topic from the plan's concept (not the raw sentence), HTML deleted once the PDF exists, dev-check output in output/_dev-checks. Existing files migrated.
