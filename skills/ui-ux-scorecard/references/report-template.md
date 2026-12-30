# Scorecard reporting template

Read at delivery. Adapt to the project's existing review artifact; omit empty boilerplate rather than force a large report for a narrow target. Keep the profile, scope, coverage and readiness visible together.

```markdown
## UI/UX scorecard — [surface]

Disposition: [Blocked / Incomplete / Needs work / Ready for scoped handoff]
Rubric: 1.0 · Method: expert inspection · Reviewed: [date]
Target/build: [identifier and route] · Mode: [mode]
Users and goal: [who needs to achieve what]
Scope: [journeys, states, devices, accessibility baseline]
Context/acceptance: [project references and explicit assumptions]

[Most consequential finding and practical implication.]

| Dimension | Rating /3 or U or N/A | Evidence/check IDs | Reason and consequence |
|---|---|---|---|
| T Goal and task flow | | | |
| C Content and structure | | | |
| V Visual hierarchy and system coherence | | | |
| I Interaction, feedback and recovery | | | |
| A Accessibility | | | |
| R Responsive and adaptive behavior | | | |
| P Performance and stability | | | |
| H Honesty and user control | | | |

Coverage: [observed / applicable planned checks], [N/A exclusions with reasons].
Acceptance trace: [each explicit in-scope requirement with its check ID or named gap].
Observed failures: [check IDs, or none].
Unverified: [missing checks/methods and how to resolve them].
An observed failure counts toward coverage, not toward quality passed.

| Readiness check | Met / failed / unverified / N/A | Evidence and limitation |
|---|---|---|
| Critical goal | | |
| Accessibility baseline | | |
| Informed control | | |
| Project acceptance | | |

### Prioritized findings

| ID / priority | Observation and affected user/task | Evidence | Fix and verification |
|---|---|---|---|
| [one root issue] | [impact; recurrence; prevalence if known] | [artifact/steps/criterion] | [concrete action and recheck] |

### What to preserve

[Evidence-backed strengths and deliberate design choices.]

### Measured user outcomes

[Not measured, or actual results with task definitions, method, sample,
period and uncertainty. Keep separate from inspection scores.]

### Comparison and remaining work

[If comparing: same scope/method? resolved findings, new issues, changed
denominators, affected checks reverified. List residual issues honestly.]
```

Retain a compact check/evidence register when it is not already in the review:

| Check ID | Dimension | Task/state/environment | Expected behavior | Method/evidence | Observed / unverified / N/A |
|---|---|---|---|---|---|

Use existing screenshot paths and logs, including capture/build context. Do not create duplicate screenshots solely to fit this template. If a local inspection index was explicitly requested and evidence qualifies, show its formula and denominator next to the profile; otherwise omit a total.
