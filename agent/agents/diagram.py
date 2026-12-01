"""Diagram agent (learn mode, opt-in):  python run.py "<question>" --diagrams

1. Search Wikimedia Commons (free API, no key) with 3 query variants → up to MAX_CANDIDATES images.
2. Download each thumbnail into output/cache/diagrams/ (gitignored, reused next time).
3. Vision check per candidate (Gemini, JSON): shows the concept? labels readable? consistent with the
   explanation's notation? Score = number of "yes" answers (0-3).
4. Keep the best candidates with score ≥ MIN_SCORE (up to 2) and embed them with source URL + author + licence.
Failures (Commons down, download or vision error) are logged and skipped — the explanation is still returned.
"""
import hashlib
import json
import re
import time

import requests
from google.genai import types

from agent import config, faults, llm
from agent.tools.wikipedia import HEADERS

COMMONS = "https://commons.wikimedia.org/w/api.php"
CACHE = config.ROOT / "output" / "cache" / "diagrams"
MAX_CANDIDATES = 6
MIN_SCORE = 2
VISION = """You check whether an image is a good teaching diagram. Return JSON only:
{"shows_concept": true|false, "labels_readable": true|false, "notation_consistent": true|false, "reason": "<one sentence>"}
shows_concept: the image clearly illustrates CONCEPT (not just a photo of something related).
labels_readable: any text/labels in the image are legible at this size (true if it needs none).
notation_consistent: symbols/terms do not contradict the EXPLANATION excerpt (true if no symbols)."""


def _plain(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html or "").strip()


def search(concept: str, trace: list) -> list[dict]:
    """Commons file search with three query variants; returns de-duplicated candidates."""
    if "commons_down" in faults.ACTIVE:
        raise requests.ConnectionError("injected fault: Wikimedia Commons unavailable")
    found = {}
    for query in (concept, f"{concept} diagram", f"{concept} schematic"):
        t0 = time.perf_counter()
        r = requests.get(COMMONS, headers=HEADERS, timeout=config.WIKI_TIMEOUT_S, params={
            "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap|drawing",
            "gsrnamespace": 6, "gsrlimit": 3, "prop": "imageinfo", "iiprop": "url|extmetadata|mime",
            "iiurlwidth": 800, "format": "json", "formatversion": 2})
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", [])
        trace.append({"type": "tool", "agent": "diagram", "tool": "commons_search", "query": query, "ok": True,
                      "n": len(pages), "latency_s": round(time.perf_counter() - t0, 2)})
        for p in pages:
            info = (p.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata", {})
            if p["title"] not in found and info.get("thumburl"):
                found[p["title"]] = {"title": p["title"], "page_url": info.get("descriptionurl"),
                                     "image_url": info["thumburl"],
                                     "author": _plain(meta.get("Artist", {}).get("value")) or "unknown",
                                     "license": _plain(meta.get("LicenseShortName", {}).get("value")) or "see source"}
    return list(found.values())[:MAX_CANDIDATES]


def download(c: dict) -> tuple[bytes, str]:
    """Image bytes + MIME type, cached on disk by URL hash."""
    ext = c["image_url"].rsplit(".", 1)[-1].lower()
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}.get(ext, "image/png")
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{hashlib.sha1(c['image_url'].encode()).hexdigest()[:16]}.{ext}"
    if not path.exists():
        r = requests.get(c["image_url"], headers=HEADERS, timeout=config.WIKI_TIMEOUT_S)
        r.raise_for_status()
        path.write_bytes(r.content)
    c["local_path"] = str(path)
    return path.read_bytes(), mime


def score(c: dict, concept: str, explanation: str, trace: list) -> dict:
    if "vision_fail" in faults.ACTIVE:
        raise llm.LLMError("injected fault: vision call failed")
    data, mime = download(c)
    prompt = f"CONCEPT: {concept}\n\nEXPLANATION (excerpt):\n{explanation[:1500]}"
    cfg = llm.config_for(system=VISION, temperature=0.0, json_mode=True)
    resp = llm.call([types.Part.from_bytes(data=data, mime_type=mime), prompt], cfg, "diagram", trace,
                    log_input=f"[image {c['title']}] {prompt[:200]}")
    d = json.loads(resp.text or "{}")
    return {**d, "score": sum(bool(d.get(k)) for k in ("shows_concept", "labels_readable", "notation_consistent"))}


def run(concept: str, explanation: str, trace: list) -> dict:
    """Returns {"selected": [...], "candidates": [...], "markdown": str, "errors": [...]} — never raises."""
    errors = []
    try:
        candidates = search(concept, trace)
    except (requests.RequestException, ValueError) as e:
        trace.append({"type": "tool", "agent": "diagram", "tool": "commons_search", "ok": False, "error": str(e)})
        return {"selected": [], "candidates": [], "errors": [f"Commons search failed: {e}"],
                "markdown": "## Diagrams\n\n_No diagram: Wikimedia Commons could not be searched._"}
    for c in candidates:
        try:
            c.update(score(c, concept, explanation, trace))
        except (llm.LLMError, requests.RequestException, json.JSONDecodeError, OSError) as e:
            c["score"], c["reason"] = -1, f"not checked: {e}"
            errors.append(f"{c['title']}: {e}")
    selected = sorted([c for c in candidates if c["score"] >= MIN_SCORE], key=lambda c: -c["score"])[:2]
    if selected:
        md = ["## Diagrams", ""]
        for c in selected:
            md += [f"![{c['title']}]({c['local_path']})", "",
                   f"*{c['title'].removeprefix('File:')}* — vision score {c['score']}/3 ({c.get('reason', '')}). "
                   f"Source: {c['page_url']} · Author: {c['author']} · Licence: {c['license']}", ""]
    else:
        why = "no candidates found" if not candidates else f"none of {len(candidates)} candidates scored ≥ {MIN_SCORE}/3"
        md = ["## Diagrams", "", f"_No suitable diagram ({why})._"]
    return {"selected": selected, "candidates": candidates, "errors": errors, "markdown": "\n".join(md)}
