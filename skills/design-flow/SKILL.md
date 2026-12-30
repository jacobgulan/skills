---
name: design-flow
description: Run the complete guided design-to-build workflow when the user explicitly requests it, from open decisions through implementation and rendered QA. Ordinary UI changes use frontend-design-orchestrator.
---

> **Modified adaptation.** This file has been changed from the upstream `design-flow` skill in [julianoczkowski/designer-skills](https://github.com/julianoczkowski/designer-skills). The comparison reference is revision `c259656c76d9758d7ead46b0d2f125cbe84f8665`. Licensed under Apache 2.0, see [LICENSE](LICENSE).

This skill orchestrates the full designer workflow by running each skill in sequence. You are a guide walking the designer through each phase. Do not rush. Use phase confirmations for a requested interactive walkthrough; honor any existing instruction to continue autonomously. Reuse completed artifacts and skip settled decisions.

When `frontend-design-orchestrator` hands off here, this skill owns the sequence until the flow ends. Then return the artifact paths, open questions, and review evidence. A scorecard is a separate assessment through `ui-ux-scorecard`, run only when requested or required.

## Missing Phase Skills

Check which phase skills are installed before presenting the sequence. If one is missing, name it and the affected phase, then ask whether to skip the phase, stop, or wait for an install. In an autonomous run, skip a missing planning phase and report it. If `impeccable` or `design-review` is missing, leave that phase incomplete and say so. Do not improvise a replacement phase.

## Example prompts

- "Run the full design flow"
- "Walk me through the complete process for a new project"
- "Start from scratch and take me through everything"
- "Design flow for a dashboard app"

## The Sequence

```
1. Grill Me          → Clarify thinking
2. Design Brief      → Document intent
3. Info Architecture  → Define structure
4. Design Tokens     → Establish visual system
5. Brief to Tasks    → Plan the build
6. Impeccable        → Build it
7. Design Review     → Verify the rendered result
```

## Rules

1. **At the start**, tell the designer what the full sequence looks like (phases 1-7, including rendered review) and ask if they want to skip any phases. Common skip patterns:
   - Already have a clear idea → skip grill-me
   - Single component, not a full page → skip information-architecture
   - Existing project with tokens → skip design-tokens

2. **Before each phase**, announce which phase you are entering and what it will produce. Example: "Phase 2: Design Brief. I'll capture the approved direction and resolve any material gaps."

3. **During each phase**, read the corresponding SKILL.md file and follow its full instructions. Do not summarize or abbreviate the skill. Run it properly.

4. **After each phase**, summarize what was produced (the file name, the key decisions, any open questions) and pause only at unresolved decisions or when the user requested phase-by-phase confirmation.

5. **Between phases**, check if the output from the previous phase changes anything about the next phase. For example, if the brief names a philosophy, mention that the tokens phase will use it.

6. **The designer can stop at any point.** If they say "that's enough for now," summarize where they are in the sequence and what the next phase would be when they return.

## Phase Details

### Phase 1: Grill Me

Read the `grill-me` skill (grill-me/SKILL.md) and follow its instructions.
**Produces**: Shared understanding of the project. No file output.
**Transition**: "We've resolved the key decisions. Ready to capture this as a design brief?"

### Phase 2: Design Brief

Read the `design-brief` skill (design-brief/SKILL.md) and follow its instructions.
**Produces**: `.design/<feature-slug>/DESIGN_BRIEF.md`.
**Transition**: "The brief is saved. Next is information architecture, where we'll define the page structure and navigation. Skip this if you're building a single component. Continue?"

### Phase 3: Information Architecture

Read the `information-architecture` skill (information-architecture/SKILL.md) and follow its instructions.
**Produces**: `.design/<feature-slug>/INFORMATION_ARCHITECTURE.md`.
**Transition**: "IA is defined. Next we'll generate design tokens (colors, spacing, typography) based on the philosophy from the brief. Continue?"

### Phase 4: Design Tokens

Read the `design-tokens` skill (design-tokens/SKILL.md) and follow its instructions.
**Produces**: Token file (CSS variables, Tailwind config, or theme file depending on stack) covering the themes in the approved scope.
**Transition**: "Tokens are set. Next I'll break the brief into a task list so we can build in order. Continue?"

### Phase 5: Brief to Tasks

Read the `brief-to-tasks` skill (brief-to-tasks/SKILL.md) and follow its instructions.
**Produces**: `.design/<feature-slug>/TASKS.md`.
**Transition**: "Tasks are ready. Now we build. I'll start with the first task on the list. Continue?"

### Phase 6: Impeccable

Read `impeccable/SKILL.md` and its relevant implementation playbook. Use `designer-frontend-design`, when installed, only as a bounded reference for a chosen philosophy.
Work through the tasks from `TASKS.md` in order. Check off completed tasks and continue within the authorized scope; do not require per-task permission.
**Produces**: Built components and pages.
**Transition**: The implementation is ready for rendered review against the approved brief.

### Phase 7: Design Review

Complete rendered QA as part of the build workflow, reusing current captures and findings. A separately requested review may enter here directly.

The review requires built code to examine. If no components or pages have been built yet, do not run this phase. Instead, remind the designer: "Run `design-review` once you have something built. It will check the output against the brief."

Read `design-review/SKILL.md` and use available rendering tools. Fix material findings within the authorized scope in one batch, confirm affected checks once, and report any remaining verification gaps.

**Produces**: Review findings recorded as `design-review` directs (by default `.design/<feature-slug>/DESIGN_REVIEW.md` when a durable report is useful), referencing reused or newly captured evidence. Complete rendered QA requires current visual evidence of the rendered output, but there is no obligation to save screenshot files. Captures must be safe before they are taken and stay in ignored local task storage outside shared or synced destinations. Only necessary sanitized captures are retained at an authorized destination.
**Transition**: Report the completed review, affected fixes, evidence references, and any unresolved findings.

## Project Files Structure

Follow existing repository artifact conventions and reuse current files. Otherwise design flow artifacts are saved under `.design/<feature-slug>/` where `<feature-slug>` is a short, lowercase, hyphenated name derived from the feature being designed. This ensures multiple features can be designed independently without overwriting each other.

```
.design/
└── <feature-slug>/
    ├── DESIGN_BRIEF.md              ← Phase 2: Project intent, goals, aesthetic direction
    ├── INFORMATION_ARCHITECTURE.md  ← Phase 3: Navigation, page structure, user flows
    ├── DESIGN_TOKENS.*              ← Phase 4: Colors, spacing, typography, shadows (CSS/Tailwind/theme)
    ├── TASKS.md                     ← Phase 5: Ordered build checklist from the brief
    └── DESIGN_REVIEW.md             ← Phase 7: Prioritized critique against the brief
```

Review screenshots are not part of this structure by default. `design-review` reuses current evidence, keeps new captures in ignored local task storage outside shared or synced destinations, and retains only necessary sanitized captures at a destination that is authorized and follows project conventions. `DESIGN_REVIEW.md` stays traceable by identifying each piece of evidence: its retained path, its MagicPath component/revision and viewport/state, or the capture and build context of a temporary capture. Review only the viewports, states, and themes that the approved project requirements and the scoped change call for.

## If the Designer Returns Mid-Flow

Check the `.design/` folder for existing feature subfolders. If files from earlier phases exist (DESIGN_BRIEF.md, INFORMATION_ARCHITECTURE.md, TASKS.md) inside a feature folder, read them to understand where the designer left off. Ask which feature to resume if multiple folders exist. Resume from the next incomplete phase.
