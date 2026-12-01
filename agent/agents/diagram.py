"""Diagram agent (learn mode, opt-in):  python run.py "<question>" --diagrams

1. Search Wikimedia Commons (free API, no key) with 3 query variants → up to MAX_CANDIDATES images.
2. Download each thumbnail into output/cache/diagrams/ (gitignored, reused next time).
3. Vision check per candidate (Gemini, JSON): shows the concept? labels readable? consistent with the
   explanation's notation? Score = number of "yes" answers (0-3).
4. Keep the best candidates with score ≥ MIN_SCORE (up to 2) and embed them with source URL + author + licence.
5. If none qualify and the concept is a plottable relation, draw a matplotlib plot (numbers from python_exec).
Failures (Commons down, download or vision error) are logged and skipped — the explanation is still returned.
"""
import ast
import hashlib
import json
import re
import time
from urllib.parse import urlparse

import requests
from google.genai import types

from agent import config, faults, llm
from agent.tools.python_exec import python_exec
from agent.tools.wikipedia import HEADERS

COMMONS = "https://commons.wikimedia.org/w/api.php"
CACHE = config.ROOT / "output" / "cache" / "diagrams"
MAX_CANDIDATES = 6
MIN_SCORE = 2
VISION = """You check whether an image is a good teaching diagram, and explain how to read it. Return JSON only:
{"shows_concept": true|false, "labels_readable": true|false, "notation_consistent": true|false, "reason": "<one sentence>",
 "diagram_type": "<what kind of diagram, e.g. 'process schematic using standard component symbols', 'T-s diagram', 'free-body diagram'>",
 "key": [{"label": "<symbol or text exactly as it appears>", "meaning": "<component or quantity, in plain English>"}],
 "how_to_read": "<1-2 sentences: where to start, which way to follow it, how it links to the EXPLANATION (e.g. state numbers)>"}
shows_concept: the image clearly illustrates CONCEPT (not just a photo of something related).
labels_readable: any text/labels in the image are legible at this size (true if it needs none).
notation_consistent: symbols/terms do not contradict the EXPLANATION excerpt (true if no symbols).
key: one entry for EVERY letter, number or symbol label visible in the image (translate non-English labels,
explain dots over symbols and arrows) — do not skip any.
If you cannot tell what a label means, give "unclear" rather than guessing."""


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
    ext = urlparse(c["image_url"]).path.rsplit(".", 1)[-1].lower()     # ignore ?utm_... query strings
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


PLOTTER = """Decide whether CONCEPT is a quantitative relation worth plotting as y against x (e.g. drag force vs speed,
hydrostatic pressure vs depth). Return JSON only:
{"plottable": true|false, "title": "...", "x_label": "name (unit)", "y_label": "name (unit)",
 "code": "numpy/math only: build xs and ys (<= 200 points) from typical values, then
          print('XS:', [float(v) for v in xs]) and print('YS:', [float(v) for v in ys])"}
If it is not a numeric relation (e.g. a procedure or a definition), return {"plottable": false}."""


def plot_fallback(concept: str, explanation: str, trace: list) -> dict | None:
    """No usable image → if the concept is a plottable relation, plot it. Model code only computes numbers
    (in python_exec); the drawing is done here with matplotlib. Returns {"path", "title"} or None."""
    try:
        spec = json.loads(llm.generate(f"CONCEPT: {concept}\n\nEXPLANATION (excerpt):\n{explanation[:1200]}",
                                       system=PLOTTER, agent="diagram", trace=trace, temperature=0.0, json_mode=True))
    except (llm.LLMError, json.JSONDecodeError, TypeError) as e:
        trace.append({"type": "plot_fallback", "ok": False, "error": str(e)})
        return None
    if not spec.get("plottable"):
        return None
    out = python_exec(spec.get("code", ""))
    trace.append({"type": "tool", "agent": "diagram", "tool": "python_exec", "code": spec.get("code"), "result": out,
                  "ok": out.get("returncode") == 0})
    values = {ln[:3]: ln[4:] for ln in out.get("stdout", "").splitlines() if ln.startswith(("XS:", "YS:"))}
    try:
        xs, ys = ast.literal_eval(values["XS:"].strip()), ast.literal_eval(values["YS:"].strip())
        assert len(xs) == len(ys) > 1
    except (KeyError, ValueError, SyntaxError, AssertionError):
        return None
    import matplotlib
    matplotlib.use("Agg")                               # draw to a file, no window
    import matplotlib.pyplot as plt
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"plot_{hashlib.sha1(concept.encode()).hexdigest()[:12]}.png"
    fig, ax = plt.subplots(figsize=(6, 3.6), dpi=150)
    ax.plot(xs, ys, linewidth=2)
    ax.set(title=spec.get("title", concept), xlabel=spec.get("x_label", "x"), ylabel=spec.get("y_label", "y"))
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return {"path": str(path), "title": spec.get("title", concept)}


def legend(c: dict) -> list[str]:
    """'How to read this diagram' block from the vision check: type, key to every label, reading order."""
    lines = []
    if c.get("diagram_type"):
        lines.append(f"**Diagram type:** {c['diagram_type']}")
    key = [k for k in c.get("key") or [] if isinstance(k, dict) and k.get("label")]
    if key:
        lines += ["", "| Label | Meaning |", "|---|---|"] + [f"| {k['label']} | {k.get('meaning', 'unclear')} |" for k in key]
    if c.get("how_to_read"):
        lines += ["", f"**How to read it:** {c['how_to_read']}"]
    return lines + [""] if lines else []


def run(concept: str, explanation: str, trace: list) -> dict:
    """Returns {"selected", "candidates", "plot", "markdown", "errors"} — never raises."""
    errors, candidates = [], []
    try:
        candidates = search(concept, trace)
    except (requests.RequestException, ValueError) as e:
        trace.append({"type": "tool", "agent": "diagram", "tool": "commons_search", "ok": False, "error": str(e)})
        errors.append(f"Commons search failed: {e}")
    for c in candidates:
        try:
            c.update(score(c, concept, explanation, trace))
        except (llm.LLMError, requests.RequestException, json.JSONDecodeError, OSError) as e:
            c["score"], c["reason"] = -1, f"not checked: {e}"
            errors.append(f"{c['title']}: {e}")
    selected = sorted([c for c in candidates if c["score"] >= MIN_SCORE], key=lambda c: -c["score"])[:2]
    plot = None
    md = ["## Diagrams", ""]
    if selected:
        for c in selected:
            md += [f"![{c['title']}]({c['local_path']})", "",
                   f"*{c['title'].removeprefix('File:')}* — vision score {c['score']}/3 ({c.get('reason', '')}). "
                   f"Source: {c['page_url']} · Author: {c['author']} · Licence: {c['license']}", ""]
            md += legend(c)
    else:
        if errors and not candidates:
            why = "Wikimedia Commons could not be searched"
        else:
            why = "no candidates found" if not candidates else f"none of {len(candidates)} candidates scored ≥ {MIN_SCORE}/3"
        plot = plot_fallback(concept, explanation, trace)
        if plot:
            md += [f"![{plot['title']}]({plot['path']})", "",
                   f"*Generated plot (no suitable image: {why}) — values computed in python_exec, drawn with matplotlib.*", ""]
        else:
            md.append(f"_No suitable diagram ({why}); the concept is not a plottable relation._")
    return {"selected": selected, "candidates": candidates, "plot": plot, "errors": errors, "markdown": "\n".join(md)}
