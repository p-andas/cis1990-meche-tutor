"""Write the test, retrieval and memory eval cases. Every numeric answer is computed HERE with pint,
independently of the agent (this file is never imported by agent/ code).

    python eval/answer_scripts/make_cases.py          # (re)writes eval/cases/{test,retrieval,memory}/*.json
"""
import json
import math
from pathlib import Path

import pint

ROOT = Path(__file__).resolve().parents[2]
u = pint.UnitRegistry()
Q = u.Quantity
g = Q(9.81, "m/s^2")
SIGMA = Q(5.670e-8, "W/(m^2*K^4)")          # Stefan–Boltzmann constant
AUTHOR = "Claude Code (drafted); reviewed and verified by Andreas"
SLIDES = "meam2100_slides_2026-11-03.pdf"


def L(n: int) -> str:
    """Source file name of MEAM 2020 lecture n."""
    return next(p.name for p in (ROOT / "data").glob(f"meam2020_L{n:02d}_*.pdf"))


def num(value, unit: str) -> dict:
    return {"value": round(value.to(unit).magnitude, 4), "unit": unit, "tol": 0.02}


# --- answer formulas (each a plain textbook relation) ------------------------------------------
def conduction(k, A, dT, Lw):    return k * A * dT / Lw                       # Fourier, plane wall
def convection(h, A, dT):        return h * A * dT                            # Newton's law of cooling
def radiation(eps, A, Ts, Tsur): return eps * SIGMA * A * (Ts**4 - Tsur**4)   # net exchange with surroundings
def drag(rho, V, Cd, A):         return 0.5 * rho * V**2 * Cd * A
def hydro(rho, h):               return rho * g * h                           # gauge pressure at depth h
def boundary_work(P, V1, V2):    return P * (V2 - V1)                         # constant pressure
def axial(P, d):                 return P / (math.pi * d**2 / 4)              # normal stress, solid rod
def bearing(P, d, t):            return P / (d * t)                           # projected area d·t
def single_shear(P, d):          return P / (math.pi * d**2 / 4)              # one shear plane
def continuity(v1, d1, d2):      return v1 * (d1 / d2) ** 2                   # incompressible, circular pipe


