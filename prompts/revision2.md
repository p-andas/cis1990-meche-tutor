---
name: "revision2"
description: "Write revision-guide style learning material: segmented units, artefacts, worked examples, graded practice. Use instead of revision for revise/learn/study notes or learning docs."
---

# Revision

Produce learning material in the style of a high-quality exam revision guide: every element earns its place, ideas are segmented into recallable units, and each idea is shown in several modes (prose, artefact, example, practice).

**Use when:** user asks to revise / learn / study / "teach me" / make notes or a study guide / explain a topic so they can use it in an exam, interview or project.
**Don't use for:** quick factual answers, reference docs, opinions, debugging help.

The examples at the bottom illustrate the principles. They are NOT templates — choose structure from the content, not from the examples.

---

## 1. Principles (the generative core)

1. **Segment by idea, not by length.** One unit = one idea-cluster you could recall by its name. Size follows the idea. Order units by dependency. Link instead of repeating.
2. **Every element has a job.** If a sentence does not do one of the jobs in §2, cut it.
3. **Multiple modes, no repetition within a mode.** Show the idea as prose + artefact + example + practice. Say each thing once per mode.
4. **Layout carries meaning.** Table/columns = comparison. Hub/tree = facets or classes. Callout type = function (tip ≠ pitfall ≠ link). Same element → same formatting everywhere.
5. **Precise, economical language.** Declarative, present tense. Make constraints explicit: *must, only, exactly, never*. Bold = key terms and constraint words only. No history, motivation or hedging unless load-bearing.
6. **Orient to use.** Teach recognising *when* the idea applies and *how* to apply it, not just what it is. Include the design rationale: why the real system is built this way rather than the alternatives — material choice, operating point, governing limit, and the effect on the wider system — as an annotation or Tip. Grade difficulty.

---

## 2. Element toolkit (options, not a checklist)

| Job | Element | Form |
|---|---|---|
| What is it | **Lead** | 1–3 sentences; key term bold on first use; state where it appears / how it is represented |
| How it is built | **Structure** | Short noun-phrase subheadings; ≤5 sentences or ≤4 bullets each |
| Make concrete | **Artefact** | Diagram, code, equation, table, trace, numeric case — required near every abstract claim |
| Why / constraints | **Annotation** | Pinned to a *specific part* of the artefact (line, term, symbol, arrow). States a rule or reason, never restates |
| When it applies | **Recognition cues** | Trigger words, situations, visual signatures that signal this idea |
| Traps | **Pitfall** | Common mistake + the correct move |
| Shortcut / insight | **Tip** | One compact heuristic |
| Prerequisites | **Link** | Pointer to another unit instead of re-explaining |
| Apply | **Worked example** | Question (+ marks/time) → method shown → model answer |
| Retrieve | **Practice** | 1–4 questions, graded Core / Applied / Stretch, each with marks or minutes; answers at end of output |
| Gaps | **Self-rating** | ☐ Had a look ☐ Nearly there ☐ Nailed it (docs only) |

A typical unit runs in bands: **what → how built → how used → test yourself.** Drop bands that have no job for this content.

---

## 3. Segmentation procedure

1. List the concepts in the topic; draw dependencies (A needed for B).
2. Merge concepts that are only meaningful together; split any that have separate recognition cues or separate artefacts.
3. Name each unit with a recallable noun phrase ("Bernoulli's equation", not "More on energy").
4. Order by dependency; add Links where a unit relies on another.
5. For multi-unit outputs, open with a 1-line **map** of units.

---

## 4. Content type → structure

| Content type | Core artefact | Typical structure |
|---|---|---|
| Procedure / algorithm | Steps + code/flow + **trace table** | steps → artefact → trace → complexity/limits |
| Quantitative law | Equation + **variable table** | equation → variables/units → **assumptions** → worked numeric example |
| Comparison | **Parallel table** | shared basis → differences table → "identify/choose X when…" |
| System / process | **Labelled diagram** | diagram → stage-by-stage annotations → what changes at each stage |
| Classification | Hub or tree | criterion → classes → distinguishing features |
| Definition-heavy | Term table | terms → contrast pairs (often confused) |
| Derivation (university level) | Numbered steps | start point → each step with its justification → result → when assumptions break |

---

## 5. Artefact & annotation rules

- Spatial/causal/flow ideas → diagram, not prose.
- Every annotation points at something specific (`← line 4`, `½ρv²`, "backward arrow").
- Annotations give rules/reasons ("must have exactly two outputs"), not descriptions ("this is a diamond").
- Numbers in examples must be realistic and checked — compute, don't estimate.
- Equations: give units; list assumptions explicitly.
- Define every symbol, abbreviation and unit at first use in the appropriate section; one symbol = one quantity across the doc; write every defining relation as an equation (never "X combines Y"); when switching form (total ↔ per area, amount ↔ rate), flag it, as well as mentioning assumptions.

