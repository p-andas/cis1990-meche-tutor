# Status — 2026-12-01 (12:30 ET)

## Done
- Agent: Orchestrator → Researcher (course index + Wikipedia) → Explainer ⇄ Critic (pint recompute in python_exec), MAX_STEPS 8, ≤ 2 revisions, retries/fallback, traces.
- Features built and evaluated: F1 retrieval (embed / BM25 / hybrid, filters), F2 session memory, F3 multi-agent vs single agent, F7 observability + bottleneck experiment.
- Cases: 4 dev, 25 test, 20 retrieval, 15 memory — all validated (`eval/validate_cases.py`); numeric answers in `eval/answer_scripts/make_cases.py`.
- Freeze: tag `eval-freeze` (`ca14c71`); evaluated code identical to the freeze.
- All runs complete (234 rows): primary agent / baseline / single / agent_opt; repeats agent / baseline / single; F1 with/without retrieval; F2 three configs; injected faults on dev + test.
- Analysis: `eval/report.md`, `eval/retrieval_report.md`, `eval/failures.md` (8 categories), `eval/f3_diffs.md`, `docs/diagram.png`, `docs/writeup_outline.md`, `docs/demo.md`, `eval/PROTOCOL.md`, `DECISIONS.md`.
- Credential scan of the full git history: clean (only the `.env.example` placeholder matches).

## Headline numbers (test split, 25 held-out cases)
| | Pass | 95% Wilson CI | Mean / p95 latency | Cost per task |
|---|---|---|---|---|
| agent | 25/25 | 86.7–100% | 9.4 / 21.1 s | $0.0071 |
| baseline | 20/25 | 60.9–91.1% | 4.2 / 7.4 s | $0.0050 |
| single (F3) | 23/25 | 75.0–97.8% | 9.6 / 23.1 s | $0.0074 |
| agent_opt (F7) | 23/25 | 75.0–97.8% | 12.6 s mean excl. 1 hung run | $0.0075 |

- agent vs baseline: +20%, paired bootstrap 95% CI [4.0, 36.0] → **agent better**. vs single, vs agent_opt: inconclusive.
- F1: hit@5 TF-IDF 20/20, BM25 20/20, embed 19/20, hybrid 20/20; with vs without retrieval 18/20 vs 20/20 (inconclusive).
- F2: memory none 0/15, full 14/15, summary 13/15 (summary uses ~303 vs 1,928 context tokens).
- Injected faults: 8/8 runs complete without crashing.

## Cut and why
- `gemini-3.5-flash` — free tier 20 requests/day; everything runs on `gemini-3.5-flash-lite`.
- No fixes after the freeze for the bugs the evaluation found (summariser network error, Wikipedia total deadline, constants rule) — documented as failures instead of changing frozen code.

## Extensions (built after the freeze — on branch `extensions`, NOT yet on master)
Practice mode (Examiner), mock interview, Diagram agent and PDF export are built, opt-in, documented (README
"Extensions after the evaluation freeze") and pushed on `extensions`. Dev checks (`eval/results/dev/extensions/checks.jsonl`):

| Check | Result |
|---|---|
| practice correct / wrong | PASS — mastery 2 → 5 / 3 → 0; numbers graded in code, concepts by rubric |
| interview (no company) | PASS — concept, hand calc, Fermi all 2/2; debrief written |
| interview (Boston Dynamics, wrong answers) | BLOCKED — needs Wikipedia ranking embeddings (quota); an earlier run fetched 3 excerpts and asked every follow-up |
| diagrams truss / Venturi | PASS — best score 3/3 ("Truss … Method of Joints") / 2/3 |
| PDF ×2 | PASS — ~190 KB PDFs with rendered equations and tables |
| faults commons_down / vision_fail / pdf_missing | PASS — complete with a clear message |

**Why not merged:** the free-tier **embedding** quota (1,000 requests/day) ran out at ~12:14 ET. Your merge rule needs
protection check 2 (agent on the 4 dev cases = 4/4), which needs embeddings. Check 1 (diff vs `eval-freeze`) PASSES —
see `eval/PROTOCOL.md` "Post-freeze extensions". Master is unchanged and is what you submit today.

**To merge after the quota resets (~03:00 ET Dec 2, before the demo):**
```bash
git checkout extensions
uv run python eval/ext_checks.py --regression                  # must print "agent on dev: 4/4"
uv run python eval/ext_checks.py --only ext_interview_2         # the blocked check
git add eval/results/dev/extensions && git commit -m "Extensions: regression 4/4" && git push
git checkout master && git merge --no-ff extensions && git push
```
(Then add the regression result and commit hash to PROTOCOL "Post-freeze extensions".)

## Your checklist
1. **Verify the cases**: skim `eval/cases/test/*.json`, `retrieval/`, `memory/` and the answers in `eval/answer_scripts/make_cases.py`.
2. **Write the case-authorship lines** in `eval/PROTOCOL.md` (4 × "TODO (Andreas)"; say they were drafted with Claude Code and checked by you, if that is what happened). Commit + push.
3. **Check features vs your approved proposal** (outline assumes F1, F2, F3, F7).
4. **Write the write-up in your own words** from `docs/writeup_outline.md` (§1–5 ≤ 6 pages + one page per feature; diagram `docs/diagram.png`). Export PDF.
5. **Regenerate the archive after your last commit**:
   ```bash
   mkdir -p dist
   git archive --format=zip -o dist/cis1990-meche-tutor-$(git rev-parse --short HEAD).zip HEAD
   git log --stat > dist/gitlog.txt
   ```
6. **Gradescope (by Dec 1)**: submit **master** — repo URL https://github.com/p-andas/cis1990-meche-tutor + exact master commit hash, write-up PDF, `dist/*.zip`, `dist/gitlog.txt`. Make sure staff can access the repo (private) or rely on the archive.
7. **Demo Dec 2**: rehearse `docs/demo.md`.
