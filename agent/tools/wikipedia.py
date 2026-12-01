"""Tool: Wikipedia search + page text (MediaWiki API, no key). Used only by the Researcher.

1. list=search finds the best matching article titles
2. prop=extracts fetches each article's plain text
3. the text is chunked like the course PDFs and the chunks most similar to the query are returned
Citation ids look like  wiki:Pressure_vessel#3  (article title, chunk number).
"""
import datetime
import time

import requests

from agent import config, faults, kb, llm

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "cis1990-meche-tutor/0.1 (student course project; python-requests)"}


def _get(params: dict) -> dict:
    """GET the API with a timeout; retry on network errors, 429 and 5xx (waits 1, 2 s)."""
    for attempt in range(config.WIKI_RETRIES + 1):
        try:
            r = requests.get(API, params={**params, "format": "json", "formatversion": 2},
                             headers=HEADERS, timeout=config.WIKI_TIMEOUT_S)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            if attempt == config.WIKI_RETRIES:
                raise
            llm.record_wait(2**attempt)
            time.sleep(2**attempt)


def cite_id(title: str, i: int) -> str:
    return f"wiki:{title.replace(' ', '_').replace(',', '')}#{i}"      # no spaces/commas: footer lists split on commas


def wikipedia(query: str, k: int = config.WIKI_TOP_K) -> dict:
    """Returns {"results": [...], "accessed": date} or {"error": "..."} — never raises."""
    if "wiki_down" in faults.ACTIVE:
        return {"error": "injected fault: Wikipedia unavailable"}
    try:
        hits = _get({"action": "query", "list": "search", "srsearch": query,
                     "srlimit": config.WIKI_PAGES})["query"]["search"]
        if not hits:
            return {"error": f"no Wikipedia results for {query!r}"}
        chunks = []
        for hit in hits:
            page = _get({"action": "query", "prop": "extracts", "explaintext": 1,
                         "titles": hit["title"]})["query"]["pages"][0]
            title = page["title"]
            for i, text in enumerate(kb.chunk_text(page.get("extract", ""))[:config.WIKI_CHUNKS_PER_PAGE]):
                chunks.append({"chunk_id": cite_id(title, i), "source": f"wikipedia:{title}", "page": None,
                               "course": "wikipedia", "text": text,
                               "url": "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")})
        if not chunks:
            return {"error": f"Wikipedia pages for {query!r} had no text"}
        try:
            qvec = llm.embed([query], task_type="RETRIEVAL_QUERY")[0]
            ranked = kb.cosine_rank(qvec, llm.embed([c["text"] for c in chunks]), k)
        except llm.LLMError as e:                      # embedding quota used up → rank by BM25 word match
            if "per day" not in str(e).lower():
                raise
            scores = kb.bm25_scores(query, [c["text"] for c in chunks])
            ranked = [(int(i), float(scores[i])) for i in scores.argsort()[::-1][:k]]
        return {"results": [{**chunks[i], "score": round(s, 3), "similarity": round(s, 3)} for i, s in ranked],
                "accessed": datetime.date.today().isoformat()}
    except Exception as e:
        return {"error": f"wikipedia failed: {type(e).__name__}: {e}"}
