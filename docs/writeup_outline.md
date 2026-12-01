# Write-up outline (facts only — write the prose in your own words)

Handout §4.3 order. 6-page limit for §1–5; one page per feature (F1, F2, F3, F7) outside the limit.
Numbers are from `eval/report.md` (test split unless noted) and `eval/results/dev/extensions/`.
Check the feature list against your approved proposal.

**One accuracy rule to keep:** the held-out test numbers (25 cases) measure **learn mode** at the freeze commit.
Practice, interview, diagrams, PDF, strict mode and the backup chain were added after the freeze and checked on
dev cases. Say this once in §3 — everywhere else describe it as one agent.

## 1. Task and success criterion
- User: a MechE sophomore (me) on MEAM 2020 thermal-fluids + MEAM 2100 statics/strength of materials; also interview prep.
- One agent, three modes (`run.py --mode`):
  - **learn** (default): "teach me X" or a numeric problem → revision-guide lesson + 4 machine-readable fields (ANSWER, CITATIONS, PREREQ_GAPS, NEEDS_INFO).
  - **practice**: graded Core / Applied / Stretch problems on a concept; updates my mastery.
  - **interview**: mock technical interview (concept, hand calc, Fermi estimate), optional company tailoring, debrief.
  - Options on any lesson: `--diagrams` (vision-checked images with a key), `--pdf`, `--strict` (enforce the revision-guide rules).
- Data: 18 course PDFs → 341 page-bounded chunks; Wikipedia when course notes don't cover a topic; Wikimedia Commons for diagrams.
- Success criterion (programmatic, per case): numeric answer within ±2 % (pint); cites the right PDF / a Wikipedia excerpt; says NEEDS_INFO with no answer when an input is missing. Practice/interview: grading and mastery updates behave as specified.
- Headline: learn mode 25/25 on held-out test (Wilson 95 % CI 86.7–100 %) vs one-call baseline 20/25 (60.9–91.1 %).

## 2. Design (figure: `docs/diagram.png`)
- **Router**: `--mode` sends the request to learn, practice or interview; all modes share the same tools, data, mastery store, model chain and tracing.
- **Learn mode — four agents** (`agent/agents/`):
  - Orchestrator (temp 0): JSON plan — concept, search query, prereqs, needs_external.
  - Researcher (no LLM): course-notes search always; Wikipedia if best similarity < 0.72 (measured threshold) or needs_external.
  - Explainer (temp 0.3): system prompt = contract + `prompts/revision2.md` loaded at runtime; reads mastery to flag PREREQ_GAPS.
  - Critic (temp 0): citations exist and were supplied; NEEDS_INFO/ANSWER consistent; LLM writes pint script → `python_exec` → Python compares ±2 %. ≤ 2 revision rounds. `--strict` adds 10 code-checked format rules.
