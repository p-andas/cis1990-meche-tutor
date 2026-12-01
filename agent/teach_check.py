"""Strict teaching mode (opt-in --strict): check a revision-guide answer against the spec in code.

prompts/revision2.md is long, and a small model drops its subtler rules (design rationale, pinned annotations,
graded practice tags). Each rule below is a cheap text check; every miss becomes a precise revision
instruction that goes back to the Explainer through the existing Critic loop.
"""
import re

# Appended to the END of the Explainer's system prompt in strict mode (small models weigh recent text most).
CHECKLIST = """

=== MUST-HAVE CHECKLIST (strict mode — every item is checked in code) ===
1. Lead: first sentence defines the concept with the key term in **bold**.
2. Artefact: an equation, code block, diagram or table near each abstract claim.
3. Annotations: in every code-block artefact, pin reasons to specific parts with "←" or "└─" lines.
4. Symbol table: if there are equations, a table with columns Symbol | Meaning | Unit.
5. "> 🎯 **Use when:**" — trigger words or situations.
6. "> ⚠️ **Pitfall:**" — common mistake + the correct move.
7. "> 💡 **Tip:**" — design rationale: WHY real systems are built/operated this way (because / rather than / trade-off).
8. "### Worked example `[Applied · N marks]`" — question, method, answer.
9. "**Now try this**" — 1–2 questions tagged like `[Core · 1 mark]` / `[Applied · 3 marks]` / `[Stretch · 2 marks]`.
10. "**Answers**" — after the practice questions, with working for Applied/Stretch.
"""

TAG = r"\[(Core|Applied|Stretch)\s*·\s*\d+\s*(marks?|min)"


def _body(text: str) -> str:
    """Answer text without the four machine-readable footer lines."""
    return re.sub(r"(?m)^\s*(ANSWER|CITATIONS|PREREQ_GAPS|NEEDS_INFO)\s*:.*$", "", text)


def checks(draft: str) -> dict[str, tuple[bool, str]]:
    """{rule: (passed, instruction if it failed)}"""
    t = _body(draft)
    code_blocks = re.findall(r"```.*?```", t, flags=re.DOTALL)
    has_math = "$" in t
    lines = [ln.strip() for ln in t.splitlines() if ln.strip() and not ln.strip().startswith(("#", ">", "```", "|", "-"))]
    practice_at = t.find("Now try this")
    answers_at = t.rfind("Answers")
    return {
        "lead": (bool(lines) and "**" in lines[0],
                 "Start with a 1–3 sentence lead that defines the concept with the key term in **bold**."),
        "artefact": (bool(code_blocks) or "$$" in t or "|---" in t,
                     "Add a concrete artefact (equation, annotated diagram/code block, or table)."),
        "annotations": (not code_blocks or any("←" in b or "└─" in b for b in code_blocks),
                        "Pin annotations inside the code-block artefact with '←' or '└─' lines that give a rule or reason."),
        "symbol_table": (not has_math or bool(re.search(r"\|\s*Symbol\s*\|", t)),
                         "Add a table `| Symbol | Meaning | Unit |` defining every symbol used in the equations."),
        "use_when": ("🎯" in t, "Add '> 🎯 **Use when:**' with trigger words or situations."),
        "pitfall": ("⚠️" in t, "Add '> ⚠️ **Pitfall:**' — a common mistake and the correct move."),
        "design_rationale": (bool(re.search(r"💡[^\n]*(why|because|rather than|so that|trade)", t, flags=re.I)),
                             "Add '> 💡 **Tip:**' giving the design rationale — WHY real systems are built or operated "
                             "this way (use 'because' or 'rather than')."),
        "worked_example": (bool(re.search(r"Worked example", t, flags=re.I)) and bool(re.search(TAG, t)),
                           "Add '### Worked example `[Applied · N marks]`' with the question, method and answer."),
        "graded_practice": (practice_at >= 0 and bool(re.search(TAG, t[practice_at:])),
                            "Add '**Now try this**' with 1–2 questions tagged `[Core · 1 mark]` / `[Applied · 3 marks]`."),
        "answers": (practice_at >= 0 and answers_at > practice_at,
                    "Add an '**Answers**' section after the practice questions."),
    }


def issues(draft: str) -> list[str]:
    return [f"Format ({rule}): {fix}" for rule, (ok, fix) in checks(draft).items() if not ok]


def score(draft: str) -> float:
    c = checks(draft)
    return sum(ok for ok, _ in c.values()) / len(c)
