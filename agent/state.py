"""RunState: everything one run knows. Passed from agent to agent; saved as the trace."""
import time
from dataclasses import dataclass, field


@dataclass
class RunState:
    request: str
    style: str = "revision2"                     # which prompts/<style>.md the Explainer follows
    plan: dict = field(default_factory=dict)     # orchestrator output: concept, task, search_query, prereqs
    sources: list[dict] = field(default_factory=list)   # researcher excerpts (chunk_id, source, page, text)
    draft: str = ""                              # latest Explainer output
    fields: dict | None = None                   # parsed ANSWER / CITATIONS / PREREQ_GAPS / NEEDS_INFO
    critic_verdicts: list[dict] = field(default_factory=list)
    step_count: int = 0
    status: str = "running"                      # passed | unverified | format_failure | max_steps | error
    errors: list[str] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)

    def log(self, type: str, **data) -> None:
        self.trace.append({"t": round(time.time(), 2), "type": type, **data})
