# MechE Tutor — CIS 1990 final project

A multi-agent tutor for mechanical engineering that
1. **knows what I've learned**: retrieves from my course PDFs (and Wikipedia when they don't cover a topic) and keeps a concept/mastery store,
2. **verifies its own maths in code**: the Critic recomputes numeric answers with `pint` in a sandboxed subprocess, and Python, not the LLM, compares the numbers,
3. **teaches in a fixed revision-guide format** (`prompts/revision2.md`), ending every answer with machine-readable fields so evals can grade it.

![Data and tool flow](docs/architecture.png)

Every answer ends with:
```
ANSWER: 63.7 MPa            (or NONE)
CITATIONS: [chunk_id or wiki:<Title>#n, ...]
PREREQ_GAPS: [concept, ...]
NEEDS_INFO: true|false
```

## Setup

```bash
uv sync                       # or: python -m venv .venv && pip install -r requirements.txt  (pinned)
cp .env.example .env          # put your Gemini API key in .env — never in .env.example, never committed
```
Course PDFs are not in the repo (course material). Put them in `data/` and build the index:
```bash
uv run python ingest.py "data/meam2020_*.pdf" --course "MEAM 2020"
uv run python ingest.py data/meam2100_slides_2026-11-03.pdf --course "MEAM 2100"
```

## Run the agent (one command)

```bash
uv run python run.py "teach me the method of joints for trusses"
uv run python run.py "teach me hoop stress in thin-walled pressure vessels"      # uses Wikipedia
uv run python run.py "<question>" --fault wiki_down                              # injected failure
uv run python demo.py dev_001                       # run one eval case, print grade + trace path
```

## Run the evaluation (one command per system)

```bash
uv run python eval/run_eval.py --split test --system agent       # → eval/results/test/agent/primary.jsonl
uv run python eval/run_eval.py --split test --system baseline
uv run python eval/run_eval.py --split test --system single
uv run python eval/run_eval.py --split test --system agent --repeat 3 --cases <5 ids>   # → repeats.jsonl
uv run python eval/run_eval.py --split dev --system agent --fault wiki_down --cases dev_004
```
Interrupted runs resume where they stopped. Protocol, freeze commit and settings: [eval/PROTOCOL.md](eval/PROTOCOL.md).

All post-freeze jobs in priority order (stops cleanly, without saving a row, if the daily quota runs out):
```bash
uv run python eval/run_all.py
uv run python eval/validate_cases.py                   # check every case file without running the agent
uv run python eval/answer_scripts/make_cases.py        # how the test/retrieval/memory cases and answers were made
```

## Extensions after the evaluation freeze (opt-in; not part of the reported results)

```bash
uv run python run.py --mode practice "bending stress" --n 3        # Examiner: graded Core/Applied/Stretch problems
uv run python run.py --mode interview --topic "heat transfer"       # mock interview (concept, hand calc, Fermi) + debrief
uv run python run.py --mode interview --company "Boston Dynamics"   # questions tailored via Wikipedia (cited)
uv run python run.py "teach me the Venturi effect" --diagrams       # Wikimedia Commons diagrams, vision-checked (score ≥ 2/3)
uv run python run.py "teach me torsion" --pdf                       # also save output/learn/<Topic>/<Topic> (date).pdf
uv run python eval/ext_checks.py                                     # scripted dev checks → eval/results/dev/extensions/
```
- **Practice / interview grading**: numeric references come from pint code run in `python_exec` (never the LLM's
  number); hand calcs ±2 % + units, Fermi estimates within ×10, concept answers by LLM with a rubric (labelled).
  Interview: one follow-up probe after a weak answer; score 2 / 1 / 0; debrief in `output/interviews/<Company or topic>/`.
- **Mastery**: `store.record_result` — correct +1, wrong −1, clamped 0–5; the score sets the mastery level the
  Explainer already reads, so weak concepts reappear in PREREQ_GAPS. Misconceptions (latest 5) are stored.
- **Diagrams**: 3 Commons query variants → ≤ 6 candidates → Gemini vision JSON (shows concept / labels readable /
  notation consistent; score = number of yes). Cached in `output/cache/diagrams/` (gitignored). If nothing qualifies and
  the concept is a numeric relation, a matplotlib plot is drawn (numbers computed in python_exec). Failures never stop the run.
- **PDF**: markdown → HTML (KaTeX for equations) → PDF with Playwright using the Edge browser already on Windows
  (`playwright`, `markdown` pinned). If rendering fails the HTML is kept. `output/` is gitignored.
- Faults for these: `--fault commons_down | vision_fail | pdf_missing`.

