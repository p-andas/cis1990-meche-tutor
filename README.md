# MechE Tutor — CIS 1990 final project

A multi-agent tutor for mechanical engineering that
1. **knows what I've learned**: retrieves from my course PDFs and keeps a concept/mastery store,
2. **verifies its own maths in code**: the Critic recomputes numeric answers with `pint` in a sandboxed subprocess, and Python, not the LLM, compares the numbers,
3. **teaches in a fixed revision-guide format** (`prompts/revision2.md`), ending every answer with machine-readable fields so evals can grade it.

```
run.py ─► Orchestrator ── plan (concept, task, search query, prereqs)
             │
             ├─► Researcher ── kb_search ─► course excerpts with chunk_ids
             │
             ├─► Explainer ── revision2.md spec + excerpts + mastery ─► draft + footer
             │        ▲                                                     │
             │        └──── issues (≤ 2 revisions) ◄── Critic ◄─────────────┘
             │                                     ├ citations exist & were supplied
             │                                     ├ NEEDS_INFO / ANSWER consistent
             │                                     └ python_exec(pint) recompute, ±2 %
             └─► memory/concepts.json (mark concept seen) · traces/<run>.jsonl
```

Every answer ends with:
```
ANSWER: 63.7 MPa            (or NONE)
CITATIONS: [chunk_id, ...]
PREREQ_GAPS: [concept, ...]
NEEDS_INFO: true|false
```

## Setup

```bash
uv sync                       # or: python -m venv .venv && pip install -r requirements.txt
cp .env.example .env          # then put your Gemini API key in .env (never in .env.example)
```

Models are set in `agent/config.py` and can be overridden in `.env`:

| Role | Default | Why |
|---|---|---|
| Explainer | `gemini-3.5-flash` | writing quality |
| Orchestrator, Critic, 503 fallback | `gemini-3.5-flash-lite` | short structured tasks, ~1 s |
| Embeddings | `gemini-embedding-2` | 3072-dim |

## Use

```bash
# 1. index PDFs (chunks never span pages, so chunk_ids give exact page cites)
uv run python ingest.py "data/meam2020_*.pdf" --course "MEAM 2020"
uv run python ingest.py data/meam2100_slides_2026-11-03.pdf --course "MEAM 2100"
uv run python ingest.py data/*.pdf --dry-run          # chunk only, no API calls

# 2. ask
uv run python run.py "teach me the method of joints for trusses"
uv run python run.py "A 50 mm punch ... 10 mm plate ... 100 kN. Find the average shear stress."
uv run python run.py "teach me Bernoulli's equation" --style revision   # original format spec

# 3. evaluate
uv run python eval/run_eval.py            # all dev cases → eval/results/<timestamp>.jsonl
uv run python eval/run_eval.py --only dev_001
```

## Layout

| Path | Role |
|---|---|
| `agent/config.py` | every tunable: models, MAX_STEPS, retries, chunk size, tolerance |
| `agent/state.py` | `RunState` passed between agents; its `trace` becomes the JSONL file |
| `agent/llm.py` | Gemini wrapper: per-agent model, retry with backoff on 429/5xx/network, 503 → fallback model, logs prompt/output/tokens/latency |
| `agent/kb.py` | numpy + json vector index (cosine search) |
| `agent/fields.py` | footer parser; missing footer → format failure, never a crash |
| `agent/units.py` | pint parsing and ±tol comparison (shared by Critic and graders) |
| `agent/tools/` | `kb_search` (Researcher only), `python_exec` (Critic only), `web_search` (stub) |
| `agent/agents/` | `orchestrator`, `researcher`, `explainer`, `critic`; `examiner` and `diagram` are stubs |
| `agent/memory/` | `concepts.json` mastery store + read/write functions |
| `eval/` | `cases/dev/*.json`, `graders.py` (numeric_tolerance, citation_present, needs_info), `run_eval.py` |
| `traces/samples/` | example run traces (other traces are gitignored) |

## Stop conditions and errors
- `MAX_STEPS` (default 8 = plan + research + 3 × explain/critic) ends a run with status `max_steps`.
- The Critic can send a draft back at most `MAX_REVISIONS = 2` times; a draft still failing is delivered with status `critic_failed`.
- Tool errors are returned as `{"error": ...}`, logged, and the run continues. API errors end the run with a one-line message; full tracebacks go to the trace, not the screen.

## python_exec safety
An `ast` allow-list (only `math`, `numpy`, `pint` imports; no `open`/`exec`/`eval`/dunders), an isolated subprocess (`python -I`) in an empty temp dir, and a 10 s timeout. That's enough for a course demo, but it is **not** a hardened sandbox.
