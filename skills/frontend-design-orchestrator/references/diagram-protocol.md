# Reliable Design Diagrams

Treat diagrams as verifiable design artifacts, not decoration.

The Mermaid and file-persistence defaults below apply to document/code deliverables. For a requested MagicPath canvas diagram, follow [MagicPath routing](magicpath-routing.md), use native shapes and connectors, and keep the canvas as the authoritative artifact. Apply the same evidence, labeling, and rendered-readability checks without requiring a duplicate Mermaid file.

## Choose the Smallest Useful Form

| Question | Form |
|---|---|
| What pages or views exist, and how are they nested? | Mermaid `flowchart TB` |
| How does a user reach an outcome or branch on a decision? | Mermaid `flowchart LR` |
| How does one UI entity move between states? | Mermaid `stateDiagram-v2` |
| How do frontend, API, and external systems interact over time? | Mermaid `sequenceDiagram` |
| Which components own or depend on other components? | Mermaid flowchart |
| Where do elements sit on a screen? | Low-fidelity wireframe or rendered screenshot, not Mermaid |

Use a table instead when the relationship is only a short mapping or comparison.

## Establish Evidence

Build the diagram from the best available sources, in order:

1. Approved brief or information architecture
2. Existing routes, components, state models, and API contracts
3. User-confirmed decisions
4. Explicitly labeled assumptions

Do not invent screens, routes, states, or transitions to make a diagram look complete. Use the product's own terminology.

## Author Conservatively

- Make one diagram answer one question.
- Use stable alphanumeric node IDs separate from readable labels.
- Quote Mermaid labels containing punctuation or parentheses.
- Avoid raw HTML, custom scripts, and decorative configuration.
- Label decision branches and show a clear entry and outcome.
- Include loading, empty, error, permission, or recovery paths only when relevant.
- Distinguish proposed elements by adding `(proposed)` to their labels.
- Split diagrams that exceed roughly 12 primary nodes or three hierarchy levels.
- Keep direction consistent and minimize crossing edges.

## Validate Before Delivery

1. Trace every node and edge to evidence or a labeled assumption.
2. Check that all decisions have labeled exits and no node is unintentionally orphaned.
3. Render the Mermaid source with an available Mermaid-capable surface when possible.
4. Inspect the rendered result for clipped labels, ambiguous edges, and unreadable density.
5. Cross-check the diagram against the final routes, components, and behavior after implementation.

If no renderer is available, use conservative syntax and manually verify matching node IDs, balanced delimiters, and defined edge targets. Never claim rendering was validated when it was not.

## Persist Without Duplication

Embed structural diagrams in `.design/<feature-slug>/INFORMATION_ARCHITECTURE.md`. Use `.design/<feature-slug>/DIAGRAMS.md` only for standalone state, sequence, or ownership diagrams that do not belong in the IA document.

Keep one authoritative copy. Update it when implementation materially changes the represented structure.
