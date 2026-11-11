"""pint helpers shared by the Critic and the eval graders. Numbers are compared here, never by the LLM."""
import re

import pint

ureg = pint.UnitRegistry()

_UNICODE = {"·": "*", "×": "*", "−": "-", "²": "**2", "³": "**3", "µ": "u", "μ": "u", "Ω": "ohm"}


def parse_quantity(text: str) -> pint.Quantity | None:
    """'63.7 MPa' → Quantity(63.7, 'megapascal'); None if it can't be parsed or has no number."""
    if not text:
        return None
    s = text.strip().strip("*`").replace(",", "")
    for a, b in _UNICODE.items():
        s = s.replace(a, b)
    s = re.sub(r"\s*\*\s*10\s*\^?\s*\*?\*?\s*(-?\d+)", r"e\1", s)   # 6.4 × 10^7 → 6.4e7
    s = s.replace("^", "**")
    try:
        q = ureg.Quantity(s)
    except Exception:
        return None
    return q if isinstance(q, pint.Quantity) else ureg.Quantity(q, "dimensionless")


def close(a: pint.Quantity, b: pint.Quantity, tol: float) -> tuple[bool, str]:
    """(within tol?, explanation). Different dimensions are never close."""
    if a.dimensionality != b.dimensionality:
        return False, f"dimension mismatch: {a.units} vs {b.units}"
    av, bv = a.to_base_units().magnitude, b.to_base_units().magnitude
    rel = abs(av - bv) / max(abs(bv), 1e-300)
    return rel <= tol, f"relative difference {rel:.2%} (tolerance {tol:.0%})"
