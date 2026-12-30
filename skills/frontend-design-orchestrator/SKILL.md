---
name: frontend-design-orchestrator
description: Route material frontend changes and UI assessments to the smallest relevant planning, implementation, and rendered-review workflow. Preserve the existing design system and reuse current evidence.
---

# Frontend Design Orchestration

Act as a product-agnostic router and decision keeper. Do not restate or combine every downstream skill.

## Responsibility Boundary

- **Orchestrator:** select the smallest useful workflow, carry context between skills, and coordinate completion.
- **Project:** own product goals, audience, aesthetics, terminology, behavior, user journeys, and acceptance criteria in its existing artifacts.
- **Selected skills:** own the detailed planning, implementation, and review methods.

Follow each project's existing documentation conventions. Do not require a knowledge base or a new artifact structure, or promote one project's preferences or business rules into universal guidance.

## Authority and Exclusions

Apply guidance in this order:

1. User instructions
2. Applicable host and repository instructions, such as `AGENTS.md` or `CLAUDE.md`
3. Current approved intent and constraints in relevant project artifacts, such as `.design/`, `PRODUCT.md`, or `DESIGN.md`
4. Existing product evidence: brand, components, tokens, routes, content, and behavior
5. The selected skill

Distinguish current decisions from historical references. Existing behavior is evidence, not automatic approval of that behavior.

Preserve an established design system unless the user explicitly authorizes replacement.

Never load or invoke:

- `frontend-design`, which is intentionally excluded from this workflow
- `jezweb-design-review`, which declares `claude-code-only`

Use `impeccable` for visual implementation and `design-review` for rendered QA.

## Installed Companions

Skills are sibling folders, each with its own `SKILL.md`.

- **Core.** `frontend-design-orchestrator`, `impeccable`, `design-review`, and `ui-ux-scorecard`.
- **Full (default).** Core plus `design-brief`, `design-flow`, `design-tokens`, `information-architecture`, `brief-to-tasks`, `designer-frontend-design`, `grill-me`, `grilling`, and `ui-ux-pro-max`.
- **Host provided.** MagicPath and rendering tools come from the host and may be absent.

Confirm that a skill is available before routing to it. A core install is valid without the optional skills.

- **Named skill unavailable in an interactive request.** Stop before planning or proposing a substitute. Name the missing skill and ask one question, “Would you like to continue with core or wait for an install?” Wait for the answer. Do not assume permission to continue.
- **Other missing optional skills, including autonomous runs.** Reuse project evidence, resolve only material gaps under the interview rules below, and continue with core. Mention the missing skill once if it affects the result.
- **Core skill missing.** Name the blocked deliverable and continue independent work. Do not present other output as that skill's result.
- **Always.** Do not swap in an excluded or similarly named skill, install anything without authorization, or recreate a missing skill's full process.

## Route Before Loading

Resolve the target project, surface, and destination: local application, MagicPath canvas, or a MagicPath-to-code handoff. Preserve the requested destination; a generic UI request alone does not select MagicPath. Inspect the incumbent UI once and reuse existing briefs, routes, tokens, and components. Then select only the row needed for the next unresolved deliverable.

| Need | Skill | Guardrail |
|---|---|---|
| Stress-test unresolved design decisions | `grill-me` | Use only when choices remain genuinely open. |
| Capture durable intent and constraints | `design-brief` | Skip for a narrow change with adequate project context. |
| Define navigation, hierarchy, user flows, or structural diagrams | `information-architecture` | Extend existing routes and terminology. |
| Establish or fill gaps in tokens | `design-tokens` | Invoke only when tokens are missing or the user requests token work; extend, never replace, incumbent tokens. |
| Convert an approved brief into build slices | `brief-to-tasks` | Use only for work large enough to benefit from a persisted task plan. |
| Interpret an explicitly chosen named aesthetic philosophy | `designer-frontend-design` | Use as a bounded reference; do not make it the default builder or let it override the brief. |
| Answer a targeted UX, accessibility, chart, form, responsive, font, color, or stack question | `ui-ux-pro-max` | Run the narrowest relevant query/domain. Do not generate or persist a competing design system by default. |
| Shape, build, redesign, or refine visual UI | `impeccable` | Primary visual authority; load one primary playbook plus the parts it requires. The interview and context rules below override its own prompts, engine directives, and CLI routing. |
| Work in MagicPath or carry a MagicPath design into application code | Host-provided MagicPath skill | Use only when the user chooses MagicPath. Follow [MagicPath routing](references/magicpath-routing.md). MagicPath owns canvas operations and source retrieval; Impeccable supplies applicable design guidance and Design Review verifies rendered evidence. |
| Review a rendered result | `design-review` | Pass the applicable project criteria and available rendering tools; fix material findings and confirm once. |
| Produce a UI/UX scorecard, assess scoped readiness, or compare a redesign | `ui-ux-scorecard` | Reuse current review evidence; keep ratings, coverage, blockers and measured outcomes separate. Do not automatically run Impeccable critique/audit or infer conformance from a score. |
| Run every Designer Skills phase interactively | `design-flow` | Use only when the user explicitly asks for the full guided flow. Do not also invoke its child skills separately. |

## Interviews and Visual Choice

Apply across every routed skill; user and project constraints outrank any skill's prompts.

