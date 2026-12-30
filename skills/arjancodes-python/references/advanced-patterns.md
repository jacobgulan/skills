# State, recursive structures, and responsibility heuristics

Use when the basic [pattern selector](design-patterns.md) does not cover state transitions, part-whole trees, two independent variation dimensions, shared-instance ownership, or GRASP terminology. The **observations** below describe inspected examples. The selection and failure questions are **our application advice**.

## State objects or a transition table

The traditional state example delegates payment operations to a current state object; each state either transitions or rejects an event. The final variant uses enumerated states/events and registered action functions. Its small engine looks up a transition, performs the action, and returns the next state. These alternatives show different representations of the same state-dependent behavior. [M23](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/traditional.py), [M24](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/final.py), [M25](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/state/sm.py)

Use explicit states when legal operations depend on history and scattered booleans permit impossible combinations. Start with an enum and ordinary transition function for a small workflow. A table can make many state/event combinations visible; state objects can keep substantial state-specific behavior cohesive. Do not add a generic state-machine framework for a two-branch status check. Test illegal transitions as well as happy paths. The sample engine does not roll back a partially completed action or serialize concurrent events; persistence and transaction ownership remain separate decisions.

## Composite for recursive part-whole structures

The game engine defines shared operations for a leaf or a group. A composite forwards updates and rendering through its children, and level assembly nests groups and sprites. The specialized object file combines protocol-based interoperability with inheritance for sprites and groups. [M36](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/objects.py) This is direct counterevidence to a simplistic reading that composition forbids every use of inheritance. [M26](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/engine.py), [M27](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/composite/level.py)

Choose Composite when the client should apply an operation uniformly to nested groups and leaves. A flat list and a loop are sufficient for a flat collection. Specify whether cycles or shared children are permitted, who owns removal, and what happens when a child mutates the tree during traversal. Recursive dispatch alone does not settle those invariants.

## Bridge and Specification

The Bridge examples combine streaming-service selection with either device objects or capture functions. The two dimensions can vary independently without a subclass for every device/service pair. [M28](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/bridge_pattern/with_function/main.py), [M29](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/bridge_pattern/with_protocol/main.py)

Use Bridge when two real axes of variation would otherwise multiply combinations. A single supplied function is often enough for a one-operation axis. Distinguish this from Adapter: the design pressure here is independent variation, rather than translating an already mismatched API.

Specification-style predicates represent rules as composable values. Arjan's predicate wrapper combines tests with conjunction, disjunction, and negation and can load named rules from configuration. [M19](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/spec/rules.py) Keep ordinary boolean expressions when they remain clear. Configurable rules earn their machinery when rule assembly changes independently from evaluation; validate names, arguments, allowed operators, and empty input before building a policy. The example loader does not fully do so.

## Singleton is an ownership decision

The metaclass sample caches one instance per class; the module example reads shared configuration from an imported module. Neither structure proves that shared mutable state is appropriate for a particular application. [M30](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/singleton/singleton.py), [M31](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/singleton/module_example.py)

If an expensive resource should be reused, first consider creating one instance at startup and injecting it. That makes lifetime explicit without hidden construction semantics. A singleton's later constructor arguments may be ignored; shared state can leak between tests; a basic cache does not establish thread safety. These are implementation cautions, not a claim that Arjan universally rejects singletons.

## GRASP as placement questions

The inspected examples place line-item creation in the containing sale, total calculation near the data, interaction coordination in a controller, and persistence coordination in a separate technical object. [M32](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/01-creator_after.py), [M33](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/02-information_expert_after.py), [M34](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/03-controller_after.py), [M35](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/grasp/09-pure_fabrication_after.py)

Use these as questions: Who has the information? Who contains or records the created object? Who coordinates the interaction? Would a non-domain service improve cohesion? The other GRASP concerns—low coupling, high cohesion, polymorphism, protected variation, and indirection—overlap the [design-principles](design-principles.md) and [boundary](architecture-boundaries.md) decisions. Do not create one class per acronym. Avoid copying incidental defects such as an eagerly evaluated timestamp default. Related: [domain modeling](domain-modeling.md), [dependency injection](dependency-injection.md), [events and transactions](events-and-transactions.md).
