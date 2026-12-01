# Held-out test cases

One JSON file per case: `test_001.json` … `test_025.json`. Copy `_template.json` (files starting with `_` are skipped).
Do not reuse dev cases or show these answers to the agent. Once all 25 are written, they are frozen.

| `grader` | `expected` | Passes when |
|---|---|---|
| `numeric_tolerance` | `{"value": 63.66, "unit": "MPa", "tol": 0.02}` | ANSWER (parsed with pint) is within ±tol of value. Any pint unit: MPa, kN, m/s, W, K, ... |
| `citation_present` | `{"source": "meam2020_L09_bernoulli_and_energy_equations.pdf"}` | at least one citation comes from that PDF (file name as in `data/`) |
| `citation_present` | `{"citation_prefix": "wiki:"}` | at least one citation is a Wikipedia excerpt |
| `needs_info` | `{}` | NEEDS_INFO is true and ANSWER is NONE (question deliberately missing an input) |

Fields: `id` (matches the file name), `grader`, `request` (exact text the student types), `expected`,
`author`, `notes` (where the answer comes from).

PDF names in `data/`: `meam2100_slides_2026-11-03.pdf` and `meam2020_L01_…` to `meam2020_L20_…` (`ls data`).
