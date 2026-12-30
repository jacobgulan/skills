---
name: ui-ux-scorecard
description: Produce an evidence-backed UI/UX scorecard or scoped readiness assessment, reusing current rendered QA. Use for requested scoring or substantial journey assessments, not routine visual edits or accessibility certification.
---

# UI/UX Scorecard

Turn observed design and interaction evidence into an actionable quality profile. Preserve the project's users, goals, design system and approved trade-offs. The rubric is a local decision aid, version **1.0**, not a validated measure of overall user experience.

## Fit within the design workflow

- `frontend-design-orchestrator` selects scope and coordinates completion.
- `impeccable` owns visual implementation and its requested critique/audit methods.
- `design-review` owns rendered QA. Reuse its current screenshots and findings.
- This skill owns rating anchors, evidence coverage, readiness checks and the scorecard report. Do not automatically invoke the other skills or convert their numeric totals into this rubric.
- When `ui-ux-pro-max` is installed, use targeted queries only to resolve an actual UX question. It is optional and its absence is not an evidence gap. Preserve incumbent patterns rather than generate a competing design system.

## Set the evaluation contract

Identify the target/build, user groups, intended outcome, critical journey, surface mode, devices and relevant states. Reuse the brief, acceptance criteria, PRODUCT.md, DESIGN.md or equivalent project evidence. Missing a particular filename does not require an interview. State reasonable assumptions; ask only when a missing decision materially changes the review.

Choose the mode by the surface: **Operate** (complete work), **Decide** (make an informed choice, including marketing), **Read** (understand/find information), or **Explore** (inspect data or creative work). Mixed products can have different modes by journey. These are context cues, not competing design systems or automatic weights. See [rubric.md](references/rubric.md) for the dimensions, anchors and contextual probes.

Before scoring, list the planned checks with stable IDs, dimension, journey/state/environment, expected behavior and evidence method. Trace every explicit in-scope acceptance requirement to a stable check ID or to a named gap, and count both in the denominator. Give a required clause its own check whenever a bundled check would hide its missing evidence. Keep this proportional to the change. Cover critical journeys and relevant failure states, and record omissions. A representative sample is not the entire product. Record the accessibility baseline; absent a project requirement, use WCAG 2.2 AA as this skill's web review baseline, explicitly a local default rather than a legal determination.

## Reuse and collect evidence

Accept existing evidence only if it identifies the implementation under review and still describes it. Record artifact paths, build/version or capture time, route/state, environment and method. Reuse unchanged evidence across skills; after fixes refresh only affected checks and plausible regressions.

Collect the missing evidence with available browser, runtime, code and measurement tools. A screenshot supports visual observations; it cannot establish keyboard behavior, assistive-technology output, task completion, loading performance or user satisfaction. A source inspection can establish token usage but not that a font rendered correctly. For method boundaries and precise accessibility/performance checks, read [verification.md](references/verification.md).

Mark a planned check **observed**, **unverified**, or **N/A with rationale**. Observed means inspected with a suitable method, including observed failures. Do not substitute a weaker method and mark the original check complete. If tools are unavailable, deliver a visibly partial scorecard and name the missing verification; do not invent evidence or silently omit the check.

## Rate the evidence

Use the eight dimensions and shared **0–3** anchors in [rubric.md](references/rubric.md). Keep every dimension visible, including Unverified or N/A rows. Record the evidence, consequence and reason for each rating. Adjudicate inherited findings against project intent, the recorded baseline and exact criterion exceptions before assigning severity or readiness; generic checklist preferences are not automatically requirements. Give a root defect one primary dimension and severity; cross-reference genuine consequences elsewhere without multiplying the defect count.

Keep four things separate:

1. **Inspection profile:** ordinal ratings, with no implied equal distance between points.
2. **Coverage:** observed applicable planned checks / all applicable planned checks, plus exclusions. This measures the declared review plan, not the proportion of all possible defects found. Named gaps stay in the denominator as unverified. Report passing checks separately from coverage so every observed failure counts as covered and stays visible as a failure.
3. **Readiness and severity:** use the rules below; a favorable rating never cancels a blocker.
4. **User outcomes:** only measured evidence, with method, sample and period. Otherwise say not measured. Agent walkthroughs and invented personas are not user research.

The dimension profile is the default scorecard. Add an overall index only if requested; use the explicit restrictions in the rubric. Do not equate this scale with Impeccable /40 or /20, SUS, VisAWI, Lighthouse, WCAG conformance or a probability of user success.

## Scoped readiness

Evaluate these checks as **met / failed / unverified / N/A with rationale**:

- **Critical goal:** the intended task can be completed correctly in the declared environments; no destructive or unrecoverable failure.
- **Accessibility baseline:** no verified violation of an applicable required criterion, and all planned accessibility checks have suitable evidence. The result is limited to those checks; a small sample does not establish conformance.
- **Informed control:** material terms, consequences and choices are understandable; no confirmed deceptive or coercive interaction within scope.
- **Project acceptance:** explicit acceptance criteria and required budgets are satisfied. Each explicit in-scope clause needs its own traced evidence. Any observed failure of a required clause fails this check and makes the disposition Blocked, even when other clauses are unverified. Record those concurrent gaps too. Only when no required clause failed does an unverified required clause leave this check unverified and preclude Ready. N/A is allowed only when none exist, with that fact stated.

Do not declare critical-goal, accessibility or informed-control checks N/A merely because the page is simple or evidence is missing. For a deliberately visual-only review, mark unevaluated checks unverified and label the result partial.

Disposition, in this order:

1. **Blocked:** a required readiness check failed or an open P0 exists. State what blocks and any concurrent evidence gaps.
2. **Incomplete:** a required check or planned applicable inspection remains unverified. State known issues too.
3. **Needs work:** evidence is complete, but an open P1 or dimension rated 0/1 remains.
4. **Ready for scoped handoff:** checks are met, planned evidence is complete, no P0/P1 remains, and applicable dimensions are at least 2. List remaining minor improvements. This is neither deployment authorization nor whole-product certification.

Use project severity labels when defined. Otherwise: **P0** prevents a critical task or causes severe unrecoverable harm; **P1** causes major difficulty or violates a required acceptance criterion; **P2** is bounded friction with a workable path; **P3** is polish. Record impact, recurrence and affected users; prevalence stays unknown without appropriate data. WCAG levels are not severity levels. A verified required WCAG failure keeps its readiness check failed regardless of its issue-priority label.

## Deliver and compare

Use [report-template.md](references/report-template.md). Lead with disposition, scope and the most consequential finding; show the dimension table and coverage. Link findings to evidence and a concrete fix/recheck. Preserve unresolved disagreements or assumptions.

Prefer a scorecard section in the existing design review. Create a separate `UI_UX_SCORECARD.md` only when a durable standalone record is useful or requested; follow the repository's artifact conventions. Do not require a new folder hierarchy.

Review-only requests produce findings. When already implementing authorized changes under the orchestrator, fix material findings in one batch and confirm affected checks once. Record remaining issues rather than start an endless polish cycle.

For before/after comparisons, retain the same rubric version, target users, tasks, checks, environments and applicability; disclose changes and avoid claiming improvement from a smaller denominator. Compare findings resolved and measured outcomes separately from ratings. If calibration or an independent assessment is warranted and delegation is authorized, give reviewers raw evidence without prior scores, preserve disagreements, then adjudicate against the anchors. Same-model agreement does not validate the rubric.