### Strict teaching mode (`--strict`)
```bash
uv run python run.py "teach me the Rankine cycle" --strict          # enforce the revision-guide checklist
```
A must-have checklist is added at the end of the Explainer prompt, and `agent/teach_check.py` checks 10 spec rules
in code (bold lead, artefact, pinned annotations, symbol table, 🎯 Use when, ⚠️ Pitfall, 💡 design-rationale Tip,
tagged worked example, graded practice, Answers). Every miss goes back to the Explainer as a revision instruction
through the Critic. Dev comparison (`eval/teach_compare.py`, 6 non-test topics): spec score 82% → 100%, design
rationale 0/6 → 6/6, same number of drafts (1.7 vs 1.8), similar time.

## Session mode (F2 memory)

```bash
uv run python run.py "My wall is 0.2 m thick, area 3 m^2, k = 0.9 W/(m K)." --session wall
uv run python run.py "Correction: 0.25 m thick. ΔT is 25 K. What is the heat rate?" --session wall
uv run python run.py "<question>" --session wall --memory full     # or none
```
- **What is saved** (`agent/memory/sessions/<id>.json`): recent turns verbatim, a running summary of older turns,
  and a facts table of values the student stated (each with the time it was recorded). Concept mastery is saved
  separately in `agent/memory/concepts.json` (shared across sessions).
- **When**: after every turn. When the history exceeds `CONTEXT_BUDGET_TOKENS` (1500, estimated as characters/4),
  all but the last 2 turns are summarised by one LLM call into the summary + facts.
- **Retrieved**: on the next turn, summary + facts + last 2 turns are put before the question (`--memory summary`, default).
- **Conflicting facts**: the newer value wins — the summariser keeps only corrected values, a later summary overwrites
  a fact with the same name, and recent turns (sent verbatim) are labelled as overriding the facts table.

## Reproduce the statistics (no model calls)

```bash
uv run python eval/stats.py --split test      # → eval/report.md   (pass rates, Wilson CIs, paired bootstrap, latency, cost)
uv run python eval/review.py --split test     # → eval/failures_auto.md, eval/f3_diffs_auto.md (raw lists; categorised: eval/failures.md, eval/f3_diffs.md)
uv run python eval/retrieval_compare.py       # → eval/retrieval_report.md  (TF-IDF vs BM25 vs embeddings vs hybrid)
```

## Models

| Role | Default | Why |
|---|---|---|
| All generation (Orchestrator, Explainer, Critic, baseline, single) | `gemini-3.5-flash-lite` | `gemini-3.5-flash` writes slightly better but its free tier is only 20 requests/day |
| Backups | `gemini-3.1-flash-lite` → `gemini-3.8-flash` → `gemini-3.5-flash` | used automatically when a model is overloaded (503), out of daily quota (429) or missing (404); logged per call. If the embedding quota runs out, course search switches to BM25. |
| Embeddings | `gemini-embedding-2` | 3072-dim |

All set in `agent/config.py`, overridable in `.env`.

## Layout

| Path | Role |
|---|---|
| `agent/config.py` | every tunable: models, MAX_STEPS, retries, chunk size, Wikipedia threshold, tolerance |
| `agent/state.py` | `RunState` passed between agents; its `trace` becomes the JSONL file |
| `agent/llm.py` | Gemini wrapper: per-agent model, retry with backoff on 429/5xx/network, 503 → fallback, logs every call |
| `agent/kb.py` | numpy + json index; embedding, BM25 and hybrid (reciprocal-rank-fusion) search; course/source filters |
| `agent/tools/` | `kb_search`, `wikipedia` (Researcher), `python_exec` (Critic) |
| `agent/agents/` | `orchestrator`, `researcher`, `explainer`, `critic`; comparison systems `baseline`, `single`; `examiner`, `diagram` stubs |
| `agent/faults.py` | injected failures for robustness tests |
| `agent/memory/` | `concepts.json` mastery store (evals start each case from `eval/memory_snapshot.json`) |
| `eval/` | cases (dev / test / retrieval), graders, runner, stats, results, reports |
| `docs/` | architecture diagram (`architecture.mmd` → `architecture.png`) |

## Stop conditions and errors
- `MAX_STEPS` (8 = plan + research + 3 × explain/critic) ends a run with status `max_steps`.
- The Critic sends a draft back at most twice; a draft still failing is delivered with status `critic_failed`.
- Tool errors return `{"error": ...}`, are logged, and the run continues (e.g. Wikipedia down → course notes only).
  A failed Critic LLM call marks the answer `unverified` instead of ending the run. Tracebacks go to the trace, not the screen.

## python_exec safety
An `ast` allow-list (only `math`, `numpy`, `pint` imports; no `open`/`exec`/`eval`/dunders), an isolated subprocess
(`python -I`) in an empty temp dir, and a 10 s timeout. Enough for a course project; **not** a hardened sandbox.
