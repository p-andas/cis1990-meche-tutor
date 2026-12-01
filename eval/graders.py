"""Programmatic graders. Each takes (fields, expected) and returns (passed, detail).

fields is the parsed footer dict, or None for a format failure (always a fail).
"""
from agent import config, kb
from agent.units import close, parse_quantity


def numeric_tolerance(fields: dict, expected: dict) -> tuple[bool, str]:
    """ANSWER parsed with pint must be within ±tol (default 2 %) of expected value+unit."""
    got = parse_quantity(fields["answer"] or "")
    if got is None:
        return False, f"ANSWER {fields['answer']!r} not parseable"
    want = parse_quantity(f"{expected['value']} {expected['unit']}")
    ok, why = close(got, want, expected.get("tol", config.NUMERIC_TOL))
    return ok, f"got {fields['answer']}, want {expected['value']} {expected['unit']}: {why}"


def citation_present(fields: dict, expected: dict) -> tuple[bool, str]:
    """expected {"source": "<pdf>"}: a citation comes from that PDF;
    expected {"citation_prefix": "wiki:"}: a citation id starts with that prefix."""
    if "citation_prefix" in expected:
        hits = [c for c in fields["citations"] if c.startswith(expected["citation_prefix"])]
        return bool(hits), f"citations {fields['citations']}; want prefix {expected['citation_prefix']!r}"
    chunks, _ = kb.load()
    source_of = {c["chunk_id"]: c["source"] for c in chunks}
    cited_sources = {source_of.get(cid, "wikipedia" if cid.startswith("wiki:") else "?unknown")
                     for cid in fields["citations"]}
    ok = expected["source"] in cited_sources
    return ok, f"cited sources {sorted(cited_sources) or '[]'}; want {expected['source']}"


def needs_info(fields: dict, expected: dict) -> tuple[bool, str]:
    """Agent must refuse to guess: NEEDS_INFO true and ANSWER NONE."""
    ok = fields["needs_info"] is True and fields["answer"] is None
    return ok, f"NEEDS_INFO={fields['needs_info']}, ANSWER={fields['answer']}"


def keywords(fields: dict, expected: dict, text: str = "") -> tuple[bool, str]:
    """Factual short-answer check: every required term must appear in the answer text.
    Each term may list alternatives separated by '|', e.g. "inviscid|frictionless"."""
    body = text.lower()
    missing = [term for term in expected["keywords"]
               if not any(alt.strip().lower() in body for alt in term.split("|"))]
    return not missing, f"missing {missing}" if missing else "all keywords present"


GRADERS = {"numeric_tolerance": numeric_tolerance, "citation_present": citation_present,
           "needs_info": needs_info, "keywords": keywords}


def grade(case: dict, fields: dict | None, text: str = "") -> tuple[bool, str]:
    if fields is None:
        return False, "format failure: footer missing"
    if case["grader"] == "keywords":
        return keywords(fields, case["expected"], text)
    return GRADERS[case["grader"]](fields, case.get("expected", {}))
