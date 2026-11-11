"""Thin wrapper around the google-genai SDK.

Every call is retried on rate-limit / server errors and (optionally) logged
to a trace list so each run leaves an auditable record.
"""
import time

from google import genai
from google.genai import errors, types

from agent import config

_client = None


class LLMError(Exception):
    """Raised when a call still fails after all retries. Callers catch this."""


def client() -> genai.Client:
    global _client
    if _client is None:
        if not config.GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        _client = genai.Client(api_key=config.GEMINI_API_KEY,
                               http_options=types.HttpOptions(timeout=config.REQUEST_TIMEOUT_MS))
    return _client


def _with_retry(fn):
    """Call fn(); on 429, 5xx or a dropped connection wait 2, 4, 8 ... seconds and try again."""
    for attempt in range(config.MAX_RETRIES + 1):
        try:
            return fn()
        except errors.APIError as e:                 # HTTP error returned by the API
            retryable = e.code == 429 or (e.code or 0) >= 500
            reason, msg = str(e.code), f"Gemini API error {e.code}: {e.message}"
            err = e
        except Exception as e:                       # network failure (connection reset, timeout)
            retryable = True
            reason, msg = type(e).__name__, f"Network error talking to Gemini: {e}"
            err = e
        if not retryable or attempt == config.MAX_RETRIES:
            raise LLMError(msg) from err
        wait = config.BACKOFF_BASE_S * 2**attempt
        print(f"  [llm] {reason}, retrying in {wait:.0f}s ...")
        time.sleep(wait)


def generate(prompt: str, system: str = "", agent: str = "", trace: list | None = None,
             temperature: float = 0.3) -> str:
    """Single-turn text generation. Returns the response text."""
    cfg = types.GenerateContentConfig(system_instruction=system or None, temperature=temperature)
    t0 = time.perf_counter()
    resp = _with_retry(lambda: client().models.generate_content(
        model=config.GEN_MODEL, contents=prompt, config=cfg))
    latency = time.perf_counter() - t0
    text = resp.text or ""
    usage = resp.usage_metadata
    if trace is not None:
        trace.append({
            "type": "llm", "agent": agent, "model": config.GEN_MODEL,
            "system": system, "prompt": prompt, "output": text,
            "latency_s": round(latency, 2),
            "tokens_in": getattr(usage, "prompt_token_count", None),
            "tokens_out": getattr(usage, "candidates_token_count", None),
        })
    return text


def embed(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embed a list of texts in batches. task_type: RETRIEVAL_DOCUMENT or RETRIEVAL_QUERY."""
    cfg = types.EmbedContentConfig(task_type=task_type)
    vectors = []
    for i in range(0, len(texts), config.EMBED_BATCH):
        batch = texts[i:i + config.EMBED_BATCH]
        # One Content per text: gemini-embedding-2 merges a bare list[str] into ONE embedding.
        contents = [types.Content(parts=[types.Part(text=t)]) for t in batch]
        resp = _with_retry(lambda: client().models.embed_content(
            model=config.EMBED_MODEL, contents=contents, config=cfg))
        if len(resp.embeddings) != len(batch):
            raise LLMError(f"Asked for {len(batch)} embeddings, got {len(resp.embeddings)}")
        vectors.extend(e.values for e in resp.embeddings)
        if len(texts) > config.EMBED_BATCH:
            print(f"  embedded {len(vectors)}/{len(texts)}")
    return vectors
