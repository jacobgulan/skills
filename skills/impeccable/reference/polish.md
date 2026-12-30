<!-- Modified from pbakaus/impeccable 4.13.16 (Apache-2.0). See PROVENANCE.md for the changes. -->

> **Additional context needed**: quality bar and shipping constraints.

Polish is refinement, never concealed redesign. Preserve the incumbent visual world, content, behavior, and everything outside scope. If the concept itself is wrong, say so and recommend redesign or `bolder` instead of smuggling in a replacement.

A detector result is defect evidence, not proof of quality. Inspect the rendered experience and real interaction path.

Run one polish pass per requested scope. In the coordinated frontend workflow Design Review owns the single scoped rendered QA: take its current findings and captures as this pass's evidence, batch the fixes, and confirm the affected checks once; do not stack a second polish cycle or a separate finish review on top. Before any capture, automatic tool output included, apply the user's and project's screenshot rules: safe synthetic or sanitized surfaces only, the smallest necessary scope, never the full desktop, temporary files in ignored local storage outside shared or synced folders, and only necessary, authorized, sanitized evidence retained.

## 1. Establish the system

Read DESIGN.md or the equivalent project docs and approved artifacts, representative tokens, shared components, patterns, and neighboring flows, or follow coherent project conventions when no formal system exists; a missing file is not a reason to create one or to interview. Classify each drift before fixing it: a **missing token** that needs a reusable value, a **one-off implementation** that a shared component should replace, a **conceptual mismatch** against comparable product areas, or a **local defect** that is incomplete or inconsistent. Fix the cause at the narrowest correct level, and ask only when a binding system principle cannot be inferred and the gap is material; on an autonomous or delegated run, take the most conservative incumbent reading and record the assumption.

## 2. Gather the evidence

Use the feature yourself at its representative sizes: desktop and mobile on the web (`.agents/skills/impeccable/scripts/impeccable shot <page or url>` captures both), or shipped device classes on native platforms per the platform reference. Reuse rendered evidence that still describes the current implementation instead of recapturing it, and keep a narrow fix to the sizes and states it touches. Check functional completeness, quality bar, time and scope constraints, and real states, content lengths, roles, and input methods.

When `impeccable context` printed `INSTRUMENTS`, run `.agents/skills/impeccable/scripts/impeccable measure align <target>` (pass `--selector <scope>` when polishing a named section or component, and ignore any finding outside scope). If it reports no in-scope findings, skip `--view guides` and do not rerun `measure align`. Only when real in-scope findings appear, run `.agents/skills/impeccable/scripts/impeccable shot <target> --view guides` to inspect them, fix them within scope, and rerun `measure align` once to confirm they clear.

If a prior critique exists, read it as one input:

```bash
.agents/skills/impeccable/scripts/impeccable critique-storage latest '<resolved target>' --json
```

Exit 0 returns JSON with the latest snapshot's `body` and exact `snapshot_file` identity; retain `snapshot_file` until the end of the pass. For a local file target, the helper compares the file's exact current content fingerprint against the critique snapshot. Unchanged staged, unstaged, or untracked content remains current; any byte change, deletion, or replacement with a non-file closes the backlog while preserving trend history and exits 2. URL targets stay current until closed. When current, fold relevant P0 and P1 findings from `body` into your pass and name the snapshot read. Exit 2 means none exists or the target changed; run an independent pass either way.

## 3. Triage

Fix functional defects before cosmetic ones, in order: (1) broken or blocked tasks, data loss, misleading state, and inaccessible paths; (2) missing loading, empty, error, success, disabled, and permission states; (3) flow, hierarchy, responsive, and design-system drift; (4) visual and motion inconsistencies; (5) code and asset cleanup. Do not perfect one corner while leaving the rest below the same quality bar.

## 4. Polish the whole path

- **Flow and hierarchy:** Match neighboring mental models, terminology, disclosure, routing, and save patterns. Make the primary task and state obvious without flattening everything to equal weight, and connect arrival, transition, empty, and recovery states seamlessly.
- **Layout and type:** Align to the grid and spacing scale optically as well as mathematically, with tight groups and generous separation. Keep same-role typography consistent and test measure, wrapping, localization expansion, zoom, font loading, and every supported viewport.
- **Color, imagery, and icons:** Use semantic tokens across themes, verify text, control, and focus contrast in every state, keep icon families and optical alignment coherent, and prevent image layout shift with proper aspect ratios and alt text.
- **Interaction and state:** Complete default, hover, focus, active, disabled, loading, error, and success states with visible keyboard focus, logical tab order, labels, and proper touch targets. Keep motion coherent, interruptible, and purposeful without adding animation just to make polish visible, and test long, missing, localized, offline, slow, and permission-limited content.
- **Content and code:** Keep terminology, capitalization, punctuation, and factual copy consistent, and ask before changing claims. Remove debug code, dead styles, and polish-created duplication, replace one-offs with shared components, and promote only genuinely reusable values to tokens.

## 5. Verify and finish

Walk the path once more with mouse, keyboard, and touch across the supported web viewports or native device classes and orientations the pass could have affected; this single confirmation closes the pass. Confirm every state, zoom, contrast, focus, screen-reader name, console health, layout shift, interaction latency, image loading, supported browser or OS behavior, and agreement with DESIGN.md and scope.

Follow the quality guidance from `impeccable context` and active hooks, then run relevant QA commands; never add a second detector pass when a hook is active. Fix real defects, document only narrow intentional exceptions, and finish with a clean source diff free of accidental churn or temporary artifacts.

When this pass clears every Priority Issue taken from a snapshot, close that snapshot:

```bash
.agents/skills/impeccable/scripts/impeccable critique-storage close '<resolved target>' '<snapshot_file returned by latest>'
```

This closes only the snapshot this pass processed; if a newer critique landed meanwhile, its backlog stays live. Never close when no snapshot was read, `snapshot_file` was not retained, or Priority Issues remain.
