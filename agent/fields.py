"""Parse the machine-readable footer every answer must end with:

    ANSWER: 63.7 MPa          (or NONE)
    CITATIONS: [chunk_id, ...]
    PREREQ_GAPS: [concept, ...]
    NEEDS_INFO: true|false

Returns None if any field is missing → the run is a format failure (never a crash).
"""
import re

# tolerate markdown decoration the model sometimes adds: **ANSWER:**, `ANSWER:`
_LINE = r"^[\s*`>]*{name}[*`]*\s*:\s*[*`]*(?P<v>.*?)[*`]*\s*$"


def _last(name: str, text: str) -> str | None:
    hits = re.findall(_LINE.format(name=name), text, flags=re.MULTILINE | re.IGNORECASE)
    return hits[-1].strip() if hits else None   # last occurrence = the footer, not the body


def _list(raw: str) -> list[str]:
    inner = raw.strip().strip("[]")
    return [x.strip().strip("'\"` ") for x in inner.split(",") if x.strip().strip("'\"` ")]


def parse_fields(text: str) -> dict | None:
    raw = {k: _last(k, text) for k in ("ANSWER", "CITATIONS", "PREREQ_GAPS", "NEEDS_INFO")}
    if any(v is None for v in raw.values()):
        return None
    answer = raw["ANSWER"]
    return {
        "answer": None if answer.upper() in ("NONE", "") else answer,
        "citations": _list(raw["CITATIONS"]),
        "prereq_gaps": _list(raw["PREREQ_GAPS"]),
        "needs_info": raw["NEEDS_INFO"].lower().startswith("true"),
    }


def strip_footer(text: str) -> str:
    """The answer body without the four footer lines (for display)."""
    keep = [ln for ln in text.splitlines()
            if not re.match(r"^[\s*`>]*(ANSWER|CITATIONS|PREREQ_GAPS|NEEDS_INFO)[*`]*\s*:", ln, re.I)]
    return "\n".join(keep).rstrip()
