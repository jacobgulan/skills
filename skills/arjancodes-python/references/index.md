# Topic index and reading paths

Search this page for the symptom or term. Open the linked reference; load its related pages only when the decision crosses that boundary. For provenance, use [source guidance](source-guide.md). Return to the [entry skill](../SKILL.md) for the short routing table.

## Responsibilities and architecture

| Search terms / situation | Destination |
|---|---|
| cohesion, coupling, SRP, SOLID, OCP, LSP, ISP, DIP, god class, scattered changes | [Design principles](design-principles.md) |
| DRY, duplicated code, KISS, YAGNI, overengineering, abstraction cost, Law of Demeter | [Methodology map](methodology-map.md) and [principles](design-principles.md) |
| domain, framework leakage, clean architecture, hexagonal, ports/adapters, ORM, repository, import cycles | [Architecture boundaries](architecture-boundaries.md) |
| dependency injection vs inversion, composition root, constructor injection, service locator, globals | [Dependency injection](dependency-injection.md) |
| invalid state, invariant, primitive obsession, value object, entity, aggregate, state ownership | [Domain modeling](domain-modeling.md) |
| review, new feature, legacy migration, design decision, tradeoffs | [Decision workflow](decision-workflow.md) |

## Python mechanisms and patterns

| Search terms / situation | Destination |
|---|---|
| pure function, side effects, functions vs classes, closures, partial, higher-order function, callable | [Functions and composition](functions-and-composition.md) |
| inheritance vs composition, behavior injection, policy, algorithm selection | [Functions and composition](functions-and-composition.md) and [patterns](design-patterns.md) |
| ABC, Protocol, duck typing, structural subtyping, interface, TypedDict, annotations | [Python types and data](python-types-and-data.md) |
| dataclass, attrs, Pydantic, validation, serialization boundary, frozen, mutable defaults | [Python types and data](python-types-and-data.md) and [domain modeling](domain-modeling.md) |
| properties, descriptors, metaclasses, dunder, data model | [Python types and data](python-types-and-data.md) — selection guidance, not a complete language reference |
| Strategy, Factory, Builder, registry, plugin, lazy construction | [Design patterns](design-patterns.md) |
| Observer, Command, undo, Adapter, Facade, Template Method, Decorator | [Design patterns](design-patterns.md) |
| State, state machine, Composite, Bridge, Specification, Singleton, GRASP, MVC | [Advanced patterns](advanced-patterns.md) |
| iterator, generator, streaming, lazy evaluation, itertools, memory | [Functions and composition](functions-and-composition.md) and [async/performance](async-and-performance.md) |

## Engineering and execution

| Search terms / situation | Destination |
|---|---|
| unit tests, integration tests, property tests, Hypothesis, fake, mock, patch, characterization | [Testing and refactoring](testing-and-refactoring.md) |
| code smells, nesting, guard clauses, incremental refactoring, regression | [Testing and refactoring](testing-and-refactoring.md) |
| exception, result, fail fast, recovery, error translation, context manager, cleanup, logging | [Errors and observability](errors-and-observability.md) |
| transaction, unit of work, atomicity, retries, idempotency, event sourcing, CQRS, projection, pub-sub | [Events and transactions](events-and-transactions.md) |
| asyncio, TaskGroup, concurrency, blocking, CPU vs I/O, profiling, cache, benchmarks | [Async and performance](async-and-performance.md) |
| package, module, src layout, pyproject, imports, config, Poetry, Flit, dependency lock, tooling | [Project tooling](project-tooling.md) |
| AI-generated code, framework choice, build vs buy, microservices, deployment | [Decision workflow](decision-workflow.md) and [coverage limits](source-guide.md#coverage-and-limits) — do not infer an endorsed technology stack |

## Useful bounded reading paths

- **A short script becoming an application:** project tooling → functions/composition → injection only if collaborators vary.
- **An API with business logic in handlers:** architecture boundaries → domain modeling → transactions if updates must coordinate.
- **An existing codebase with brittle tests:** testing/refactoring → injection → the specific adapter contract.
- **A rule engine with growing conditionals:** functions/composition → patterns → configuration validation before introducing a registry.
- **A slow data pipeline:** async/performance → generator composition → measurement with the actual workload.
- **A disputed “Arjan always says…” claim:** source guidance → relevant catalog entry → evidence locator → original source.

## Vocabulary guardrails

**Cohesion** concerns whether a unit's responsibilities belong together. **Coupling** concerns dependencies and the consequences of change. **Dependency injection** supplies a collaborator; **dependency inversion** changes which policy or abstraction depends on which implementation. A **port** is the consumer-facing capability contract; an **adapter** implements or translates at a boundary. A **value object** gives a meaningful value its rules and equality; an **entity** has identity across changes. A **composition root** assembles a running application. A **pure function** has no externally visible side effects and its result follows from its inputs. A **protocol** describes required structure; it does not prove business semantics or runtime input validity. These are working definitions for this knowledge base, not claims that Arjan coined the terms.
