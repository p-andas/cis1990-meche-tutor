# Status — 2026-12-01 (12:40 ET)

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

## Extensions (built after the freeze — merged to master, opt-in)
Practice mode (Examiner), mock interview, Diagram agent (+ matplotlib plot fallback) and PDF export. Usage: README
"Extensions after the evaluation freeze". Not part of the reported test results.

| Check | Result |
|---|---|
| practice correct / wrong | PASS — mastery 2 → 5 / 3 → 0 |
| interview (no company) | PASS — concept, hand calc, Fermi all 2/2; debrief written |
| interview (Boston Dynamics) | BLOCKED — embedding quota + Wikimedia 429 |
| diagrams truss / Venturi | PASS — best 3/3 / 2/3 |
| plot fallback drag-vs-speed / procedure | PASS — plot drawn / correctly not plotted |
| PDF ×2 | PASS — ~190 KB with rendered equations and tables |
| faults commons_down / vision_fail / pdf_missing | PASS |
| strict teaching (`--strict`) vs default, 6 dev topics | spec score 82% → 100%; design rationale 0/6 → 6/6 |

Also added after live testing (all on master):
- **Automatic backups**: model chain (3.5-flash-lite → 3.1-flash-lite → 3.8-flash → 3.5-flash) on daily quota / 404 / 503;
  BM25 course search when the embedding quota is gone. 0 of 254 evaluated rows hit these paths.
- **Interview fixes**: follow-ups graded on their own rubric, feedback shown, engineering shorthand accepted.
- **Diagram explanations**: diagram type, key for every label, how to read it (same vision call).
- **PDF fixes**: images embedded (no broken links), clickable `file:///` links.
- **Output layout**: `output/<learn|practice|interviews>/<Topic>/<Label> (date).pdf`.

Protection: diff vs `eval-freeze` additive-only (PASS); agent dev regression 3/4 — dev_004 failed on the Gemini
embedding quota 429 only. **Merged with a logged waiver** (your choice). After the quota resets (~03:00 ET):
`uv run python eval/ext_checks.py --regression` → expect 4/4; if not, `git revert -m 1 93f68d3` (the merge commit).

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
