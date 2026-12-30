# Inspection rubric 1.0

Read when planning or scoring an assessment. The dimensions, anchors and readiness policy are our synthesis, not a published validated instrument. They support repeatable discussion; they do not estimate user satisfaction or conformance.

## Shared anchors

| Rating | Meaning | Evidence expectation |
|---|---|---|
| 0 — Obstructed | A critical scoped goal is impossible, seriously misleading or causes severe unrecoverable loss for an affected user group. | A concrete reproduced failure or direct evidence; identify affected scope. |
| 1 — Fragile | Major difficulty, errors, inconsistent behavior or a substantial workaround undermines the goal. | Show the failure and task consequence, not only a preference. |
| 2 — Adequate | The goal is supported across the planned checks; remaining issues are bounded and minor. | Complete suitable evidence for the dimension's planned applicable checks. |
| 3 — Strong | The planned checks show clear, coherent support for the goal, including relevant alternatives and edge states, with no material weakness found. | Complete evidence plus an explanation of the strength. Do not require novelty, ornament, or research that was not in the review contract. |
| U — Unverified | Evidence is insufficient to make the rating. | Name the missing check/method. This is neither a zero nor a pass. |
| N/A | The dimension or check genuinely cannot apply to this scope. | Explain why; missing functionality that the task requires is a failure, not N/A. |

Ratings describe the weakest material finding in the dimension's declared scope; do not average many easy passes over a serious failure. A reproduced defect permits a provisional 0/1 even with incomplete coverage. Positive ratings 2/3 require completion of planned applicable checks. Report partial coverage alongside the provisional rating. Different affected user groups remain visible; a majority-user success does not erase exclusion of another supported group.

For example, 12/16 overall coverage can still support V=2 if every planned V check is observed; missing checks in other dimensions do not erase that evidence. V stays U if its own checks are incomplete, while a directly observed blocking accessibility defect can support provisional A=0.

## Eight dimensions

The probes below help define checks; they are not an exhaustive checklist or eight mandatory separate audits. Include the checks relevant to the declared scope and map evidence to them before assigning a rating.

| ID / dimension | Core question and useful probes | Suitable evidence and boundary |
|---|---|---|
| T — Goal and task flow | Can intended users find a workable route to the correct outcome? Start/end clarity; predictable actions; navigation, back/cancel/undo where relevant; necessary rather than arbitrary effort; complete critical journeys. | Runtime walkthroughs with success criteria; user studies when available. Count protective confirmation as intentional when appropriate. A working link alone does not establish task success. |
| C — Content and information structure | Can users find, understand and act on the information? Labels and terminology; grouping and navigation; instructions, units, dates and status meaning; useful empty/help content. | Real content in rendered screens, route structure and task walkthroughs. A reviewer can flag ambiguity; actual comprehension needs user evidence. |
| V — Visual hierarchy and system coherence | Does presentation direct attention and sustain reading? Priority and grouping; typography and legibility; spacing/alignment; semantic color; component/token consistency; fidelity to the approved identity. | Rendered screenshots at relevant widths/states plus incumbent design-system evidence. Dense expert UI is not inherently bad; visual novelty is not required. Contrast compliance is owned by A. |
| I — Interaction, feedback and recovery | Is system state clear and can mistakes be prevented or repaired? Loading/progress; selected/disabled/focus states; validation and useful errors; empty/offline/permission states when relevant; preservation of entered work. | Runtime state transitions and reproduced failures; a mockup cannot prove behavior. Primary-task outcome belongs to T, while the mechanism of feedback/recovery belongs here. |
| A — Accessibility | Can supported users perceive, operate and understand the scoped experience under the recorded baseline? Keyboard/focus; semantics and names; contrast; errors and status announcements; input alternatives; relevant assistive technology. | Criterion-specific runtime/manual/automated evidence under verification.md. Never infer a pass from screenshots, source labels or a clean scanner alone. An ordinal rating is not a conformance score. |
| R — Responsive and adaptive behavior | Is essential content and operation preserved across declared device/input settings? Narrow/wide layout; zoom and enlarged text; long/localized content; orientation and virtual keyboard where relevant. | Actual responsive/zoom/state checks; include surrounding page for exceptions such as wide data regions. Do not require a particular CSS strategy or breakpoints unrelated to the product. |
| P — Performance and stability | Does the interface deliver timely, stable feedback under declared conditions? Loading, interaction delay, layout shifts; relevant asset/runtime budgets; perception during slow or failed work. | Reproducible lab measurements and/or separately labeled field metrics. Source code hints and screenshots do not measure speed. New/local products may use a declared lab budget; field outcomes remain not measured. |
| H — Honesty and user control | Can people make informed choices? Truthful claims; clear costs/data consequences; legible material terms; real cancellation/decline paths; accurate chart scales and uncertainty. | Inspect copy and complete consequential journeys. Conversion or visual persuasion does not establish benefit. Flag demonstrated deceptive behavior; do not make unsupported legal allegations. |

