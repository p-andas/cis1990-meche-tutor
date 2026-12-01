# Write-up outline (facts only — write the prose in your own words)

Handout §4.3 order. 6-page limit for §1–5; one page per feature outside the limit. Numbers below are from
`eval/report.md` (test split unless noted). Check the feature list against your approved proposal.

## 1. Task and success criterion
- User: a MechE sophomore (me); tutor for MEAM 2020 thermal-fluids + MEAM 2100 statics/strength of materials.
- Input: a question ("teach me X" or a numeric problem). Output: revision-guide answer + 4 machine-readable fields (ANSWER, CITATIONS, PREREQ_GAPS, NEEDS_INFO).
- Success = per-case programmatic check: numeric within ±2% (pint); cites the right PDF / a Wikipedia excerpt; NEEDS_INFO true + no answer when an input is missing.
- Data: 18 course PDFs → 341 page-bounded chunks; Wikipedia (live MediaWiki API) when course notes don't cover a topic.
- Headline: agent 25/25 on held-out test (Wilson 95% CI 86.7–100%) vs baseline 20/25 (60.9–91.1%).

## 2. Design (figure: `docs/diagram.png`)
- Orchestrator (flash-lite, temp 0): JSON plan — concept, search query, prereqs, needs_external. `agent/agents/orchestrator.py`
- Researcher (no LLM): kb_search always; Wikipedia if top similarity < 0.72 (measured threshold) or needs_external. `agent/agents/researcher.py`
- Explainer (flash-lite, temp 0.3): system prompt = contract + `prompts/revision2.md` loaded at runtime.
- Critic (flash-lite, temp 0): citation ids exist and were supplied; NEEDS_INFO/ANSWER consistent; LLM writes pint script → `python_exec` → Python compares ±2%. ≤ 2 revisions.
- Stop conditions: MAX_STEPS = 8; ≤ 2 revisions; statuses passed / unverified / critic_failed / format_failure / max_steps / error.
- Error handling: tools return {"error"}; retries 2–64 s on 429/5xx/network; per-day 429 fails fast; 503 → gemini-3.1-flash-lite.
- Real tools/data (Agent row needs ≥ 2): course PDF index; Wikipedia API. (python_exec is a calculator — doesn't count.)
- Model choice: gemini-3.5-flash free tier = 20 requests/day → all steps on gemini-3.5-flash-lite (DECISIONS.md).

## 3. Evaluation protocol and evidence (`eval/PROTOCOL.md`)
- Splits: dev 4 (tuning), test 25 held out (10 numeric, 8 cite-a-PDF, 4 Wikipedia, 3 missing-input), retrieval 20, memory 15.
- Freeze: tag `eval-freeze` = `ca14c71`; evaluated code identical (git diff empty); 5 inspections; no changes after.
- Baseline: same retrieval + one Explainer call, same model/format (justification: `agent/agents/baseline.py`).
- One primary run per case per system; repeats 5 cases × 3 (test_001, 004, 011, 019, 023), chosen before running.
- Table — pass rates (report "Primary pass rates"): agent 25/25 100% [86.7, 100]; baseline 20/25 80% [60.9, 91.1]; single 23/25 92% [75.0, 97.8]; agent_opt 23/25 92% [75.0, 97.8].
- Table — paired (report "Paired comparisons"): agent vs baseline 20 both / 5 agent-only / 0 / 0, diff +20.0%, bootstrap 95% CI [4.0, 36.0] → agent better. vs single +8.0% [0.0, 20.0] inconclusive. vs agent_opt +8.0% [0.0, 20.0] inconclusive.
- Repeats: agent 15/15, single 15/15, baseline 11/15 (test_019 0/3, test_011 2/3).
- Settings: models, temperature 0 / 0.3, thinking low, retry policy, Wikipedia access dates, run dates 2026-11-30/12-01 → PROTOCOL.md.
- Evidence paths: `eval/results/test/<system>/primary.jsonl`, `repeats.jsonl`, `traces/`.

## 4. Failures, cost, latency
- Failure categories (`eval/failures.md`, 8 categories with traces): over-strict "no assumed inputs" (g = 9.81 refused) · weak Wikipedia query from raw request · course notes preferred over required external source · guessed a missing input (single, Cd = 0.3) · Critic false positive on teach request · keyword grader brittleness · unhandled network error in summariser · no total deadline on Wikipedia call.
- Latency method: perf_counter wall time per case incl. index loading, Wikipedia, retries, sleeps; excl. Python start-up and grading; also reported minus retry waits.
- Latency (s, mean / median / p95): agent 9.4 / 6.9 / 21.1 (excl. waits 7.0 mean, 10.8 p95); baseline 4.2 / 3.8 / 7.4; single 9.6 / 7.4 / 23.1; agent_opt 12.6 mean excl. the 31,314 s outlier (raw mean 1264.6, median 8.8).
- Cost per task at list price (flash-lite $0.30 / $2.50 per 1M, checked 2026-11-30): agent $0.0071, baseline $0.0050, single $0.0074, agent_opt $0.0075. Actual spend $0 (free tier). Embeddings excluded (no token counts).
- Tokens per task (in / out / thinking): agent 7,427 / 1,292 / 662; single 15,448 / 1,121 / 0.
- Injected faults: 8/8 runs completed without crashing (table "Injected-fault runs").

## 5. Limitations and next steps
- 25 test cases → wide CIs; p95 is close to the slowest runs.
- Cases and answers drafted with Claude Code (`eval/answer_scripts/make_cases.py`), then reviewed and verified by me (PROTOCOL).
- Retrieval gold labelled by keyword → favours lexical methods (ceiling effect in F1).
- Free tier: forced flash-lite; network outage incidents.
- Over-strict constants rule; Critic runs numeric check on teaching answers.
- Cut scope: web search beyond Wikipedia. (Examiner, interview, diagrams, PDF were added after the freeze — see Extensions.)
- Mastery only moves unseen → seen.

---

## F1 — Retrieval (10)
- Implementation (2): embeddings (`gemini-embedding-2`) + documented chunking (1200 chars, 200 overlap, page-bounded) — `ingest.py`, `agent/kb.py`.
- Architecture (2): saved index (`index/embeddings.npy` + `chunks.json`) + course/source filters (`kb.search`); hybrid BM25 + embedding RRF fusion (`kb.py:85`).
- Evaluation (4): `eval/retrieval_report.md` — hit@5 on 20 labelled questions: TF-IDF 20/20, BM25 20/20, embed 19/20, hybrid 20/20; search time 26 / 35 / 8 / 33 ms. With vs without retrieval (report "F1"): 18/20 vs 20/20, diff −10% [−25, 0] inconclusive; tokens in 6,055 vs 4,695; $0.0059 vs $0.0047.
- Analysis (2): embed miss ret_003 "couple moment" (got p.47/42/33, gold p.43); ceiling effect from keyword-labelled gold; no-retrieval passes because questions are general textbook knowledge and keyword grader (ret_001, ret_008 phrasing misses).

## F2 — Memory (10)
- Implementation (2): `agent/memory/session.py` — budget 1500 tokens (chars/4); above it, summarise all but last 2 turns.
- Architecture (3): persisted `agent/memory/sessions/<id>.json` (turns, summary, facts with timestamps) + `concepts.json`; reload on restart (`run.py --session`); conflict rule newer-wins (README "Session mode").
- Evaluation (3): 15 tasks × 3 configs (report "F2"): none 0/15 [0, 20.4], full 14/15 [70.2, 98.8], summary 13/15 [62.1, 96.3]; summary vs none +86.7% [66.7, 100] better; summary vs full −6.7% [−26.7, 13.3] inconclusive.
- Analysis (2): context tokens 0 / 1,928 / 303; tokens in per task 6,160 / 11,575 / 8,480; corrections passed 0/5, 5/5, 3/5. Errors: mem_014 (summary kept 850 kg/m³, answer refused g), mem_012 (network error), mem_005 full (g refused).

## F3 — Multi-agent (12)
- Implementation (3): four roles with handoffs in every trace (`eval/results/test/agent/traces/*`).
- Architecture (3): Orchestrator controls; shared RunState; MAX_STEPS + revision limit (2); one-agent-fails tests: `critic_llm_fail`, `kb_raise`, `wiki_down`, `bad_footer` all complete (1).
- Evaluation (4): full test set vs single: 25/25 vs 23/25, +8% [0, 20] inconclusive; cost $0.0071 vs $0.0074; latency mean 9.4 vs 9.6 s, p95 21.1 vs 23.1 s; tokens in 7,427 vs 15,448.
- Analysis (2): `eval/f3_diffs.md` — helped test_024 (no guessing), helped test_022 (planned external source), hurt test_013 (Critic false positive, 7 calls); bonus test_008 Critic fixed a wrong value.

## F7 — Observability (8)
- Implementation (2): every LLM/tool call traced with input, output, latency, tokens (in/out/thinking), retries, wait time, model, temperature (`agent/llm.py:71`). No secrets in traces (API key never logged).
- Architecture (2): JSONL per run (`traces/`, `eval/results/**/traces/`); searched by `eval/stats.py` / `review.py`.
- Evaluation (2): bottleneck from dev traces = Explainer (88.7% of LLM time, 98.5% of cost). Fix: `agent_opt` drops §11 examples → Explainer input 5,901 → 4,434 tokens/call (−25%) but 23/25 vs 25/25 (inconclusive), more revisions (4 vs 2 cases), latency not improved (median 8.8 vs 6.9 s) → fair negative result; kept the full spec.
- Analysis (2): by step type (test, agent): orchestrator 31.7% of LLM time / 3.1% cost; explainer 61.9% / 92.0%; critic 6.3% / 4.9%; tools kb_search 0.24 s, python_exec 1.12 s, wikipedia 4.95 s.

---

## 6. Additional modes added after the evaluation (put at the end; ~½–1 page)
Suggested framing: same agent, same `run.py`; these optional modes were added after the evaluation freeze, checked on
dev cases only, and are **not** part of the reported test results (evaluated code unchanged — PROTOCOL "Post-freeze extensions").

**What each mode does (one bullet per mode in the write-up)**
- **Practice mode** — `run.py --mode practice "<concept>"` (`agent/agents/examiner.py`)
  - Writes Core / Applied / Stretch problems from the course excerpts (cited).
  - Reference answers computed in python_exec with pint, never taken from the LLM.
  - Grading: numbers ±2 % with a unit check (code); concept answers by LLM with a rubric (labelled as such).
  - Updates mastery: correct +1, wrong −1, clamped 0–5 → weak concepts reappear as PREREQ_GAPS in later lessons.
- **Mock interview** — `run.py --mode interview [--company X]` (`agent/agents/interviewer.py`)
  - Mix of "why" concept questions, hand calcs (±2 %) and Fermi estimates (within ×10).
  - One follow-up probe after a weak answer, graded on its own rubric; score 2 / 1 / 0 per question.
  - `--company`: questions tailored using Wikipedia (cited). Debrief saved to `output/interviews/<Company>/`.
- **Diagrams** — `--diagrams` (`agent/agents/diagram.py`)
  - Searches Wikimedia Commons; a vision check scores each image 0–3 (shows concept / labels readable / notation consistent); keeps ≥ 2, with source, author, licence.
  - Explains each diagram: type, key for every label (translated), how to read it.
  - Fallback: if no image qualifies, draws a matplotlib plot when the concept is a numeric relation (values from python_exec).
- **PDF export** — `--pdf` (`agent/export.py`): markdown → HTML (KaTeX equations, embedded images) → PDF via Playwright + Edge; saved to `output/<mode>/<Topic>/`.
- **Strict teaching** — `--strict` (`agent/teach_check.py`): checklist at the end of the prompt + 10 code-checked revision-guide rules fed back through the Critic.
- **Automatic backups** (always on, failure path only): model chain 3.5-flash-lite → 3.1-flash-lite → 3.8-flash → 3.5-flash on daily quota / overload; BM25 course search when the embedding quota is gone.

**Evidence (dev checks only — `eval/results/dev/extensions/`)**
| Check | Result |
|---|---|
| Practice: correct / wrong answers | mastery 2 → 5 / 3 → 0 |
| Interview (no company) | all three question types 2/2; debrief written |
| Interview (company) | blocked by API quota on the day |
| Diagrams (truss, Venturi) | best image 3/3, 2/3 |
| Plot fallback | drag-vs-speed plotted; a procedure correctly not plotted |
| PDF export | ~190 KB PDFs with rendered equations, tables, images |
| Injected faults (Commons down, vision fails, no PDF renderer) | all complete with a clear message |
| Strict vs default teaching, 6 non-test topics | spec compliance 82 % → 100 %; design-rationale tip 0/6 → 6/6 |
| Total | 12 / 13 checks pass |

**What testing these modes found (good material for one short paragraph)**
- Generated answer code sometimes dropped units or redefined the unit registry → fixed (declared unit attached, registry lines stripped).
- Interview follow-ups were first graded against the wrong rubric (a correct answer scored 0) → fixed after a live test.
- Wikimedia thumbnail URLs broke image file names in PDFs → fixed (images embedded).
- The vision check is lenient (a photo of an astronaut on a truss scored 2/3).
- Free-tier limits: 500 generation and 1,000 embedding requests per day per model were used up → motivated the automatic backups.
- Saved test answers followed only 73 % of the revision-guide rules (design rationale missing in 24/25) → motivated strict mode.

**Limitation to state:** these modes were not evaluated on a held-out set; the rerun of the 4 dev cases after the merge was 3/4, with the 4th lost to the API quota (waiver recorded in PROTOCOL).
