"""Explainer: writes the revision-guide answer. No tools — only the LLM, sources and mastery.

The format spec is loaded at runtime from prompts/<style>.md (revision2 by default).
"""
import re

from agent import config, llm
from agent.fields import parse_fields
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
    return re.sub(r"\A---.*?---\s*", "", text, flags=re.DOTALL)   # drop YAML frontmatter


def build_prompt(state: RunState, feedback: list[str]) -> str:
    excerpts = "\n\n".join(f"[{s['chunk_id']}] ({s['source']} p.{s['page']})\n{s['text']}"
                           for s in state.sources) or "(no course excerpts found)"
    prereqs = state.plan.get("prereqs", [])
    mastery = store.mastery_of(prereqs + [state.plan.get("concept", "")])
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
    state.draft = llm.generate(build_prompt(state, feedback or []), system=system,
                               agent="explainer", trace=state.trace)
    state.fields = parse_fields(state.draft)