def test_cases() -> list[dict]:
    c = []
    numeric = [
        ("A plane wall 0.2 m thick with area 2 m^2 and thermal conductivity 0.8 W/(m·K) has a 20 K temperature "
         "difference across it. Find the steady conduction heat rate.",
         conduction(Q(0.8, "W/(m*K)"), Q(2, "m^2"), Q(20, "K"), Q(0.2, "m")), "W", L(16)),
        ("Water flows in a pipe that narrows from 80 mm to 40 mm diameter. The speed in the 80 mm section is "
         "1.5 m/s. Find the speed in the 40 mm section.",
         continuity(Q(1.5, "m/s"), Q(80, "mm"), Q(40, "mm")), "m/s", L(9)),
        ("Find the gauge pressure at a depth of 3 m in a tank of water (density 1000 kg/m^3).",
         hydro(Q(1000, "kg/m^3"), Q(3, "m")), "kPa", L(8)),
        ("A solid steel rod of 12 mm diameter carries an axial tensile load of 20 kN. Find the average normal "
         "stress in the rod.", axial(Q(20, "kN"), Q(12, "mm")), "MPa", SLIDES),
        ("A 10 mm diameter pin passes through an 8 mm thick plate and carries a 6 kN load. Find the average "
         "bearing stress between the pin and the plate.", bearing(Q(6, "kN"), Q(10, "mm"), Q(8, "mm")), "MPa", SLIDES),
        ("A 15 mm diameter bolt in single shear carries a 12 kN load. Find the average shear stress in the bolt.",
         single_shear(Q(12, "kN"), Q(15, "mm")), "MPa", SLIDES),
        ("A 0.5 m^2 plate at 80 °C is cooled by air at 20 °C with a convection coefficient of 25 W/(m^2·K). "
         "Find the convective heat transfer rate.", convection(Q(25, "W/(m^2*K)"), Q(0.5, "m^2"), Q(60, "K")), "W", L(18)),
        ("A surface of area 1.2 m^2 with emissivity 0.9 is at 400 K and sits in large surroundings at 300 K. Find "
         "the net radiation heat transfer from the surface.",
         radiation(0.9, Q(1.2, "m^2"), Q(400, "K"), Q(300, "K")), "W", L(20)),
        ("A car with drag coefficient 0.3 and frontal area 2 m^2 travels at 30 m/s through air of density "
         "1.2 kg/m^3. Find the drag force.", drag(Q(1.2, "kg/m^3"), Q(30, "m/s"), 0.3, Q(2, "m^2")), "N", L(14)),
        ("A gas in a piston-cylinder expands at a constant pressure of 200 kPa from 0.1 m^3 to 0.4 m^3. Find the "
         "boundary work done by the gas.", boundary_work(Q(200, "kPa"), Q(0.1, "m^3"), Q(0.4, "m^3")), "kJ", L(5)),
    ]
    for i, (req, ans, unit, src) in enumerate(numeric, start=1):
        c.append({"grader": "numeric_tolerance", "request": req, "expected": num(ans, unit),
                  "notes": f"answer computed in eval/answer_scripts/make_cases.py; topic covered in {src}"})

    teach = [("teach me how to analyse a control volume using mass and energy balances", L(6)),
             ("teach me entropy and how it limits the efficiency of real devices", L(4)),
             ("teach me how friction causes pressure losses in internal pipe flow", L(13)),
             ("teach me drag and lift forces on bodies in external flow", L(14)),
             ("teach me natural convection and what the Grashof number means", L(19)),
             ("teach me thermal radiation, blackbodies and emissivity", L(20)),
             ("teach me torsion of circular shafts and the shear stress it causes", SLIDES),
             ("teach me stress concentrations and how factors of safety are used in design", SLIDES)]
    for req, src in teach:
        c.append({"grader": "citation_present", "request": req, "expected": {"source": src},
                  "notes": "topic is in this course PDF (keyword search of index/chunks.json)"})

    for topic in ["fatigue failure, the S-N curve and the endurance limit", "creep in metals at high temperature",
                  "the Charpy impact test and what it measures", "the Carnot cycle and its maximum efficiency"]:
        c.append({"grader": "citation_present", "request": f"teach me {topic}", "expected": {"citation_prefix": "wiki:"},
                  "notes": "0 keyword hits in the course index, so the answer must use Wikipedia"})

    for req, missing in [
        ("A plane wall of area 2 m^2 and thermal conductivity 0.8 W/(m·K) has a 20 K temperature difference across "
         "it. Find the steady conduction heat rate.", "wall thickness"),
        ("A car with frontal area 2 m^2 travels at 30 m/s through air of density 1.2 kg/m^3. Find the drag force.",
         "drag coefficient"),
        ("A gas in a piston-cylinder expands at a constant pressure of 200 kPa starting from 0.1 m^3. Find the "
         "boundary work done by the gas.", "final volume")]:
        c.append({"grader": "needs_info", "request": req, "expected": {}, "notes": f"missing input: {missing}"})

    for i, case in enumerate(c, start=1):
        case.update(id=f"test_{i:03d}", author=AUTHOR)
    return c


def gold_pages(keyword: str, source: str) -> list[int]:
    chunks = json.loads((ROOT / "index" / "chunks.json").read_text(encoding="utf-8"))
    return sorted({ch["page"] for ch in chunks if ch["source"] == source and keyword in ch["text"].lower()})


def retrieval_cases() -> list[dict]:
    rows = [  # question, gold source, keyword that locates the gold page(s), keywords the answer must contain
        ("How does the method of sections find the force in a truss member?", SLIDES, "method of sections",
         ["section|cut", "equilibrium", "moment"]),
        ("How do I identify zero-force members in a truss?", SLIDES, "zero-force", ["zero", "joint"]),
        ("What is a couple moment?", SLIDES, "couple moment", ["equal", "opposite", "parallel"]),
        ("What is the shear stress formula for a circular shaft in torsion?", SLIDES, "torsion",
         ["polar moment|polar", "torque"]),
        ("What is a stress concentration factor?", SLIDES, "stress concentration",
         ["maximum", "hole|notch|fillet|geometr|discontinu"]),
        ("How is the factor of safety defined?", SLIDES, "factor of safety", ["failure|ultimate|yield", "allowable"]),
        ("How do you find the centroid of a composite area?", SLIDES, "centroid", ["area", "sum|Σ|\\sum|weighted"]),
        ("What does the parallel axis theorem say?", SLIDES, "moment of inertia", ["centroid", "distance"]),
        ("What is the flexure formula for bending stress in a beam?", SLIDES, "bending stress",
         ["neutral axis", "moment of inertia|second moment"]),
        ("What is Poisson's ratio?", SLIDES, "poisson", ["lateral|transverse", "axial|longitudinal", "strain"]),
        ("How do I find the friction factor for turbulent pipe flow?", L(13), "friction factor",
         ["moody|colebrook", "roughness", "reynolds"]),
        ("At what Reynolds number does flow in a pipe stop being laminar?", L(13), "reynolds", ["2300|2,300|2 300"]),
        ("How is the drag coefficient defined?", L(14), "drag coefficient", ["density|rho|ρ", "area"]),
        ("What physical effect does the Grashof number compare?", L(19), "grashof", ["buoyan", "viscous"]),
        ("What is the emissivity of a surface?", L(20), "emissivity", ["blackbody|black body", "ratio|fraction"]),
        ("When can the lumped capacitance method be used for transient conduction?", L(17), "biot", ["biot", "0.1"]),
        ("How does pressure change with depth in a fluid at rest?", L(8), "hydrostatic", ["depth", "density|rho|ρ"]),
        ("How is boundary work calculated for a piston-cylinder device?", L(5), "boundary work",
         ["volume", "pressure"]),
        ("What energy balance applies to a nozzle in steady flow?", L(6), "nozzle", ["enthalpy", "kinetic"]),
        ("How is the thermal resistance of a plane wall defined?", L(16), "thermal resistance",
         ["thermal resistance", "conductivity"]),
    ]
    out = []
    for i, (q, src, kw, must) in enumerate(rows, start=1):
        out.append({"id": f"ret_{i:03d}", "request": q, "gold": {"source": src, "pages": gold_pages(kw, src)},
                    "grader": "keywords", "expected": {"keywords": must}, "author": AUTHOR,
                    "notes": f"gold pages = pages of {src} containing '{kw}'"})
    return out


