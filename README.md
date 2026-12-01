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

## Reproduce the statistics (no model calls)

```bash
uv run python eval/stats.py --split test      # → eval/report.md   (pass rates, Wilson CIs, paired bootstrap, latency, cost)
uv run python eval/review.py --split test     # → eval/failures.md, eval/f3_diffs.md
uv run python eval/retrieval_compare.py       # → eval/retrieval_report.md  (TF-IDF vs BM25 vs embeddings vs hybrid)
```

## Models

| Role | Default | Why |
|---|---|---|
| All generation (Orchestrator, Explainer, Critic, baseline, single) | `gemini-3.5-flash-lite` | `gemini-3.5-flash` writes slightly better but its free tier is only 20 requests/day |
| 503 fallback | `gemini-3.1-flash-lite` | used only when the main model is overloaded (logged per call) |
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
