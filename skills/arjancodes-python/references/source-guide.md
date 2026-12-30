# Source guidance and research limits

Use when attributing a principle, auditing a surprising recommendation, adapting old example code, or extending this knowledge base. For ordinary implementation work, the focused decision pages should be enough.

## Evidence levels

1. **Direct / observed:** a read article says it, or inspected code exhibits it. Code evidence proves the structure present in that sample, not the author's unstated intent or its production reliability.
2. **Synthesis:** a conditional recommendation inferred across several lessons. It is labeled and should stay within those sources' scope.
3. **Application:** an original workflow, example, or engineering guardrail built for agents. It may be sensible without being something Arjan explicitly taught.
4. **Outline-only:** a public curriculum or landing page names a topic. It supports coverage statements, never a reconstruction of unseen lessons.

“Supported” in the claim ledger means the recorded evidence supports the claim **with its qualification**. It is not a guarantee of implementation correctness, independent consensus, or complete coverage. Several posts from one publisher remain one author's viewpoint. A post and its companion code are often the same teaching cluster.

The portable [validation summary](../evidence/validation-summary.json) records structural checks, example tests, and independent navigation review. The full review and resolution reports remain in the project workspace.

## Follow a claim

Each citation carries a stable source ID: `D` for design/architecture research, `P` for Python/patterns, `E` for engineering practice, and `M` for the integrated methodology/system track. Find the ID in the [source catalog](source-catalog.md) or [source registry](../evidence/sources.jsonl). The [evidence ledger](../evidence/evidence.jsonl) gives a heading or code symbol and a short observation. The [claim ledger](../evidence/claims.jsonl) records the inference type, supporting evidence IDs, and qualification.

For example, `M15` points to the inspected CQRS implementation. `ME15` locates command handlers and the projector; `MC15` records the narrow claim about separate read/write models and synchronous projection. The conclusion does not extend to reliable message delivery or transactionally atomic projection updates.

Canonical URL keys and aliases in the registry keep repeated citations auditable without pretending that duplicate pages are independent evidence. Pinned GitHub revisions stabilize inspected examples. Sources explicitly recorded at a moving branch need rechecking before relying on their current content. Repository year folders are not verified publication dates. Null publication dates mean unknown, not “published on the access date.”

## Coverage and limits

This is a broad synthesis of the **discoverable public methodology**, researched on 2026-09-24. It covers structural design, domain boundaries, functional and object-oriented composition, dependency injection/inversion, typing and validation, major patterns, testing/refactoring, lifecycle/error handling, project organization, execution/performance, and event/transaction distinctions.

The investigation mapped the official website sitemap and public repositories, then inspected representative bodies and implementations selected for these decisions, including both early and 2025–2026 examples. A mapped URL or filename is discovery metadata, not evidence that its content was studied. Detailed research logs and corpus inventories remain in the workspace; the installed skill includes the claim-level evidence needed for attribution.

No paid course lessons, complete channel transcript archive, private community content, or emailed seven-step guide were consumed. No statement here claims to reproduce them. The public course outline names broad advanced tradeoffs and aggregates; this KB does not fabricate the missing course-specific treatment. State, Composite, Bridge, Singleton, selected GRASP responsibilities, and Specification/predicate composition receive bounded code-based treatment in [advanced patterns](advanced-patterns.md); this is not an exhaustive pattern encyclopedia. Distributed-system protocols, deployment security, framework-specific operations, ML modeling, and complete metaprogramming are outside this design-focused synthesis. Use primary technical documentation and domain-specific expertise when those details drive the task.

## Tutorial code is evidence, not a production template

The references point out material limitations rather than silently inheriting them: in-memory event history is not durable storage, a callback bus is not a queue, and check-then-update does not establish race safety. Our runnable examples are original and deliberately specify their narrower contracts. Version-sensitive article mistakes are corrected against official technical documentation when found; the exception guide, for example, distinguishes the actual introduction version of `add_note` from the article's claim.

ArjanCodes blog content is treated as publisher-authored material. We do not infer that every line was personally written by Arjan Egges. Video companion code is described as code inspection, never as watched video content.

## Extend without weakening provenance

Choose an uncovered decision, retrieve the original source body, and record its access level and a precise locator before changing the guidance. Separate what the source says from what you infer. Search for a counterexample or a lesson using a different mechanism. Add a short conditional recommendation with a “when not” boundary, then route it from the entry skill or index. Retain qualifications and mark superseded claims explicitly rather than making an old ID mean something else.

Use current Python/library documentation for APIs and commands. Verify a new example, check local links and evidence relationships, and run a fresh navigation scenario if routing changes. Do not expand the entry skill into a textbook. Do not add a source merely to increase the source count.
