---
name: brief-to-tasks
description: Convert a UI design brief into an ordered checklist of independently buildable vertical slices. Use for design implementation planning, not generic task management.
---

> **Modified adaptation.** This file has been changed from the upstream `brief-to-tasks` skill in [julianoczkowski/designer-skills](https://github.com/julianoczkowski/designer-skills). The comparison reference is revision `c259656c76d9758d7ead46b0d2f125cbe84f8665`. Licensed under Apache 2.0, see [LICENSE](LICENSE).

This skill turns a design brief into an ordered, buildable task list. Each task is a vertical slice: a piece of UI that can be built, reviewed, and verified on its own.

## Example prompts

- "Break the brief into tasks"
- "What should I build first?"
- "Create a task list from the design brief"
- "Plan the build order for this feature"

## Process

1. Read the design brief. Look for `.design/*/DESIGN_BRIEF.md`. Resolve the active brief from the requested target or orchestrator handoff, never modification time. Reuse equivalent project artifacts; ask only if unresolved ambiguity materially changes the work. Also check for `INFORMATION_ARCHITECTURE.md` and a tokens file in the same subfolder. If none exist, use the request and project context, and ask what is being built only if that remains unclear.

2. Explore the existing codebase to understand what is already built. Scan specifically for:
   - **Component directories**: `components/`, `ui/`, `shared/` and inspect those relevant to the requested feature
   - **Existing pages/views**: what is already built that this feature must coexist with
   - **Token/theme files**: `tokens.css`, `globals.css`, Tailwind config, theme providers
   - **File naming conventions**: kebab-case, PascalCase, how files are organized (by feature, by type)
   - **Test files**: if tests exist alongside components, new tasks should include test expectations
   - **Package.json dependencies**: what UI libraries, animation libraries, and icon sets are already installed
   - Classify each relevant component as: will be reused as-is, needs modification, or does not exist yet. Only components that need modification or creation get their own tasks.

3. Break the work into vertical slices. Each task should:
   - Be independently buildable (no task should block another unless noted).
   - Include structure, styling, and interaction in a single task (not "build HTML" then "add CSS" then "add JS" as separate tasks).
   - Be verifiable: you can look at the result and confirm it matches the brief.
   - Be small enough to complete in a single session.

4. Order tasks by:
   - **Dependencies first**: foundational elements (tokens, layout shells, shared components) before page-specific work.
   - **Visual priority**: the most prominent UI element early, so the user can validate the aesthetic direction before investing in details.
   - **Risk first**: the hardest or most uncertain piece early, so problems surface before everything else is built around them.

5. Follow existing task-plan conventions; otherwise save `TASKS.md` beside the active design brief.

## Task List Template

```markdown
# Build Tasks: [Feature/Page Name]

Generated from: .design/<feature-slug>/DESIGN_BRIEF.md
Date: [date]

## Foundation
- [ ] **[Task name]**: [One sentence describing what to build and what "done" looks like]. _Reuses: [existing components/tokens if any]._
- [ ] **[Task name]**: [Description]. _New component._

## Core UI
- [ ] **[Task name]**: [Description]. _Depends on: [task name if any]._
- [ ] **[Task name]**: [Description].

## Interactions & States
- [ ] **[Task name]**: [Description]. Covers: [list of states, e.g., hover, loading, error, empty].
- [ ] **[Task name]**: [Description].

## Responsive & Polish
- [ ] **[Task name]**: [Description]. Breakpoints: [which ones].
- [ ] **[Task name]**: Accessibility pass. [Specific checks from the brief].

## Review
- [ ] **Design review**: Run `design-review` against the brief.
```

## Rules

- Every task must reference whether it reuses, modifies, or creates components.
- Never create a task that is only "set up the project" or "create the file structure." Those are not vertical slices.
- If the brief specifies an aesthetic philosophy, note it in the first build task so the visual direction is established immediately.
- Group related tasks but do not nest them more than one level deep. Flat lists are easier to work through.
