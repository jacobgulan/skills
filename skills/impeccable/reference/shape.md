<!-- Modified from pbakaus/impeccable 4.13.16 (Apache-2.0). See PROVENANCE.md for the changes. -->

# Shape

Discover what should be made and how it should work, then return a confirmed design brief without code.

## Phase 1: Discovery

Do not write code or choose visual direction yet. Read the project and its approved artifacts first (briefs, product and design docs or their equivalents, incumbent code and tokens) and treat what they settle as settled. When the app cannot run, inspect committed visual-regression goldens or screenshot fixtures against current code/tokens before planning.

### Cadence

SKILL.md's Local policy governs; in short:

- **Fix, narrow, or settled work:** no questions. Go to Phase 3 with a compact brief and stated assumptions.
- **Material gaps only:** ask about what the request, project, and artifacts leave open and would change the result. Group two or three related questions (one if there is a single gap), use the structured question tool when available (otherwise ask in chat), then wait. Add a second round only when the answers expose a new material gap.
- **New product or major redesign, genuinely open:** discovery is the default; a sparse prompt gets at least one answer round, a precise one may need only a compact confirmation.
- **Delegated or autonomous:** choose the likely reading, record the assumptions in the brief, and do not block.
- **Explicitly requested interview or exploration:** run it in full, both rounds if useful.
- Never dump a questionnaire, repeat settled or already-asked questions, or turn obvious facts into menus. Assert the likely reading and invite correction.

### Round 1: purpose, people, and outcome

Choose only the unanswered questions that most change the result:

- What is this surface or feature for, and what problem must it solve?
- Who specifically reaches it, in what situation and state of mind?
- What is the primary thing they must understand or do? What would success look like?
- What is uniquely true here that a neighboring product or generic template could not claim?

### Round 2: material, behavior, and boundaries

Run only for material unresolved decisions:

- What real content, evidence, data, and assets must the experience carry? What are realistic minimum, typical, and maximum ranges?
- Which states and transitions matter: first-run, empty, loading, error, success, permissions, overflow, or expert use?
- What is the intended fidelity, breadth, and interactivity: exploration, production-ready screen, full flow, or broader surface?
- What must remain untouched? What would make the result feel wrong even if it looked polished?
- Which platform, framework, performance, accessibility, localization, or delivery constraints are binding?

Never ask for CSS values or canned aesthetic lanes. New-work owns visual-world and concept choices.

## Phase 2: Resolve the design direction

For new surfaces, brand expansion, or replacement, follow [new-work.md](new-work.md) through visual authority, any world workshop, and concept choice; it owns selection details and eligibility, including the native option boards, sketches or comps, re-rolls, steer, and the user's choice. Reuse discovery without re-asking it, then return before its contract, persistence, or implementation. Inside an established world, use its concept process only when composition or interaction remains materially open; a fixed brand does not by itself fix the layout. Fixed or approved designs, narrow work, `skip-layouts`, and delegated selections skip the alternatives (decide, and record why) unless the user asks to see them.

## Phase 3: Write the brief

Write the smallest useful brief:

1. **Job and audience:** who arrives, their context, need, and visitor mode.
2. **Outcome and proof:** primary task/action, success, real evidence, and product-specific truth.
3. **Selected direction:** visual authority, structural/interaction thesis, sequence, focal moment, and implementation consequence.
4. **Scope and boundaries:** fidelity, breadth, interactivity, named target, what remains untouched, and explicit anti-goals.
5. **States and ranges:** realistic content/data ranges and material states.
6. **Interaction and layout:** hierarchy, topology, responsiveness, affordances, feedback, and transitions; intent, not CSS.
7. **Constraints and open decisions:** platform, delivery, accessibility, localization, reusable components, and choices a builder must not invent.

Use three to five bullets when the task is settled; use the full structure only for ambiguous, multi-screen, or standalone planning. Do not restate the conversation.

## Confirm and stop

Return the brief in the reply, or in the project's existing brief artifact when one is maintained or the user asks; do not create a new document just to hold it. Present it for explicit confirmation or one correction round, then stop: shape never writes code or a direction contract.

When the decisions were delegated, the run is autonomous, or no human or structured answer mechanism exists, mark assumptions plainly and return the brief without waiting for confirmation; a workflow that invoked shape as a step continues from it.
