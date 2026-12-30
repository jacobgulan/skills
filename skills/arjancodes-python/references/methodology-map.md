# The methodology as a decision system

Use to understand the whole approach, reconcile apparently conflicting advice, or decide which reference to read next. This map is **our cross-source synthesis**, not a branded framework supplied by Arjan.

## The organizing idea

The current public Mastery outline emphasizes judgment under competing design forces. Its progression moves from recognizing structural problems, through protecting a domain core and composing behavior, to system and evolution tradeoffs. It names contextual use of principles and patterns rather than mechanical compliance. That describes curriculum scope; it does not reveal the content of the paid lessons. [M01](https://arjancodes.com/mastery/)

Across the inspected examples, a useful interpretation is: **make software easier to reason about and change by putting knowledge, state, and dependencies in deliberate places, while keeping the cost of the structure proportional to the problem**. This synthesis draws on responsibility separation, consumer-facing ports ([M07](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/use_cases.py), [M08](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/ports.py)), and the contrast between a flag-heavy generalization and domain-specific functions ([M16](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/bad_refactor.py), [M17](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/after.py)). It is not a direct quotation; MC90 records the combined inference. [M22](https://github.com/ArjanCodes/betterpython/blob/11a95a40ee341d559e8709b8b6c676eca2dd978c/1%20-%20coupling%20and%20cohesion/coupling-cohesion-after.py)

## How the pieces connect

```mermaid
flowchart TD
    A[Concrete behavior and expected change] --> B[Identify rules, state, side effects]
    B --> C[Cohesive responsibilities and data]
    C --> D[Choose a small boundary or variation point]
    D --> E[Functions, objects, protocols, patterns]
    E --> F[Wire dependencies and own lifetimes]
    F --> G[Test behavior and integration contracts]
    G --> H[Evaluate complexity and change cost]
    H --> A
```

The diagram is our working loop. Start with [design principles](design-principles.md), then use [domain modeling](domain-modeling.md) to protect meaning and [architecture boundaries](architecture-boundaries.md) to control dependency direction. [Functions and composition](functions-and-composition.md) and [patterns](design-patterns.md) supply alternative mechanisms. [Testing](testing-and-refactoring.md) and [observability](errors-and-observability.md) help verify and operate the chosen structure.

## Resolve tensions conditionally

| Apparent conflict | Better question | Practical consequence |
|---|---|---|
| Classes vs functions | Is cohesive state/lifetime involved, or just a transformation? | Use either or both; avoid empty wrapper classes. |
| Composition vs inheritance | Is reuse independent behavior, or a genuine substitutable type relationship? | Prefer supplied collaborators for variation; retain justified inheritance. |
| DRY vs duplication | Do these fragments encode the same knowledge and change together? | Keep coincidental similarity separate. |
| Abstraction vs simplicity | Which actual change becomes local? | Introduce the seam only when it hides meaningful variation or complexity. |
| Protocol vs ABC | Is structural capability sufficient, or is nominal membership/shared implementation useful? | Match the contract to the consumer and implementation needs. |
| Pure core vs practical I/O | Where does the side effect's timing and ownership belong? | Isolate effects where helpful without demanding every object be pure. |
| Decoupling vs coordination | Who now controls ordering, failure, and lifecycle? | Events move coordination costs; they do not erase them. |
| Async vs sync | Is measured waiting time and concurrent work the bottleneck? | Keep domain decisions independent of execution mechanisms where feasible. |
| Flexibility vs safety | Who may change behavior or configuration? | Validate configuration and preserve required rules. |

These are application questions supported by the topic references, not universal commands. The 2026 DRY contrast, for example, replaces a many-flag normalizer with separately named domain functions even though expressions still repeat. That supports judging abstraction by meaning and interface cost. [M16](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/bad_refactor.py), [M17](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dry/after.py)

## Evolution without inventing a conversion story

The early vehicle example uses several responsibility-focused classes and keeps printing methods on objects. Later examples demonstrate ports, callable policy pipelines, and configurable predicates. Those observations show a variety of teaching mechanisms; they do not establish that Arjan abandoned object-oriented programming or that every later example supersedes every earlier one. A repository folder year indicates organization, not a verified publication date.

The policy example assembles named functions, while the specification example wraps predicates for composition. They are two different levels of abstraction around behavior. Choose the lighter one that fits the actual rule set. Treat their configuration loaders as teaching examples, not a complete validation or authorization system. [M18](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/policy/03_final.py), [M19](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/spec/rules.py)

## A boundary earns its place

A design is not better because it has more files, classes, protocols, layers, or named patterns. In our application rubric, a boundary should localize a reason to change, enforce an invariant, hide an implementation, clarify ownership, or make an important behavior verifiable. Its cost is additional navigation, indirection, translation, and coordination. Keep both sides visible.

For concrete steps use the [design workflow](decision-workflow.md). For auditability and the exact scope of the research use [source guidance](source-guide.md). For a quick term lookup use the [index](index.md).