## 6. Practice design

- Grade: **Core** (recall/define), **Applied** (use on a new case), **Stretch** (explain, extend, find limits).
- Tag each with marks or minutes, e.g. `[Applied · 3 marks]`.
- Worked examples show method; practice questions must not be copies of the worked example.
- Answers go in a final **Answers** section, concise, with working for Applied/Stretch.

## 7. Calibration

Match depth, notation and difficulty to the stated level (school / undergrad / interview / professional). If unknown, infer from the request; at university level include derivation and limits-of-validity slots.

---

## 8. Rendering by medium

**Chat (default)** — markdown:
- Unit: `## Title`; bands separated by `---`
- Subsections: `###` or bold lead-ins
- Callouts as blockquotes: `> 💡 **Tip:**`, `> ⚠️ **Pitfall:**`, `> 🔗 **See:** <unit>`, `> 🎯 **Use when:**`
- Comparisons: markdown tables
- Diagrams: an inline visual if the session offers one; otherwise a compact ASCII diagram in a code block with `←` annotations
- Code/equations in code blocks or inline code; annotate with trailing `# ←` comments or a list keyed to lines
- Practice tag: `**Now try this**` then numbered questions with `[Core · 1 mark]`
- Omit self-rating

**Doc (Docs artifact)** — same structure; one unit per H2; self-rating line under each unit title; callouts as blockquotes; tables native.

**HTML page** — real callout boxes (tip = yellow note, link = blue, worked example = shaded panel), SVG diagrams with pinned leader-line annotations, dashed dividers between bands, two-column layout for comparisons.

---

## 9. Workflow

1. Gather/verify facts (search if anything is current or uncertain).
2. Concept map → units (§3).
3. Pick structure per unit from §4; draft.
4. Run the self-check (§10); fix.
5. Deliver; one line offering a deeper unit or more practice only if useful.

## 10. Self-check rubric

- [ ] Every sentence does a §2 job
- [ ] Each unit recallable by its title
- [ ] Artefact near every abstract claim
- [ ] Annotations pinned + give reasons
- [ ] Recognition cues present where application matters
- [ ] Assumptions/limits stated for laws and models
- [ ] Practice graded, tagged, answers at end, numbers verified
- [ ] Repetition replaced by links
- [ ] Consistent formatting per element type

---

## 11. Examples (illustrative — vary structure to fit content)

### Example A — Quantitative law (chat markdown)

## Bernoulli's equation

**Bernoulli's equation** states that along a streamline in steady, incompressible, inviscid flow, pressure + kinetic + potential energy per unit volume is **constant**.

```
p + ½ρv² + ρgz = constant      (along a streamline)
│    │       └─ hydrostatic: ↑z ⇒ ↓p at same v
│    └─ dynamic pressure: ↑v ⇒ ↓p at same z
└─ static pressure (Pa) — use absolute OR gauge consistently
```

| Symbol | Meaning | Unit |
|---|---|---|
| p | static pressure | Pa |
| ρ | density | kg/m³ |
| v | flow speed | m/s |
| z | elevation | m |

**Assumptions — all must hold:** steady · incompressible · inviscid (no friction losses) · along one streamline · no pump/turbine work or heat transfer between points.

> 🎯 **Use when:** speed and pressure at two points · nozzle, venturi, pitot tube · jet leaving a tank.

> ⚠️ **Pitfall:** applying it across a pump/turbine or a long pipe with friction. Add work / head-loss terms (energy equation) instead.

---

### Worked example `[Applied · 3 marks]`
An open tank holds water 2.0 m deep. Find the exit speed from a small hole at the bottom.

- Point 1 (surface): p = p_atm, v₁ ≈ 0 (large tank), z₁ = 2.0 m
- Point 2 (jet): p = p_atm, z₂ = 0
- p terms cancel → v₂ = √(2gh) = √(2 × 9.81 × 2.0) = **6.26 m/s**

---

**Now try this**
1. State two assumptions of Bernoulli's equation. `[Core · 2 marks]`
2. Water flows in a horizontal pipe narrowing from 0.10 m to 0.05 m diameter; inlet speed 2.0 m/s. Find the outlet speed and the pressure drop. `[Applied · 4 marks]`
3. Explain why Bernoulli overpredicts the outlet speed of a long, narrow pipe draining a tank. `[Stretch · 2 marks]`

