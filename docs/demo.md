# Demo guide (Dec 2)

## Live commands

```bash
# 1. one live case from the test set, then open its trace
uv run python demo.py test_004                     # numeric: Critic recomputes the stress in python_exec
uv run python demo.py test_019                     # needs Wikipedia (fatigue) — shows wiki: citations
uv run python demo.py test_023                     # missing input — NEEDS_INFO true, no guess
#   → prints TRACE: traces/<timestamp>_<request>.jsonl  (open it in VS Code; one JSON event per line)

# 2. failure handling live
uv run python run.py "teach me the Charpy impact test" --fault wiki_down
uv run python run.py "A 10 mm pin through an 8 mm plate carries 6 kN. Find the bearing stress." --fault bad_footer

# 3. memory across restarts (F2)
uv run python run.py "My wall is 0.2 m thick, area 3 m^2, k = 0.9 W/(m K)." --session demo
uv run python run.py "Correction: it is 0.25 m thick. The temperature difference is 25 K. What is the heat rate?" --session demo
#   → agent/memory/sessions/demo.json holds turns, summary, facts

# 4. extensions (after the freeze; opt-in)
uv run python run.py --mode practice "average normal stress" --n 3
uv run python run.py --mode interview --company "Boston Dynamics" --n 3
uv run python run.py "teach me the Venturi effect" --diagrams --pdf
uv run python run.py "teach me the Venturi effect" --diagrams --fault commons_down
uv run python run.py "teach me the Rankine cycle" --strict      # spec enforced; compare with the default

# 5. evidence (no model calls)
uv run python eval/stats.py              # eval/report.md
uv run python eval/validate_cases.py
```

Saved per-case evidence: `eval/results/<split>/<system>/primary.jsonl` (one row per case) and
`eval/results/<split>/<system>/traces/<case>_primary.jsonl` (full trace).

## Where each part lives

| Component | File:line | One-line explanation |
|---|---|---|
| Control loop, step limit, revisions | `agent/agents/orchestrator.py:59` (`run`), `:29` (`_step`) | plan → research → (explain → critic) ≤ 3 rounds; raises StopRun at MAX_STEPS |
| Plan (JSON) | `agent/agents/orchestrator.py:37` | flash-lite returns concept, search query, prereqs, needs_external; falls back to a default plan on bad JSON |
| Retrieval + Wikipedia rule | `agent/agents/researcher.py:28` | kb_search always; Wikipedia if top similarity < 0.72 or plan.needs_external |
| Vector / BM25 / hybrid search | `agent/kb.py:85` (`search`), `:54` (`bm25_scores`) | cosine on normalised embeddings; RRF fusion = 1/(60+rank) |
| Wikipedia tool | `agent/tools/wikipedia.py:40` | MediaWiki search → extracts → chunk → embed → top 3; errors returned, never raised |
| Explainer prompt | `agent/agents/explainer.py:48` (`build_prompt`), `:34` (`load_spec`) | request + plan + mastery + excerpts + critic feedback; revision2.md loaded at runtime |
| Footer parsing | `agent/fields.py:26` | last ANSWER/CITATIONS/PREREQ_GAPS/NEEDS_INFO lines; None → format failure |
| Critic | `agent/agents/critic.py:53` (`run`), `:34` (`_recompute`) | citation checks, NEEDS_INFO consistency, LLM writes pint script, Python compares ±2% |
| Sandbox | `agent/tools/python_exec.py:19` (`_check`), `:38` | ast allow-list, `python -I` subprocess, temp dir, 10 s timeout |
| Retries / fallback / logging | `agent/llm.py:47` (`with_retry`), `:71` (`call`) | 2–64 s back-off on 429/5xx/network, per-day 429 fails fast, 503 → fallback model |
| Session memory | `agent/memory/session.py:77` (`context`), `:60` (`compress`) | over 1500 tokens → summarise all but last 2 turns into summary + facts |
| Baseline / single agent | `agent/agents/baseline.py`, `agent/agents/single.py` | one-call RAG; one LLM with all tools via function calling |
| Graders | `eval/graders.py:9,19,33,39` | numeric ±2% (pint), citation source/prefix, needs_info, keywords |
| Examiner (practice) | `agent/agents/examiner.py` (`write_problems`, `practice`) | LLM writes problems + pint code; python_exec gives references; grades; `store.record_result` |
| Mock interview | `agent/agents/interviewer.py` | concept / hand calc / Fermi; one follow-up; score 2/1/0; debrief markdown |
| Diagram agent | `agent/agents/diagram.py` (`search`, `score`, `run`) | Commons search → vision JSON score 0–3 → keep ≥ 2 with attribution |
| PDF export | `agent/export.py` (`to_pdf`) | markdown → HTML (KaTeX) → Playwright + Edge → PDF |
| Stats | `eval/stats.py` (`wilson`, `paired_bootstrap`) | Wilson score interval; 10,000 resamples of whole case pairs |

## Likely questions — short answers

- **Why multi-agent instead of one prompt?** Separate jobs with separate checks: the Critic verifies numbers in code and citations against the index, then sends specific issues back. See the agent vs baseline/single rows in `eval/report.md`.
- **How do you stop it looping?** `MAX_STEPS = 8` in `agent/config.py`; at most 2 Critic revisions; status `max_steps` / `critic_failed` is still delivered.
- **What if a tool fails?** Tools return `{"error": ...}`; the Researcher logs it and continues with the other source; a Critic LLM failure gives status `unverified`. Evidence: fault rows in `eval/report.md`.
- **How do you know the maths is right?** The LLM only writes the calculation; `python_exec` runs it with units and `agent/units.py` compares to ±2% — the model never judges numbers.
- **Is python_exec safe?** Allow-list of imports, banned names, isolated subprocess, timeout. Not a hardened sandbox — stated in the README.
- **Why flash-lite?** `gemini-3.5-flash` free tier is 20 requests/day (DECISIONS.md); flash-lite passed every dev case.
- **Why is the baseline fair?** Same retrieval, model, format spec and footer — it only lacks planning and the Critic (`agent/agents/baseline.py` docstring).
- **How were test cases kept held out?** Frozen at tag `eval-freeze`; answers only in case files and `eval/answer_scripts/`; inspection count in `eval/PROTOCOL.md`.
- **What does the CI mean?** Wilson 95% interval for each pass rate; paired bootstrap for differences — if it includes 0 the comparison is inconclusive.
- **What would you do next?** Examiner agent for mastery updates, diagram generation, hand-labelled retrieval gold, a larger test set.
