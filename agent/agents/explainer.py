"""Explainer: writes the revision-guide answer. No tools — only the LLM, sources and mastery.

The format spec is loaded at runtime from prompts/<style>.md (revision2 by default).
"""
import re

from agent import config, faults, llm, teach_check
from agent.fields import parse_fields, strip_footer
from agent.memory import store
from agent.state import RunState

CONTRACT = """You are the Explainer agent in a mechanical-engineering tutoring system.
Write learning material that follows the FORMAT SPEC below, rendered as chat markdown.

Rules:
- Ground claims in the SOURCE EXCERPTS and cite them inline as [chunk_id]. Cite ONLY chunk_ids
  that appear in the excerpts. If the excerpts do not cover something, say it comes from general knowledge.
- Numeric problem: show the method and put the final value in ANSWER. Every number must come from the
  problem statement. If a required input is missing, do NOT assume a value: say exactly what is missing,
  set ANSWER: NONE and NEEDS_INFO: true.
- Teaching request with no single numeric result: ANSWER: NONE, NEEDS_INFO: false.
- PREREQ_GAPS: the prerequisites from the PLAN whose STUDENT MASTERY is "unseen". Add a 🔗 link callout for them.
- Scope: one unit, at most 2 practice questions, under ~700 words before the footer.
- End with EXACTLY these four plain-text lines and nothing after them:
ANSWER: <number then unit in pint syntax, e.g. 63.7 MPa or 2.5 kN — or NONE>
CITATIONS: [chunk_id, chunk_id]
PREREQ_GAPS: [concept, concept]
NEEDS_INFO: <true|false>

=== FORMAT SPEC ===
"""


def load_spec(style: str) -> str:
    text = (config.PROMPTS_DIR / f"{style}.md").read_text(encoding="utf-8")
    text = re.sub(r"\A---.*?---\s*", "", text, flags=re.DOTALL)   # drop YAML frontmatter
    if config.COMPACT_SPEC:                                          # F7: §11 examples are ~half the tokens
        text = text.split("## 11. Examples")[0]
    return text


def _excerpt(s: dict) -> str:
    """[chunk_id] (source p.N) + text. Wikipedia excerpts have no page number."""
    where = f"{s['source']} p.{s['page']}" if s.get("page") else s["source"]
    return f"[{s['chunk_id']}] ({where})\n{s['text']}"


def build_prompt(state: RunState, feedback: list[str]) -> str:
    excerpts = "\n\n".join(_excerpt(s) for s in state.sources) or "(no excerpts found)"
    prereqs = state.plan.get("prereqs", [])
    mastery = store.mastery_of(prereqs + [state.plan.get("concept") or ""])
    parts = [f"REQUEST:\n{state.request}",
             f"PLAN: concept={state.plan.get('concept')!r}, task={state.plan.get('task')!r}, prereqs={prereqs}",
             f"STUDENT MASTERY: {mastery}",
             f"SOURCE EXCERPTS:\n{excerpts}"]
    if feedback:
        parts.append("CRITIC FEEDBACK on your previous draft — fix every point:\n- " + "\n- ".join(feedback)
                     + f"\n\nPREVIOUS DRAFT:\n{state.draft}")
    return "\n\n".join(parts)


def run(state: RunState, feedback: list[str] | None = None) -> None:
    system = CONTRACT + load_spec(state.style)
    if config.STRICT_TEACHING:                                # opt-in: must-have checklist at the end
        system += teach_check.CHECKLIST
    state.draft = llm.generate(build_prompt(state, feedback or []), system=system,
                               agent="explainer", trace=state.trace)
    if "bad_footer" in faults.ACTIVE and not feedback:     # injected fault: first draft loses its footer
        state.draft = strip_footer(state.draft)
    state.fields = parse_fields(state.draft)
