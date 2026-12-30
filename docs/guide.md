# Workflow guide

Start frontend work with `frontend-design-orchestrator`. It inspects the current interface once, finds the next unresolved step and loads only the skill for that step.

## Add the routing snippet

Add this block to the instructions your agent already reads.

| Host | Where to put it |
|---|---|
| Codex | `AGENTS.md` |
| Claude Code | `CLAUDE.md`, or `AGENTS.md` imported with `@AGENTS.md` |
| Antigravity and Antigravity CLI | Your host rules |

If a project already has frontend rules, merge the two and remove contradictions.

```markdown
## Frontend work

- Use `frontend-design-orchestrator` for material frontend changes and UI assessments.
- Load only the skill needed for the next unresolved step.
- Preserve the existing design system unless the user authorizes a replacement.
- Reuse current briefs, tokens, components and review evidence.
- Never load `frontend-design` or `jezweb-design-review`.
- Use `design-flow` only when the user asks for the full guided process.
- Use MagicPath only when the user requests it or supplies MagicPath work.
- If an optional skill is missing, reuse project evidence, resolve only material gaps and continue with core. Mention it once if it affects the result.
- If the user asked for a missing optional skill by name, say it is unavailable and offer to continue with core or wait for an install. In an autonomous run, continue where possible and report the gap.
- If a core skill or required tool is missing, name the blocked step, pause only that step and continue independent work.
- Never claim that a missing build or review step was completed.
- Without current visual evidence, report rendered review as incomplete.
```

## Route map

```mermaid
flowchart TB
    accTitle: Frontend request routes
    accDescr: The orchestrator sends small changes, features and new products, assessments, and explicit guided requests down separate paths. Build work ends in a rendered review and assessments end in a scorecard.
    request["Frontend request"] --> router["frontend-design-orchestrator"]
    router -->|"Small change"| small["Edit using the nearby pattern"]
    small --> check["Check the render"]
    router -->|"Feature, new product or redesign"| plan["Fill planning gaps only"]
    plan --> build["Build with impeccable"]
    build --> review["design-review"]
    review -->|"Substantial journey"| score["ui-ux-scorecard"]
    router -->|"Assessment only"| score
    router -->|"Full process requested"| flow["design-flow"]
```

The same routes in text

- **Small change.** Edit using the nearby pattern, with `impeccable` only if visual judgment is needed. Check the render.
- **Feature, new product or redesign.** Fill planning gaps, build with `impeccable` and run `design-review`. Score a substantial journey.
- **Assessment only.** Use `ui-ux-scorecard`. Add `design-review` only if visual evidence is missing or outdated.
- **Full process requested.** Run `design-flow`, which manages its own phases.

### Skills for specific gaps

| Need | Skill | Use it when |
|---|---|---|
| Test open decisions | `grill-me`, which requires `grilling` | Important choices are still open |
| Record intent | `design-brief` | The project lacks adequate context |
| Define structure | `information-architecture` | Navigation, hierarchy or flows need a decision |
| Fill token gaps | `design-tokens` | Tokens are missing or you ask for token work |
| Plan a large build | `brief-to-tasks` | An approved brief needs a saved task plan |
| Interpret a named style | `designer-frontend-design` | You or the brief chose that style |
| Answer one UX or stack question | `ui-ux-pro-max` | Project evidence does not answer it |

[routes.json](routes.json) holds the exact names, conditions and fallbacks for tools.

## Prompts to copy

**Small fix**

> Use frontend-design-orchestrator to fix the wrapping in the order filters. Follow the existing pattern and check it at mobile width.

**Feature in an existing product**

> Use frontend-design-orchestrator to add bulk editing to orders. Reuse our components and tokens. Ask only about decisions that would change the result.

**New product**

> Use frontend-design-orchestrator to design and build a customer portal. Create only the planning files we lack and show me visual options before you build.

**Focused interview**

> Use grill-me to test the permissions model in this brief. Stay on permissions.

**Readiness check**