Give each root issue one primary ID. Example: text clipping at zoom is R with an A criterion reference; record one defect and one severity. If it also prevents task completion, T can reference the consequence without adding a duplicate issue count. Ratings may acknowledge the shared effect; explain correlation if an index is requested.

## Context changes the task, not the quality floor

| Surface mode | Prioritize when defining checks | Useful user outcome evidence, if available |
|---|---|---|
| Operate: app, editor, admin, form | Correct completion, recoverability, status, predictable expert efficiency and consequential actions. | Unassisted correct completion, errors, time with failures reported, perceived ease. |
| Decide: marketing, pricing, commerce | Understanding the offer, comparison, clear terms, genuine choice and a coherent path to action. | Offer/terms comprehension, qualified action, correct comparison, cancellation success. |
| Read: article, documentation, help | Findability, reading structure, clear explanations and trustworthy references. | Correct answer found, comprehension, time to answer, confidence versus correctness. |
| Explore: data, gallery, portfolio | Meaningful exploration or inspection of the work; labels, context, navigation and appropriate interface prominence. | Interpretation accuracy, critical misreadings, finding/retrieving an item, task-specific satisfaction. |

A dashboard can be Operate when handling alerts and Explore when investigating trends. A portfolio can include a Decide inquiry flow. Do not impose dashboards' density on marketing or marketing's large empty areas on professional tools. Record deliberate exceptions to incumbent conventions and judge their effect against the goal.

## Coverage, confidence and optional aggregation

For each planned check, retain a stable ID and **observed / unverified / N/A**. Coverage is `observed / (observed + unverified)` after justified N/A exclusions. Show raw counts and reasons for exclusions. An observed failure counts as evidence covered, never as quality passed. Do not inflate coverage by adding trivial checks or removing failed/untested checks after review. When the plan changes, disclose the denominator change.

Describe evidence strength in words: directly reproduced, measured, reported by a supplied artifact, or inferred. Avoid invented probability/confidence percentages. A technical defect can be certain while its real-world frequency remains unknown. Human outcome measures need their own sample and uncertainty information.

Default to the eight-row profile. If the user explicitly requests a total:

- Call it a **local inspection index**, never an industry benchmark or validated UX score.
- Provide it only when all applicable dimensions have numeric ratings and all planned applicable checks are observed. Otherwise report the profile and explain that the total is withheld for incomplete evidence.
- Use equal dimension weights: `100 × sum(ratings) / (3 × number of applicable dimensions)`, rounded to a whole number. Show numerator/denominator and excluded dimensions. The transformation does not turn ordinal judgments into an interval scale.
- Show readiness, weaknesses and coverage beside it. A 90/100 index can still be Blocked. Do not add universal pass bands.
- If the project requires different weights, record its rationale before scoring, disclose the formula and show whether equal weighting would change the conclusion. Do not tune weights after seeing the result.
- Compare only matched scopes and methods. Do not rank unrelated products or claim a small numeric difference is meaningful without calibration.

## Research basis

Usability context: [ISO public abstract](https://www.iso.org/standard/63500.html), [NIST requirements](https://www.nist.gov/publications/common-industry-specification-usability-requirements). Inspection and severity: [NN/g evaluation method](https://www.nngroup.com/articles/how-to-conduct-a-heuristic-evaluation/), [severity](https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/). Metrics: [original HEART paper](https://research.google.com/pubs/archive/36299.pdf), [GOV.UK benchmarking](https://www.gov.uk/service-manual/measuring-success/usability-benchmarking-a-website-or-whole-service). Visual/context limits: [VisAWI original research](https://www.uni-muenster.de/OWMS/uploads/drafts_thielsch/pdf/moshagen_2010.pdf), [aesthetic-usability effect](https://www.nngroup.com/articles/aesthetic-usability-effect/). Aggregation cautions are adapted from the [OECD/JRC handbook](https://www.oecd.org/content/dam/oecd/en/publications/reports/2008/08/handbook-on-constructing-composite-indicators-methodology-and-user-guide_g1gh9301/9789264043466-en.pdf); it does not validate a UX index. Informed-choice concerns: [FTC staff report](https://www.ftc.gov/system/files/ftc_gov/pdf/P214800%20Dark%20Patterns%20Report%209.14.2022%20-%20FINAL.pdf).