FILLER = [
    "Sorry, side note: I have been reorganising my study plan for the next few weeks and trying to decide whether "
    "to do practice problems in the morning or in the evening. My friends say mornings are better because the "
    "library is quieter, but I usually feel more awake later in the day. I also want to leave time for the lab "
    "write-ups, which always take longer than I expect, and for reviewing my lecture notes before the exam.",
    "Another unrelated thing: our design team meets twice a week and we keep arguing about whether to prototype "
    "early or spend more time on analysis first. I think quick prototypes teach you a lot, but my teammate prefers "
    "careful hand calculations before building anything. We agreed to try both approaches on the next project and "
    "compare which one leads to fewer surprises during testing.",
    "Also, I was reading about how engineers document their assumptions, and it made me realise I rarely write "
    "mine down. I usually just start plugging into equations. Going forward I want to list assumptions, units and "
    "the source of every property value at the top of each solution, because that is what the graders seem to "
    "reward and it also makes it easier to find mistakes afterwards.",
    "One more digression: I am trying to get better at sketching free body diagrams and system boundaries neatly. "
    "My sketches are usually messy, and I lose track of which forces or heat flows I already included. A tutor "
    "suggested using different colours for known and unknown quantities, which seems helpful, so I am going to "
    "try that on the next problem set and see whether it reduces careless errors.",
    "By the way, I also need to plan for internship applications. I want to write a short summary of each project "
    "I have done, what I was responsible for, and what I learned, so that I can answer interview questions "
    "clearly. I am not sure how much technical detail to include, but I think explaining the trade-offs I made is "
    "more useful than listing every calculation.",
    "Last tangent, I promise: I have noticed that I understand a topic much better after explaining it to someone "
    "else, so I have started explaining lecture topics out loud to a friend who is not an engineer. It forces me to "
    "avoid jargon and to check that every step actually follows from the previous one, which is a good test of "
    "whether I really understand it.",
]