> Use ui-ux-scorecard to assess whether checkout is ready. Reuse the current review and list missing evidence. Do not change the product.

**MagicPath handoff**

> Use frontend-design-orchestrator to bring this MagicPath revision into the app. Keep this revision, reuse our components and review the rendered app.

**Full guided process**

> Run design-flow for the new dashboard. Skip phases we have already settled.

## Keep your design system

Existing brand, tokens, components, routes and terminology are the starting point. Planning skills extend them. A request to redesign a screen does not by itself approve a new visual system, so say so clearly if you want one.

`impeccable` leads visual implementation. `designer-frontend-design` only explains a style you have chosen.

## Avoid duplicate work

- Use current project documents instead of asking for another brief.
- Settle a question once and pass the answer to the next skill.
- Share one set of captures between `design-review` and `ui-ux-scorecard`.
- Fix material findings together, then recheck the affected areas once.
- Take new captures after a change, because older ones do not verify it.
- When `design-flow` is running, do not also call its phases separately.

## Use the full guided process

`design-flow` runs only on explicit request. You can skip settled phases.

```mermaid
flowchart LR
    accTitle: Guided design sequence
    accDescr: Seven phases run in order, from grill-me through design-brief, information-architecture, design-tokens, brief-to-tasks and impeccable to design-review.
    p1["1. grill-me"] --> p2["2. design-brief"]
    p2 --> p3["3. information-architecture"]
    p3 --> p4["4. design-tokens"]
    p4 --> p5["5. brief-to-tasks"]
    p5 --> p6["6. impeccable"]
    p6 --> p7["7. design-review"]
```

If a phase skill is missing, the agent names it and asks whether to skip the phase, stop or wait for an install. An autonomous run skips a missing planning phase and reports it. If `impeccable` or `design-review` is missing, that phase stays incomplete.

In text, the order is `grill-me`, `design-brief`, `information-architecture`, `design-tokens`, `brief-to-tasks`, `impeccable`, then `design-review`. The first phase also uses `grilling`.

## Use diagrams when they help

Ask for a diagram when navigation, branching, state changes or ownership are hard to follow in prose. Mermaid works well for these. Use a wireframe or screenshot for screen layout. MagicPath diagrams use native canvas shapes and connectors.

Keep one current copy, normally with the information architecture. Skip the diagram when a sentence or short table is enough.

## Turn on optional tools

MagicPath and rendering tools come from your host, not this package. Enable them there and confirm that the agent can see them. Installing these skills does not activate a plugin, and an installed plugin may still be disabled.

An ordinary UI request stays in your codebase. MagicPath is used when you ask for it or supply MagicPath work.

## When something is missing

A missing optional skill does not stop the work. The agent reuses project evidence, resolves only important gaps and continues with core.

If you asked for that skill by name, the agent says it is unavailable and offers to continue with core or wait for an install. An autonomous run continues where possible and reports the gap.

| Missing optional skill | How work continues |
|---|---|
| `grill-me` or `grilling` | Ask only about important decisions that are still open. |
| `design-brief` | Use the request and project documents as the brief. |
| `information-architecture` | Work from existing routes and confirmed decisions. |
| `design-tokens` | Reuse current tokens and styles. |
| `brief-to-tasks` | Use the existing plan or keep a short working plan. |
| `designer-frontend-design` | Follow the approved brief and ask about traits only if they are unclear. |
| `ui-ux-pro-max` | Use project evidence and note a question that remains open. |
| `design-flow` | Offer the normal router workflow. |

A missing core skill or host tool pauses only the step that needs it. Independent work continues.

| Missing core skill or tool | What pauses |
|---|---|
| `impeccable` | Visual design work. Fixes that follow an existing pattern continue. |
| `design-review` or rendering tools | Rendered review, which is reported as incomplete. |
| `ui-ux-scorecard` | The score. Evidence can still be reported without one. |
| MagicPath | Canvas work. Ask for access or an export. |

An agent should not use an excluded or similarly named skill as a substitute, install one without permission or present other work as the missing skill's result.
