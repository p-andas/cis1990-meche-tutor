"""Session memory (F2): multi-turn conversations within a context budget.

Saved in agent/memory/sessions/<id>.json:
    turns    recent turns, verbatim            [{"role", "text", "t"}]
    summary  running summary of older turns    (written by an LLM call when the budget is exceeded)
    facts    values the student stated         {"wall thickness": {"value": "0.2 m", "t": "..."}}
Conflicting facts: the newer statement wins. Facts carry the time they were recorded; a later summary
overwrites an older value with the same name, and recent turns (sent verbatim) override the summary.

Three ways to give the agent the history (eval configs):
    none     only the current question
    full     every earlier turn verbatim, even beyond the budget
    summary  if history > CONTEXT_BUDGET_TOKENS: summarise all but the last KEEP_TURNS turns,
             then send summary + facts + last KEEP_TURNS turns
"""
import datetime
import json

from agent import config, llm

SUMMARY_SYSTEM = """You compress the earlier part of a tutoring conversation. Return JSON only:
{"summary": "<at most 100 words: what the student is working on>",
 "facts": {"<short quantity name>": "<value with unit>"}}
Include in facts EVERY numeric value the student stated (dimensions, loads, temperatures, properties).
If the student corrected a value, give only the corrected (latest) value."""


def now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def tokens(text: str) -> int:
    return len(text) // config.CHARS_PER_TOKEN


def new(session_id: str) -> dict:
    return {"id": session_id, "summary": "", "facts": {}, "turns": []}


def load(session_id: str) -> dict:
    path = config.SESSIONS_DIR / f"{session_id}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else new(session_id)


def save(session: dict) -> str:
    config.SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.SESSIONS_DIR / f"{session['id']}.json"
    path.write_text(json.dumps(session, indent=1), encoding="utf-8")
    return str(path.relative_to(config.ROOT))


def add_turn(session: dict, role: str, text: str) -> None:
    session["turns"].append({"role": role, "text": text, "t": now()})


def _turns_text(turns: list[dict]) -> str:
    return "\n".join(f"{t['role'].upper()}: {t['text']}" for t in turns)


def compress(session: dict, trace: list | None = None) -> None:
    """Fold all but the last KEEP_TURNS turns into the running summary and the facts table."""
    old, session["turns"] = session["turns"][:-config.KEEP_TURNS], session["turns"][-config.KEEP_TURNS:]
    known = "\n".join(f"{k} = {v['value']}" for k, v in session["facts"].items())
    prompt = (f"PREVIOUS SUMMARY:\n{session['summary'] or '(none)'}\n\nKNOWN FACTS:\n{known or '(none)'}\n\n"
              f"NEW TURNS TO FOLD IN:\n{_turns_text(old)}")
    try:
        out = json.loads(llm.generate(prompt, system=SUMMARY_SYSTEM, agent="memory", trace=trace,
                                      temperature=0.0, json_mode=True))
    except (json.JSONDecodeError, TypeError):
        out = {"summary": session["summary"], "facts": {}}
    session["summary"] = out.get("summary", session["summary"])
    t = now()
    for name, value in (out.get("facts") or {}).items():
        session["facts"][name.strip().lower()] = {"value": str(value), "t": t}   # newer value wins


def context(session: dict, mode: str, trace: list | None = None) -> str:
    """Text to put in front of the current question, according to the memory mode."""
    if mode == "none" or not session["turns"]:
        return ""
    if mode == "full":
        return "CONVERSATION SO FAR:\n" + _turns_text(session["turns"])
    if tokens(_turns_text(session["turns"]) + session["summary"]) > config.CONTEXT_BUDGET_TOKENS \
            and len(session["turns"]) > config.KEEP_TURNS:
        compress(session, trace)
    parts = []
    if session["summary"]:
        parts.append(f"SUMMARY OF EARLIER CONVERSATION:\n{session['summary']}")
    if session["facts"]:
        parts.append("VALUES THE STUDENT STATED (latest wins; a recent turn overrides these):\n"
                     + "\n".join(f"- {k} = {v['value']}" for k, v in session["facts"].items()))
    parts.append("RECENT TURNS:\n" + _turns_text(session["turns"]))
    return "\n\n".join(parts)


def with_context(ctx: str, question: str) -> str:
    return f"{ctx}\n\nCURRENT QUESTION:\n{question}" if ctx else question