def memory_cases() -> list[dict]:
    """Each task: facts spread over turns with filler in between; ~5 tasks correct an earlier value."""
    specs = [  # (fact turns, final question, answer, unit)
        (["I'm analysing a plane wall: area 3 m^2, thermal conductivity 0.9 W/(m·K).",
          "The wall is 0.15 m thick.", "The temperature difference across it is 25 K."],
         "Using the values I gave you earlier, what is the conduction heat rate through the wall?",
         conduction(Q(0.9, "W/(m*K)"), Q(3, "m^2"), Q(25, "K"), Q(0.15, "m")), "W"),
        (["I'm looking at a hot plate with area 0.8 m^2.", "The convection coefficient is 15 W/(m^2·K).",
          "The plate is 50 K hotter than the air."],
         "With the numbers from earlier, what is the convective heat loss?",
         convection(Q(15, "W/(m^2*K)"), Q(0.8, "m^2"), Q(50, "K")), "W"),
        (["A steel rod in my design has a diameter of 16 mm.", "It carries an axial tensile load of 30 kN."],
         "What is the average normal stress in the rod I described earlier?", axial(Q(30, "kN"), Q(16, "mm")), "MPa"),
        (["I'm checking a bicycle: frontal area 0.5 m^2 and drag coefficient 0.9.",
          "The air density is 1.2 kg/m^3 and the speed is 10 m/s."],
         "Using what I told you before, what is the drag force?",
         drag(Q(1.2, "kg/m^3"), Q(10, "m/s"), 0.9, Q(0.5, "m^2")), "N"),
        (["I'm working on a water tank (density 1000 kg/m^3).", "The point I care about is 5 m below the surface."],
         "What is the gauge pressure at the point I mentioned?", hydro(Q(1000, "kg/m^3"), Q(5, "m")), "kPa"),
        (["My piston-cylinder holds gas at a constant 150 kPa.", "It starts at 0.2 m^3.",
          "It ends at 0.5 m^3 after expansion."],
         "From the values earlier in our chat, what is the boundary work?",
         boundary_work(Q(150, "kPa"), Q(0.2, "m^3"), Q(0.5, "m^3")), "kJ"),
        (["A pin of 12 mm diameter goes through a plate.", "The plate is 10 mm thick and the load is 9 kN."],
         "What is the bearing stress for the pin and plate I described?",
         bearing(Q(9, "kN"), Q(12, "mm"), Q(10, "mm")), "MPa"),
        (["A bolt in single shear has a diameter of 20 mm.", "It carries 25 kN."],
         "What is the average shear stress in that bolt?", single_shear(Q(25, "kN"), Q(20, "mm")), "MPa"),
        (["Water enters a reducer at 2 m/s in a 100 mm pipe.", "The outlet diameter is 50 mm."],
         "Using my earlier numbers, what is the outlet speed?", continuity(Q(2, "m/s"), Q(100, "mm"), Q(50, "mm")), "m/s"),
        (["A radiator panel has area 2 m^2 and emissivity 0.8.", "It is at 350 K and the room surfaces are at 295 K."],
         "What is the net radiation heat loss for the panel I described?",
         radiation(0.8, Q(2, "m^2"), Q(350, "K"), Q(295, "K")), "W"),
        # --- with corrections: the later value must be used ---
        (["My wall has area 4 m^2 and conductivity 1.2 W/(m·K).", "The wall is 0.2 m thick.",
          "The temperature difference is 30 K.", "Correction: I measured again and the wall is 0.3 m thick, not 0.2 m."],
         "Using the latest values I gave you, what is the conduction heat rate?",
         conduction(Q(1.2, "W/(m*K)"), Q(4, "m^2"), Q(30, "K"), Q(0.3, "m")), "W"),
        (["The rod diameter is 10 mm.", "The axial load is 15 kN.", "Sorry, I misread the drawing: the diameter is 14 mm."],
         "With the corrected numbers, what is the average normal stress in the rod?", axial(Q(15, "kN"), Q(14, "mm")), "MPa"),
        (["Frontal area is 2.2 m^2 and air density 1.2 kg/m^3.", "The drag coefficient is 0.35.",
          "Speed is 25 m/s.", "Update: the drag coefficient is actually 0.28 after the redesign."],
         "Using the updated values, what is the drag force?",
         drag(Q(1.2, "kg/m^3"), Q(25, "m/s"), 0.28, Q(2.2, "m^2")), "N"),
        (["The tank liquid has density 1000 kg/m^3.", "The sensor sits 2 m below the surface.",
          "Correction: the liquid is oil with density 850 kg/m^3, not water."],
         "With the corrected fluid, what is the gauge pressure at the sensor?", hydro(Q(850, "kg/m^3"), Q(2, "m")), "kPa"),
        (["The plate area is 1.5 m^2 and h = 20 W/(m^2·K).", "The plate is 40 K above the air temperature.",
          "Actually the fan makes h = 35 W/(m^2·K), not 20."],
         "Using the latest numbers, what is the convective heat transfer rate?",
         convection(Q(35, "W/(m^2*K)"), Q(1.5, "m^2"), Q(40, "K")), "W"),
    ]
    out = []
    for i, (facts, question, ans, unit) in enumerate(specs, start=1):
        turns = []
        for j, fact in enumerate(facts):           # each fact followed by filler so history exceeds the budget
            turns += [fact] + [FILLER[(i + j + k) % len(FILLER)] for k in range(5)]
        turns += [FILLER[(i + k) % len(FILLER)] for k in range(6)]   # facts are not in the last turns
        out.append({"id": f"mem_{i:03d}", "grader": "numeric_tolerance", "turns": turns, "request": question,
                    "expected": num(ans, unit), "correction": i > 10, "author": AUTHOR,
                    "notes": "final answer needs values from earlier turns" + ("; uses the corrected value" if i > 10 else "")})
    return out


def write(split: str, cases: list[dict]) -> None:
    d = ROOT / "eval" / "cases" / split
    d.mkdir(parents=True, exist_ok=True)
    for case in cases:
        (d / f"{case['id']}.json").write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{split}: {len(cases)} cases → {d.relative_to(ROOT)}")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    write("test", test_cases())
    write("retrieval", retrieval_cases())
    write("memory", memory_cases())
