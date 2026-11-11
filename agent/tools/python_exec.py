"""Tool: run a short Python calculation in a separate process. Used only by the Critic.

Safety (good enough for a course demo, NOT a real security sandbox):
  1. static check: only `math`, `numpy`, `pint` may be imported; no open/exec/eval/__import__
  2. separate process with `-I` (isolated mode), empty temp working dir, 10 s timeout
"""
import ast
import subprocess
import sys
import tempfile

from agent import config

ALLOWED_IMPORTS = {"math", "numpy", "pint"}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals"}
PRELUDE = "import math\nimport pint\nureg = pint.UnitRegistry()\nQ_ = ureg.Quantity\n"


def _check(code: str) -> str | None:
    """Return an error message if the code uses anything outside the allow-list."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"syntax error: {e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            bad = [m for m in mods if m.split(".")[0] not in ALLOWED_IMPORTS]
            if bad:
                return f"import not allowed: {bad}"
        if isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"name not allowed: {node.id}"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"dunder attribute not allowed: {node.attr}"
    return None


def python_exec(code: str) -> dict:
    """Returns {"stdout", "stderr", "returncode"} or {"error"} — never raises."""
    problem = _check(code)
    if problem:
        return {"error": problem}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            p = subprocess.run([sys.executable, "-I", "-c", PRELUDE + code], cwd=tmp,
                               capture_output=True, text=True, timeout=config.PYEXEC_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"error": f"timed out after {config.PYEXEC_TIMEOUT_S}s"}
    return {"stdout": p.stdout[-2000:], "stderr": p.stderr[-2000:], "returncode": p.returncode}
