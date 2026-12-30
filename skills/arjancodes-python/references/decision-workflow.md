# A practical design and review workflow

Use for a new Python feature, a design review, or a refactoring with several competing options. This workflow is **our synthesis and application aid**, not Arjan's advertised seven-step guide. The landing page does not expose that guide's contents. [M02](https://arjancodes.com/designguide/)

## Start from the change

State the concrete behavior, its callers, and the likely next change. Read the repository's conventions and relevant tests before choosing an architecture. Name the constraints: supported Python version, latency or throughput targets, deployment shape, compatibility obligations, and team familiarity. Missing information can often be handled by a stated local assumption; do not invent future scale to justify abstraction.

Sketch data and control flow. Mark externally controlled inputs, database/network/file operations, clocks/randomness, and shared mutable state. Locate rules that should stay true regardless of UI, transport, or persistence. This is usually enough to identify a candidate seam before naming a design pattern.

## Compare the smallest plausible options

| If you see... | Ask... | Open... |
|---|---|---|
| A long mixed-purpose function | Which operations change for different reasons? | [Design principles](design-principles.md) |
| Similar code with different business meaning | Is this repeated knowledge or merely similar syntax? | [Methodology map](methodology-map.md) |
| A growing conditional over behavior | Could a function parameter express the variation? | [Functions and composition](functions-and-composition.md) |
| A consumer constructing its own service | Can construction move to the application boundary? | [Dependency injection](dependency-injection.md) |
| Invalid state spread across handlers | Which value or state owner should enforce it? | [Domain modeling](domain-modeling.md) |
| Tests require live infrastructure | Can a small consumer-owned capability be supplied? | [Testing and refactoring](testing-and-refactoring.md) |
| Read/write or side-effect coordination trouble | Which guarantee is actually needed? | [Events and transactions](events-and-transactions.md) |

Compare the existing approach with one modest alternative. For each, identify the change that becomes easier and the complexity added. A new protocol needs a consumer and a meaningful capability; a new class needs cohesive state/behavior or a clear lifecycle; a generalization needs a real family of uses. If you cannot name the benefit, keep the simpler form.

## Refactor in behavior-preserving slices

First establish relevant observable behavior, especially around existing defects and ambiguous expectations. Separate the extraction of a seam from the addition of a new behavior. Move one responsibility at a time, keep a working entry point, and test the affected contract. Do not simultaneously rename the domain, replace persistence, introduce async, and rewrite every test unless the task actually requires it.

When extracting an interface, define failures and resource ownership as well as method signatures. A fake demonstrates consumer behavior; it does not prove adapter correctness. Keep or add an integration check for the real boundary when its semantics matter. For performance work, measure the workload before attributing cost to an abstraction.

## Review the design, not its pattern count

An agent should be able to answer these questions in a few sentences:

1. What changes independently, and where is that variation represented?
2. Which module owns each rule and each mutable state transition?
3. Which direction do imports point? Does the core depend on framework details?
4. What is the smallest interface the consumer needs?
5. What happens when I/O fails, a request repeats, or operations overlap?
6. What did this refactoring make simpler, and what new cost did it introduce?
7. Which tests or measurements establish the promised behavior?

These questions are an application rubric, not a claim that Arjan uses this exact checklist. Prefer a design whose tradeoffs can be explained over one that mechanically satisfies every acronym.

## Record a decision only when it will help

A useful short record contains: context; chosen boundary; one serious alternative; expected benefit; known cost; validation; and a trigger for revisiting. For example: “Pass a routing function while there are two stateless rules. Keep a class only for a policy that gains cohesive configuration or state. Revisit if lifecycle management becomes part of the policy.”

For a review, report a concrete behavior or maintenance risk and its location. Suggest a proportional change. Avoid prescribing a complete rewrite merely because the current code differs from an example in this knowledge base. Source evidence should support attribution; repository facts should support the actual engineering decision.
