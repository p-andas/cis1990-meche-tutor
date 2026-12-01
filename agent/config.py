"""All tunable settings in one place. Values can be overridden from .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# --- LLM -------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEN_MODEL = os.getenv("GEN_MODEL", "gemini-3.5-flash-lite")       # was 3.5-flash: free tier only 20 requests/day
FAST_MODEL = os.getenv("FAST_MODEL", "gemini-3.5-flash-lite")      # short structured tasks, ~1 s
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "gemini-3.1-flash-lite")  # first backup (503 / daily quota / 404)
# Backup chain, tried in order when the main model is overloaded, out of daily quota or missing.
# Each model has its own free-tier quota. Override with FALLBACK_MODELS=a,b,c in .env.
FALLBACK_MODELS = [m.strip() for m in os.getenv(
    "FALLBACK_MODELS", f"{FALLBACK_MODEL},gemini-3.8-flash,gemini-3.5-flash").split(",") if m.strip()]
AGENT_MODEL = {"orchestrator": FAST_MODEL, "explainer": GEN_MODEL, "critic": FAST_MODEL,
               "single": GEN_MODEL}                                # single-agent comparison system (F3)
THINKING_LEVEL = os.getenv("THINKING_LEVEL", "low")                # default thinking burned ~1000 tokens on trivial calls
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-2")
EMBED_BATCH = 50          # texts per embed request (API max is 100)
MAX_RETRIES = 6           # retries on 429 / 5xx / network errors
BACKOFF_BASE_S = 2.0      # wait 2, 4, 8, 16, 32, 64 s (free-tier limits are per minute)
REQUEST_TIMEOUT_MS = 60_000  # give up on a single hung request after 60 s

# --- Retrieval -------------------------------------------------------------
CHUNK_CHARS = 1200        # target chunk size in characters
CHUNK_OVERLAP = 200       # characters shared between neighbouring chunks
TOP_K = 5
RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "embed")   # embed | bm25 | hybrid (see agent/kb.py)
RETRIEVAL_ENABLED = True  # False only for the F1 "without retrieval" comparison (system agent_norag)

# --- Wikipedia (second data source) ----------------------------------------
WIKI_THRESHOLD = 0.72     # call Wikipedia if the best course-notes similarity is below this
                          # (measured: covered topics 0.727-0.775, uncovered 0.680-0.689)
WIKI_PAGES = 2            # articles fetched per query
WIKI_CHUNKS_PER_PAGE = 12 # only the first ~12 chunks (intro + early sections) of each article
WIKI_TOP_K = 3            # excerpts passed on to the Explainer
WIKI_TIMEOUT_S = 10
WIKI_RETRIES = 2          # waits 1 s, 2 s

# --- Orchestration ---------------------------------------------------------
MAX_STEPS = int(os.getenv("MAX_STEPS", "8"))
MAX_REVISIONS = 2         # Critic can send the draft back at most twice
COMPACT_SPEC = False      # F7 optimisation (system agent_opt): drop §11 worked examples from the format spec
STRICT_TEACHING = False   # post-freeze, opt-in (--strict): checklist in prompt + format checks in the Critic
PYEXEC_TIMEOUT_S = 10     # python_exec kills a calculation after this long
NUMERIC_TOL = 0.02        # ±2 % — Critic recompute check and eval numeric grader

# --- Session memory (F2) ---------------------------------------------------
CONTEXT_BUDGET_TOKENS = 1500  # conversation history allowed per request; above this, older turns are summarised
KEEP_TURNS = 2                # most recent turns always sent verbatim
CHARS_PER_TOKEN = 4           # rough token estimate (Gemini English text ≈ 4 chars/token)

# --- Paths -----------------------------------------------------------------
INDEX_DIR = ROOT / "index"
PROMPTS_DIR = ROOT / "prompts"
TRACES_DIR = ROOT / "traces"
CONCEPTS_PATH = ROOT / "agent" / "memory" / "concepts.json"
SESSIONS_DIR = ROOT / "agent" / "memory" / "sessions"
