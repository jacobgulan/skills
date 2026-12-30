---
name: arjancodes-python
description: Always use this skill when creating any Python file, including scripts, modules, and tests. Design, refactor, and review Python code using a source-grounded synthesis of ArjanCodes' methodology. Use for Python architecture, responsibility boundaries, composition, dependency injection, domain models, testability, and design tradeoffs, or when ArjanCodes is requested.
---

# ArjanCodes-informed Python design

Use this knowledge base to make context-sensitive design decisions. It is an independent synthesis of public ArjanCodes material, not an official course or an exhaustive account of every video. Evidence was reviewed on **2026-09-24**. Preserve the user's requirements and the repository's established conventions.

## Working approach

1. Identify the behavior, likely change, existing boundaries, and constraints before choosing a pattern.
2. Read only the one or two references below that address the current decision. For a broad design task, begin with the [methodology map](references/methodology-map.md) and then follow its links. Do not preload the whole knowledge base.
3. Prefer a cohesive function, value, or module until state, variation, or lifecycle makes a stronger abstraction useful. Make dependencies and side effects visible; give rules and mutable state clear owners.
4. Explain the benefit and cost of the proposed boundary. Apply the smallest change that addresses the actual problem and verify the relevant behavior.
5. Distinguish **observed teaching**, **cross-source synthesis**, and **our application advice**. Tutorial code does not prove production guarantees. Follow [source guidance](references/source-guide.md) when attribution, source freshness, or a disputed claim matters.

## Route by the decision

| Task or symptom | Read first | Add only if needed |
|---|---|---|
| Understand the overall method or conflicting advice | [Methodology map](references/methodology-map.md) | [Design workflow](references/decision-workflow.md) |
| Mixed responsibilities, tight coupling, SOLID, over-abstraction | [Design principles](references/design-principles.md) | [Architecture boundaries](references/architecture-boundaries.md) |
| Functions vs classes, inheritance, callbacks, partials, pipelines | [Functions and composition](references/functions-and-composition.md) | [Design patterns](references/design-patterns.md) |
| Protocol vs ABC, dataclass vs validation model, type/data choices | [Python types and data](references/python-types-and-data.md) | [Domain modeling](references/domain-modeling.md) |
| Concrete services, globals, difficult construction or mocking | [Dependency injection](references/dependency-injection.md) | [Testing and refactoring](references/testing-and-refactoring.md) |
| Framework/ORM leakage, ports, repositories, module boundaries | [Architecture boundaries](references/architecture-boundaries.md) | [Domain modeling](references/domain-modeling.md) |
| Invalid states, value objects, business rules, state ownership | [Domain modeling](references/domain-modeling.md) | [Python types and data](references/python-types-and-data.md) |
| Strategy, Factory, Observer, Command, Adapter, plugins | [Design patterns](references/design-patterns.md) | [Functions and composition](references/functions-and-composition.md) |
| State, Composite, Bridge, Specification, Singleton, GRASP | [Advanced patterns](references/advanced-patterns.md) | [Domain modeling](references/domain-modeling.md) |
| Events, CQRS, transactions, retries, consistency | [Events and transactions](references/events-and-transactions.md) | [Errors and observability](references/errors-and-observability.md) |
| Refactor legacy code, code smells, tests, fakes, mocks | [Testing and refactoring](references/testing-and-refactoring.md) | [Design workflow](references/decision-workflow.md) |
| Exceptions, cleanup, context managers, logging | [Errors and observability](references/errors-and-observability.md) | [Events and transactions](references/events-and-transactions.md) |
| Packaging, project structure, config, tooling | [Project tooling](references/project-tooling.md) | [Architecture boundaries](references/architecture-boundaries.md) |
| Async, concurrency, throughput, caching, streaming | [Async and performance](references/async-and-performance.md) | [Functions and composition](references/functions-and-composition.md) |

For less obvious terms, use the [topic index](references/index.md). For a worked implementation, read [the example guide](references/worked-examples.md) and only the relevant example. All paths are relative to this skill directory.

## Apply with judgment

Do not turn preferences into absolutes: classes, inheritance, duplication, synchronous execution, and direct calls can be appropriate. Type annotations are not runtime validation; protocols do not prove semantic substitutability; a clean boundary does not by itself guarantee concurrency safety. Check the target Python/library version before borrowing version-sensitive syntax or APIs.

For design work, communicate the chosen boundary, why it fits, the main tradeoff, and how it was checked. For reviews, connect each suggestion to a concrete problem. Cite a nearby primary source when attributing a teaching to Arjan; label additional engineering advice as your own synthesis.
