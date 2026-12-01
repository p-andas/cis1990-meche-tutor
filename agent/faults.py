"""Injected faults for robustness tests:  python run.py "..." --fault wiki_down

Each name switches on one failure at a known point so we can check the run still completes.
"""
NAMES = {
    "wiki_down": "Wikipedia tool returns an error (service unavailable)",
    "kb_raise": "kb_search raises an exception inside the tool",
    "critic_llm_fail": "the Critic's LLM call fails (LLMError)",
    "bad_footer": "the Explainer's first draft is missing its footer",
    # post-freeze extensions
    "commons_down": "Wikimedia Commons search fails (Diagram agent)",
    "vision_fail": "the vision check on a diagram candidate fails (Diagram agent)",
    "pdf_missing": "the PDF renderer is unavailable (PDF export)",
}
ACTIVE: set[str] = set()