- **Context suffices.** Equivalent project documentation or a precise request is enough. A missing file (`PRODUCT.md`, `DESIGN.md`, a brief, config) never mandates an interview, a setup step, or a new artifact.
- **Adaptive interviews.** Ask nothing for fixes, narrow work, or settled work. Otherwise ask only about material gaps: group two or three related questions (one if there is one gap), wait, and never repeat a question across skills. New products and major redesigns get discovery by default when genuinely open. Honor an explicitly requested interview or exploration.
- **Delegated or autonomous decisions.** Choose, record the assumptions, and continue without blocking on interviews, saved preferences, preview servers, or pickers. Delegation does not approve destructive writes or replacing an approved system.
- **Visual alternatives.** Genuinely open new products and major redesigns get visual alternatives through the building skill's native selection flow (options, re-rolls, steering, the user's choice). Skip them for fixed or approved designs, narrow work, and delegated selections unless the user asks to see alternatives. A fixed brand is not a fixed layout.

## Context Budget

- Load one planning skill at a time. Finish its decision or artifact before routing again.
- Do not invoke a skill to reconfirm facts already established by the project or approved artifacts.
- Do not load `design-flow` for ordinary implementation work.
- Do not load both aesthetic skills by default. Use `designer-frontend-design` only to interpret a named philosophy; use `impeccable` to implement.
- Query `ui-ux-pro-max` only for a specific gap, then retain the relevant answer rather than its full result set.
- Reuse unchanged artifacts instead of re-interviewing, rescanning, or regenerating them.
- Carry a compact handoff: target, outcome, applicable project constraints and acceptance criteria, relevant artifact references, open questions, available tools, and evidence. Keep this in working context unless a persisted record adds value.
- Share applicable verification evidence across skills. Reuse it only while it still describes the implementation under review; older captures do not verify later changes.
- Carry capture constraints in the handoff: safe test data, excluded sensitive surfaces, permitted capture scope, and retention destination. Visual QA applies to the changed product UI; ordinary GitHub, CI, or deployment status does not need screenshot evidence. Follow applicable screenshot and sensitive-output instructions before any capture, including captures a tool produces automatically: safe synthetic or sanitized surfaces only, the smallest necessary scope and never the full desktop, temporary files in ignored local storage outside shared or synced areas, and only necessary, authorized, sanitized evidence retained.
- In a coordinated workflow, `design-review` owns one scoped rendered QA pass; the building skill does not add a second finish reviewer.
- For a scorecard, carry the build/scope, intended users and goals, planned checks, current evidence and unresolved findings. Keep the rubric in `ui-ux-scorecard`; do not duplicate it here or convert scores from other methods.
- Read [references/diagram-protocol.md](references/diagram-protocol.md) only when a diagram will materially clarify structure, flow, state, or ownership.

## Scope Paths

### Small Change

Inspect the nearby pattern, use `impeccable` only if visual judgment is needed, implement, and perform proportionate rendered verification. Do not create a brief or task plan.

Skip a scorecard unless requested or the change affects a consequential user journey enough to need a structured readiness decision.

### Significant Existing-Product Feature

Inspect incumbent patterns, use at most the relevant planning skill, use targeted UI/UX Pro Max guidance only for a real gap, implement with Impeccable, render, and run Design Review. Use `ui-ux-scorecard` to summarize that evidence for a substantial user journey; collect only missing relevant checks. Fix material findings in the authorized scope and confirm affected checks once.

### New Product or Major Redesign

Create only the missing artifacts in this order, with discovery and visual alternatives per Interviews and Visual Choice:

1. Brief
2. Information architecture and diagrams when structure is non-trivial
3. Tokens only when no adequate system exists
4. Tasks only when a persisted build plan adds value
5. Visual implementation with Impeccable
6. Rendered Design Review and an evidence-backed `ui-ux-scorecard`, sharing captures and findings
7. Material fixes and one confirmation pass of affected checks, with residual issues recorded

### Assessment Only

For scorecard, grading, readiness or before/after requests, route directly to `ui-ux-scorecard`. Reuse existing rendered QA when current; use `design-review` for missing visual QA. Do not start planning or implementation skills unless the requested assessment needs them. Review-only authorization does not imply changing the product.

For explicitly requested Impeccable critique/audit, keep that method's own scores and workflow. Add the shared scorecard only when requested or needed for the broader scoped readiness decision; never average unlike scores together.

## Diagram Gate

Use a diagram when relationships are harder to verify in prose: navigation hierarchy, a branching user flow, UI state transitions, component ownership, or a multi-system interaction.

Let `information-architecture` establish the structural truth first when routes, navigation, or user journeys are involved. If it is not installed, work from existing routes and confirmed decisions. Use a wireframe or rendered screenshot for screen geometry; do not force Mermaid to represent visual layout.

## Completion

Complete meaningful frontend work only after it:

- Preserves or intentionally changes the approved design system
- Reuses existing components and tokens where practical
- Meets applicable project acceptance criteria and covers relevant states, responsive behavior, and accessibility
- Keeps diagrams consistent with the brief and implementation
- Has been rendered and reviewed
- Has material findings corrected or explicitly documented
- When a scorecard applies, reports its scope, evidence gaps and readiness honestly; a high rating never overrides a blocker or an unverified required check
