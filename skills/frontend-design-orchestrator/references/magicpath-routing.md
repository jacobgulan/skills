# MagicPath Routing

Load this reference only for a requested MagicPath destination, captured MagicPath canvas work, or a handoff from MagicPath to application code. Load the MagicPath skill the host provides, without hardcoding its path or version. If the host has none, report that the MagicPath work is blocked and offer a local alternative instead of switching destinations silently. Its instructions and live tool descriptions own project selection, canvas reuse, code sessions, builds, and supported preview capabilities.

## Select the Work Surface

- **Create or edit a canvas design:** use MagicPath's remote tools. Apply the relevant Impeccable playbook for visual decisions, then use Design Review on the resulting revision. Follow the plugin's operation order, including starting an authorized edit session when required by its tools.
- **Inspect, review, or export a design:** use read-only source and preview tools. Do not start an edit session or create a project for a read-only request. Load design methods only when the requested assessment needs them.
- **Implement a design in a repository:** retrieve the selected design as source material, then use the destination repository's normal implementation and verification workflow. A code export alone does not require redesign or a new brief.
- **Create a diagram in MagicPath:** use its native canvas shapes and connectors. Apply the structural checks in [diagram-protocol.md](diagram-protocol.md); Mermaid and local diagram files are not prerequisites for a canvas deliverable.

Carry the verified project/component IDs, requested revision, selected element targets, intended outcome, applicable design system, and available viewport/state evidence. Preserve a mentioned revision rather than silently selecting the newest one. After an edit, review the returned resulting revision, keeping the original revision as the change reference.

## Canvas Context

Use the user's brief, captured canvas context, attached design system, selected source, and rendered preview as project evidence. Preserve the approved design system and any supplied repository tokens or components; do not apply a replacement theme merely because one is available.

For canvas-only work, Impeccable's local context loader, project-document writes, local decision pages, and dev-server setup are not prerequisites. Keep useful decisions in the existing project context. Temporary working files needed by a MagicPath code session are valid; the requested design is delivered through the remote canvas workflow.

## Handoff to Application Code

1. Read the exact component revision with `get_component_code_context` and inspect its rendered preview. Use `get_component_install_plan` when installing generated components to obtain dependency/import guidance, but reconcile that guidance with the pinned source: the plan is not itself a revision pin.
2. Inspect the destination framework, package manager, tokens, components, styling conventions, assets, and behavior contracts. Stage each component/revision separately when needed; do not blindly overwrite the application's entry point or global styles with generated files.
3. Integrate the design into the real application. Reuse suitable existing components, preserve required props, callbacks, routing, data, authentication, and accessible behavior, and replace demonstration data where the requested integration requires it. Resolve differences between the approved design and repository constraints explicitly. Adapt framework and styling differences, including Tailwind versions, rather than assuming generated React/TypeScript is directly portable to every stack.
4. Render the destination application and compare it with the selected MagicPath revision at relevant viewports and states. Verify affected behavior and project checks. A successful MagicPath build or matching canvas preview does not verify the imported application.

## Rendered Evidence

For component QA, inspect the native image returned by `view_component` for the exact revision. Record the component/revision and observed viewport/state. If a just-built preview is not ready, retry briefly as its tool directs; build success alone is not visual evidence. For native diagrams, inspect the rendered canvas with an available supported capture surface and state any missing visual evidence.

A stored preview supports findings about the captured view. It does not establish interaction, keyboard, accessibility, or unshown responsive behavior; collect the missing evidence when required and report remaining gaps. Canvas QA does not require a local server or a duplicate screenshot file solely to satisfy local-project conventions.

Use MagicPath's local HTML viewer only for self-contained HTML within its documented limits. Use the normal project development environment for an application source tree; do not treat the HTML viewer as a TSX runtime.
