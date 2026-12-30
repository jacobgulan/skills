# Domain models, invariants, and state ownership

Use when primitive values allow invalid combinations, rules are scattered across handlers, or it is unclear which object owns a state transition. For data-container selection alone, start with [Python types and data](python-types-and-data.md). This page's decision procedure and examples are **application guidance**, synthesized from the inspected teaching examples.

## The observed design move

Arjan's value examples put range checks in named numeric constructors and validation in an immutable email record. The important move is giving a domain concept a place to enforce its meaning. These are narrow examples: the numeric implementation uses floats and the email check is a short regex. Neither establishes complete monetary or email semantics. [M04](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/value/after_price.py), [M05](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/value/email_address.py)

In the ports example, request/result dataclasses represent domain data, while a use-case function performs business checks through an inventory interface. This shows that domain behavior need not all live in methods on a large entity. A cohesive function, a value object, and an injected capability can cooperate. [M06](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/models.py), [M07](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/domain/use_cases.py)

## Choose the owner of each rule

| Question | Useful owner | Why |
|---|---|---|
| Can this value ever be meaningful? | Value construction | Every caller gets the same local invariant. |
| Is this transition legal given current state? | Entity or cohesive domain function | It needs the state, not a web request. |
| Do several objects have to change together? | An explicit transaction/use-case boundary | A check on each record separately is insufficient. |
| Is the external payload well formed? | Input adapter/schema | Parsing and external naming should not dictate domain representation. |
| Is the action allowed for this actor now? | Policy/use case with required context | A reusable value should not need a global current user. |

Begin with one concrete use case and list its inputs, outputs, forbidden states, and possible failures. Distinguish entity identity from value equality. A room booking retains identity after rescheduling; a time interval represents a value. Add a dedicated type when it makes a rule or distinction hard to misuse. A wrapper around every string usually adds ceremony without preventing a real error.

Keep related state and behavior together when they protect one invariant. An aggregate is useful when callers must change a group only through a controlled entry point; it is not a synonym for a giant object graph. **Scope limit:** the public curriculum names aggregates, but the inspected sources here do not establish a comprehensive Arjan-specific aggregate-design method. The preceding owner table is our implementation aid, not a reconstructed course lesson.

## Original worked decision

A delivery service accepts a parcel count. A bare `int` can mean capacity, parcel count, or batch identifier. A small `ParcelCount` value can reject zero, negatives, and booleans at construction. A route's remaining capacity is state that changes over time; it belongs to the capacity owner. The use case chooses a route and asks a reservation capability to reserve capacity atomically. Its interface should state what happens when another request consumes the last slot.

The [runnable design example](../examples/design_example.py) demonstrates named values, a pure routing policy, a supplied reservation port, and a deterministic fake. The fake is explicitly single-process instructional code. Tests prove its advertised local behavior, not a database concurrency property.

## Invariants survive more than constructors

Check mutation paths, deserialization, replacement, and operations that return new values. A frozen dataclass prevents normal field assignment, but a contained list can still change. A type annotation does not reject an invalid runtime value. For a validated numeric subclass, arithmetic may return the underlying numeric type, so the result needs deliberate revalidation. These are practical Python constraints to account for when adapting the observed value-object idea.

At persistence boundaries, a preliminary read followed by an unconditional update does not prove the invariant survives concurrent writers. Arjan's inventory adapter demonstrates this separation clearly: it encapsulates SQL, but its decrement and internal commit do not establish a race-safe reservation. Treat atomic conditional updates, locks, isolation, or conflict handling as additional implementation work. [M09](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports/adapters/sqlalchemy_inventory.py)

## Stop before over-modeling

Keep a plain function and built-in values when the meaning is already unambiguous and there is no invariant to protect. Do not create repositories, aggregates, or separate domain packages for every short script. Do not let API schemas, ORM entities, and domain models multiply without a concrete difference in validation, lifetime, or behavior. Some applications can safely use one representation; growing applications may earn explicit translation.

Continue to [architecture boundaries](architecture-boundaries.md) for dependency direction, [events and transactions](events-and-transactions.md) for consistency, or [testing and refactoring](testing-and-refactoring.md) for protecting behavior while introducing a model.