**Answers**
1. Any two: steady, incompressible, inviscid, along a streamline, no work/heat.
2. Continuity: v₂ = 2.0 × (0.10/0.05)² = 8.0 m/s. Δp = ½ρ(v₂² − v₁²) = ½ × 1000 × (64 − 4) = 30 kPa.
3. Viscous friction dissipates energy (head loss); the inviscid assumption fails, so real exit speed is lower.

---

### Example B — Comparison (chat markdown)

## PWR vs BWR

Both are **light-water reactors**: ordinary water is both **coolant** and **moderator**. They differ in **where the steam for the turbine is made**.

> 🔗 **See:** Moderation & neutron thermalisation

| | **PWR** (pressurised) | **BWR** (boiling) |
|---|---|---|
| Steam source | Steam generator, secondary loop | Boils in core, direct to turbine |
| Coolant loops | 2 (primary + secondary) | 1 (direct cycle) |
| Primary pressure | ~15.5 MPa — kept subcooled | ~7 MPa — boiling allowed |
| Pressuriser | **Yes** | No |
| Control rods | Top entry, gravity drop | Bottom entry, hydraulic |
| Power control | Rods + soluble boron | Rods + recirculation flow |
| Turbine | Non-radioactive steam | Radioactive steam (short-lived N-16) → shielded |

> 🎯 **Identify from a diagram:** steam generator or pressuriser present → **PWR**. Reactor vessel piped straight to turbine → **BWR**.

> 💡 **Tip:** PWR trades complexity (extra loop, high pressure) for a clean turbine hall. BWR trades a radioactive turbine for simplicity.

**Now try this**
1. State why a PWR needs a pressuriser. `[Core · 1 mark]`
2. Explain why BWR turbine halls need radiation shielding during operation but not long after shutdown. `[Applied · 2 marks]`

**Answers**
1. To hold primary pressure high enough that the coolant does not bulk-boil.
2. Steam carries N-16 (half-life ~7 s) from the core; it decays within minutes of shutdown.

---

### Example C — Procedure (chat markdown, abbreviated)

## Binary search

**Binary search** finds a target in a **sorted** list by halving the search interval each step. Worst case **O(log n)** comparisons.

```python
def binary_search(a, target):
    lo, hi = 0, len(a) - 1
    while lo <= hi:              # ← <= : a 1-item interval is still searched
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1         # ← +1 : mid already ruled out; omit → infinite loop
        else:
            hi = mid - 1
    return -1
```

**Trace** — a = [3, 8, 12, 17, 23, 31, 42], target = 23

| lo | hi | mid | a[mid] | action |
|---|---|---|---|---|
| 0 | 6 | 3 | 17 | 17 < 23 → lo = 4 |
| 4 | 6 | 5 | 31 | 31 > 23 → hi = 4 |
| 4 | 4 | 4 | 23 | found → return 4 |

> 🎯 **Use when:** data is **sorted** and you need repeated fast lookups.
> ⚠️ **Pitfall:** unsorted input gives wrong answers silently — sort first or use linear search.

**Now try this**
1. Maximum comparisons to search 1000 sorted items? `[Applied · 1 mark]` → **Answer:** ⌈log₂(1001)⌉ = 10.

---

### Example D — Segmenting a multi-unit doc

Request: "Revision doc on gas turbines / Brayton cycle". Map first, then one unit per idea:

**Map:** 1 Ideal Brayton cycle → 2 Component energy balances → 3 Efficiency & pressure ratio → 4 Real vs ideal → 5 Cycle improvements

| Unit | Content type | Core artefact |
|---|---|---|
| 1 Ideal Brayton cycle | System/process | T–s and p–v diagrams, 4 annotated processes |
| 2 Component energy balances | Quantitative | SFEE per component, variable table |
| 3 Efficiency & pressure ratio | Quantitative | η = 1 − 1/r_p^((γ−1)/γ) + worked numeric example |
| 4 Real vs ideal | Comparison | Table: isentropic vs actual; η_c, η_t definitions |
| 5 Improvements | Classification | Tree: regeneration / intercooling / reheat → effect + when it helps |

Units 3–5 link back to 1–2 instead of re-deriving.

---

### Anti-example — what NOT to produce

> "Bernoulli's equation is a really important principle in fluid mechanics, discovered by Daniel Bernoulli in the 18th century. Basically, it tells us that when fluid speeds up, its pressure goes down, which is why planes can fly! It's used in lots of applications and is super useful for engineers to understand."

Violations:
- History + hype — no job (§1.5)
- No equation, no artefact (§5)
- Assumptions missing → will be misapplied (§10)
- "why planes can fly" — oversimplified/misleading claim
- No recognition cues, no worked example, no practice
- Conversational filler ("really", "basically", "super")