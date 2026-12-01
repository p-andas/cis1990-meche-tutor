"""Check every eval case file WITHOUT running the agent.

    python eval/validate_cases.py
Checks: required fields, unique ids that match file names, known graders, parseable expected units,
gold/expected sources exist in the index, memory tasks exceed the context budget, no request copied from dev.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from agent import config, kb               # noqa: E402
from agent.units import parse_quantity     # noqa: E402
from graders import GRADERS                # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sources = {c["source"] for c in kb.load()[0]}
    dev_requests = {json.loads(p.read_text(encoding="utf-8"))["request"]
                    for p in (ROOT / "eval" / "cases" / "dev").glob("dev_*.json")}
    problems, counts, seen = [], {}, set()
    for split in ["dev", "test", "retrieval", "memory"]:
        for p in sorted((ROOT / "eval" / "cases" / split).glob("*.json")):
            if p.name.startswith("_"):
                continue
            c = json.loads(p.read_text(encoding="utf-8"))
            where = f"{split}/{p.name}"
            counts.setdefault(split, {}).setdefault(c.get("grader", "none"), 0)
            counts[split][c.get("grader", "none")] += 1
            if c.get("id") != p.stem:
                problems.append(f"{where}: id {c.get('id')!r} != file name")
            if c["id"] in seen:
                problems.append(f"{where}: duplicate id")
            seen.add(c["id"])
            if not c.get("request"):
                problems.append(f"{where}: no request")
            if split != "dev" and c["request"] in dev_requests:
                problems.append(f"{where}: request copied from a dev case")
            grader, exp = c.get("grader"), c.get("expected", {})
            if grader and grader not in GRADERS:
                problems.append(f"{where}: unknown grader {grader}")
            if grader == "numeric_tolerance" and parse_quantity(f"{exp.get('value')} {exp.get('unit')}") is None:
                problems.append(f"{where}: expected value/unit not parseable")
            if grader == "citation_present" and "source" in exp and exp["source"] not in sources:
                problems.append(f"{where}: expected source not in index: {exp['source']}")
            if grader == "keywords" and not exp.get("keywords"):
                problems.append(f"{where}: keywords grader without keywords")
            if "gold" in c:
                if c["gold"]["source"] not in sources:
                    problems.append(f"{where}: gold source not in index")
                if not c["gold"].get("pages"):
                    problems.append(f"{where}: gold has no pages")
            if split == "memory":
                chars = sum(len(t) for t in c["turns"])
                if chars // config.CHARS_PER_TOKEN <= config.CONTEXT_BUDGET_TOKENS:
                    problems.append(f"{where}: history {chars // config.CHARS_PER_TOKEN} tokens ≤ budget")
    for split, by in counts.items():
        print(f"{split:10s} {sum(by.values()):3d} cases  {by}")
    print("\n".join(problems) if problems else "OK: all case files valid")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
