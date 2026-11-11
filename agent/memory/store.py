"""Concept/mastery store: agent/memory/concepts.json

    { "method of joints": {"mastery": "seen", "prereqs": ["free body diagrams"], "last_seen": "2026-11-11"} }

mastery levels mirror the revision-guide self-rating: unseen < seen < nearly < nailed.
"""
import datetime
import json

from agent import config

LEVELS = ["unseen", "seen", "nearly", "nailed"]


def _key(concept: str) -> str:
    return concept.strip().lower()


def load() -> dict:
    try:
        return json.loads(config.CONCEPTS_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(store: dict) -> None:
    config.CONCEPTS_PATH.write_text(json.dumps(store, indent=2, sort_keys=True), encoding="utf-8")


def mastery_of(concepts: list[str]) -> dict[str, str]:
    store = load()
    return {c: store.get(_key(c), {}).get("mastery", "unseen") for c in concepts}


def mark_seen(concept: str, prereqs: list[str]) -> dict:
    """Record that a concept was taught. Never lowers an existing mastery level."""
    store = load()
    entry = store.setdefault(_key(concept), {"mastery": "unseen", "prereqs": [], "last_seen": None})
    if LEVELS.index(entry["mastery"]) < LEVELS.index("seen"):
        entry["mastery"] = "seen"
    entry["prereqs"] = sorted(set(entry["prereqs"]) | {_key(p) for p in prereqs})
    entry["last_seen"] = datetime.date.today().isoformat()
    save(store)
    return entry