- **Practice mode** (Examiner): writes problems from course excerpts (cited); reference answers computed in `python_exec`, never taken from the LLM; numbers graded ±2 % with units, concepts by LLM rubric (labelled); mastery +1 / −1, clamped 0–5.
- **Interview mode** (Interviewer): concept / hand calc (±2 %) / Fermi (within ×10); one follow-up after a weak answer, graded on its own rubric; score 2/1/0; `--company` uses Wikipedia; debrief saved.
- **Diagram agent** (`--diagrams`): Commons search → vision score 0–3 (shows concept, labels readable, notation consistent) → keep ≥ 2 with attribution; explains each diagram (type, key, how to read); matplotlib plot fallback for numeric relations.
- **Output**: PDF via markdown → HTML (KaTeX) → Playwright + Edge; files in `output/<mode>/<Topic>/`.
- **Memory**: `concepts.json` mastery store (all modes); session memory for multi-turn chat (F2).
- **Stop conditions**: MAX_STEPS = 8; ≤ 2 revisions; statuses passed / unverified / critic_failed / format_failure / max_steps / error.
- **Error handling**: tools return {"error"} and the run continues; retries 2–64 s; model backup chain on daily quota / overload; BM25 course search if the embedding quota is gone; 8/8 injected faults complete.
- **Real tools/data (Agent row ≥ 2)**: course PDF index, Wikipedia API, Wikimedia Commons API. (`python_exec` is a calculator — doesn't count.)
- **Model choice**: all steps on gemini-3.5-flash-lite (3.5-flash free tier = 20 requests/day); backups 3.1-flash-lite → 3.8-flash → 3.5-flash.

## 3. Evaluation protocol and evidence (`eval/PROTOCOL.md`)
- **Scope sentence (say once):** held-out test = learn mode at freeze tag `eval-freeze` (`ca14c71`); the other modes were added afterwards and checked on scripted dev cases; evaluated code unchanged since (diff check in PROTOCOL).
- Splits: dev 4 (tuning), test 25 held out (10 numeric, 8 cite-a-PDF, 4 Wikipedia, 3 missing-input), retrieval 20, memory 15, mode checks 13.
- Cases drafted with Claude Code at my direction, reviewed and verified by me; numeric answers computed with pint in `eval/answer_scripts/make_cases.py`.
- Freeze: 5 inspections of test results, no changes after.
- Baseline: same retrieval + one Explainer call, same model/format (justification: `agent/agents/baseline.py`).
- One primary run per case per system; repeats 5 cases × 3 (test_001, 004, 011, 019, 023), chosen before running.
- Table — pass rates: agent 25/25 100 % [86.7, 100]; baseline 20/25 80 % [60.9, 91.1]; single 23/25 92 % [75.0, 97.8]; agent_opt 23/25 92 % [75.0, 97.8].
- Table — paired: agent vs baseline 20 both / 5 agent-only / 0 / 0, +20.0 %, bootstrap CI [4.0, 36.0] → agent better. vs single +8.0 % [0.0, 20.0] inconclusive. vs agent_opt +8.0 % [0.0, 20.0] inconclusive.
- Repeats: agent 15/15, single 15/15, baseline 11/15 (test_019 0/3, test_011 2/3).
- Table — mode checks (dev, `eval/results/dev/extensions/checks.jsonl`, 12/13): practice correct/wrong → mastery 2→5 / 3→0; interview (no company) all question types 2/2; interview (company) blocked by API quota; diagrams best image 3/3 and 2/3; plot fallback 2/2; PDF 2/2; faults (Commons down, vision fails, no renderer) 3/3.
- Strict teaching (dev, `eval/teach_compare.py`, 6 non-test topics): spec compliance 82 % → 100 %; design-rationale tip 0/6 → 6/6; drafts 1.7 → 1.8.
- Settings: models, temperature 0 / 0.3, thinking low, retry policy, Wikipedia access dates, run dates 2026-11-30/12-01 → PROTOCOL.md.
- Evidence paths: `eval/results/test/<system>/primary.jsonl`, `repeats.jsonl`, `traces/`; `eval/results/dev/extensions/`.

## 4. Failures, cost, latency
- Failure categories (`eval/failures.md`, 8 with traces): over-strict "no assumed inputs" (g = 9.81 refused) · weak Wikipedia query from the raw request · course notes preferred over the required external source · guessed a missing input (single, Cd = 0.3) · Critic false positive on a teach request · keyword-grader brittleness · unhandled network error in the summariser · no total deadline on the Wikipedia call.
- Found while building/testing the modes: generated answer code dropped units or redefined the unit registry (fixed); interview follow-ups graded against the wrong rubric — a correct answer scored 0 (fixed); Commons URLs broke PDF images (fixed); vision check lenient (astronaut photo on a truss scored 2/3); saved test answers followed only 73 % of revision-guide rules, design rationale missing 24/25 (→ strict mode); daily quotas (500 generation, 1,000 embedding requests) ran out (→ backup chain).
- Latency method: perf_counter wall time per case incl. index loading, Wikipedia, retries, sleeps; excl. Python start-up and grading; also reported minus retry waits.
- Latency (s, mean / median / p95): agent 9.4 / 6.9 / 21.1 (excl. waits 7.0 mean, 10.8 p95); baseline 4.2 / 3.8 / 7.4; single 9.6 / 7.4 / 23.1; agent_opt 12.6 mean excl. one 31,314 s outlier (network outage).
- Cost per task at list price (flash-lite $0.30 / $2.50 per 1M, checked 2026-11-30): agent $0.0071, baseline $0.0050, single $0.0074, agent_opt $0.0075. Actual spend $0 (free tier). Embeddings excluded.
- Tokens per task (in / out / thinking): agent 7,427 / 1,292 / 662; single 15,448 / 1,121 / 0.

## 5. Limitations and next steps
- 25 test cases → wide CIs; p95 is close to the slowest runs.
- Practice, interview, diagrams, PDF and strict mode were checked on dev cases only — next step: a held-out set for them (e.g. 20 graded practice answers, 10 interviews with a human rating).
- The post-merge rerun of the 4 dev cases was 3/4 — the 4th lost to the API quota (waiver in PROTOCOL).
- Retrieval gold labelled by keyword → favours lexical methods (ceiling effect in F1).
- Free tier: forced flash-lite; quota and network incidents.
- Over-strict constants rule; Critic runs the numeric check on teaching answers; vision check is lenient.
- Not built: web search beyond Wikipedia.

---

## F1 — Retrieval (10)
- Implementation (2): embeddings (`gemini-embedding-2`) + documented chunking (1200 chars, 200 overlap, page-bounded) — `ingest.py`, `agent/kb.py`.
- Architecture (2): saved index (`index/embeddings.npy` + `chunks.json`) + course/source filters (`kb.search`); hybrid BM25 + embedding RRF fusion (`kb.py:85`); BM25 also used automatically when the embedding quota is gone.
- Evaluation (4): `eval/retrieval_report.md` — hit@5 on 20 labelled questions: TF-IDF 20/20, BM25 20/20, embed 19/20, hybrid 20/20; search time 26 / 35 / 8 / 33 ms. With vs without retrieval (report "F1"): 18/20 vs 20/20, diff −10 % [−25, 0] inconclusive; tokens in 6,055 vs 4,695; $0.0059 vs $0.0047.
- Analysis (2): embed miss ret_003 "couple moment" (got p.47/42/33, gold p.43); ceiling effect from keyword-labelled gold; no-retrieval passes because questions are general textbook knowledge and the keyword grader is strict (ret_001, ret_008 phrasing misses).

## F2 — Memory (10)
- Implementation (2): `agent/memory/session.py` — budget 1500 tokens (chars/4); above it, summarise all but the last 2 turns.
- Architecture (3): persisted `agent/memory/sessions/<id>.json` (turns, summary, facts with timestamps) + `concepts.json` mastery (updated by learn, practice and interview); reload on restart (`run.py --session`); conflict rule newer-wins (README "Session mode").
- Evaluation (3): 15 tasks × 3 configs (report "F2"): none 0/15 [0, 20.4], full 14/15 [70.2, 98.8], summary 13/15 [62.1, 96.3]; summary vs none +86.7 % [66.7, 100] better; summary vs full −6.7 % [−26.7, 13.3] inconclusive.
- Analysis (2): context tokens 0 / 1,928 / 303; tokens in per task 6,160 / 11,575 / 8,480; corrections passed 0/5, 5/5, 3/5. Errors: mem_014 (summary kept 850 kg/m³, answer refused g), mem_012 (network error), mem_005 full (g refused).

## F3 — Multi-agent (12)
- Implementation (3): four learn-mode roles with handoffs in every trace (`eval/results/test/agent/traces/*`); the Diagram agent, Examiner and Interviewer reuse the same tools.
- Architecture (3): router + Orchestrator control; shared RunState; MAX_STEPS + revision limit (2); one-agent-fails tests: `critic_llm_fail`, `kb_raise`, `wiki_down`, `bad_footer`, `vision_fail`, `commons_down` all complete (1).
- Evaluation (4): full test set vs single agent with all tools: 25/25 vs 23/25, +8 % [0, 20] inconclusive; cost $0.0071 vs $0.0074; latency mean 9.4 vs 9.6 s, p95 21.1 vs 23.1 s; tokens in 7,427 vs 15,448.
- Analysis (2): `eval/f3_diffs.md` — helped test_024 (no guessing), helped test_022 (planned external source), hurt test_013 (Critic false positive, 7 calls); bonus test_008 Critic fixed a wrong value.

## F7 — Observability (8)
- Implementation (2): every LLM/tool call traced with input, output, latency, tokens (in/out/thinking), retries, wait time, model (incl. which backup answered), temperature (`agent/llm.py`). No secrets in traces.
- Architecture (2): JSONL per run (`traces/`, `eval/results/**/traces/`); searched by `eval/stats.py` / `review.py`.
- Evaluation (2): bottleneck from dev traces = Explainer (88.7 % of LLM time, 98.5 % of cost). Fix: `agent_opt` drops §11 examples → Explainer input 5,901 → 4,434 tokens/call (−25 %) but 23/25 vs 25/25 (inconclusive), more revisions (4 vs 2 cases), latency not improved (median 8.8 vs 6.9 s) → fair negative result; kept the full spec. Traces also revealed the spec-compliance gap that led to strict mode.
- Analysis (2): by step type (test, agent): orchestrator 31.7 % of LLM time / 3.1 % cost; explainer 61.9 % / 92.0 %; critic 6.3 % / 4.9 %; tools kb_search 0.24 s, python_exec 1.12 s, wikipedia 4.95 s.
