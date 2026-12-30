# Events, transactions, and read models

Use when a workflow updates several records, triggers follow-up actions, needs historical reconstruction, or has different read and write needs. These are separate decisions. Most simple applications do not need all four mechanisms. The decision guidance below is **our application synthesis**; source observations are cited separately.

## Distinguish the mechanisms

| Mechanism | Problem it can solve | Cost it introduces |
|---|---|---|
| Repository/port | Keep storage details outside a consumer | Another contract and adapter to maintain |
| Unit of work/transaction | Coordinate a bounded set of database changes | Lifetime, rollback, and isolation decisions |
| Observer/pub-sub | Let interested components react without direct calls to each | Less visible execution and failure propagation |
| Event sourcing | Retain changes as history and derive state | Replay, event evolution, storage, and concurrency design |
| CQRS | Let reads and writes use suitable interfaces/models | Synchronizing and maintaining projections |

Arjan's SQLAlchemy unit example explicitly owns commit, rollback, and close inside a context manager. The simpler companion file only tracks lists and prints operations. Use the former as evidence of transaction lifetime; use the latter only to understand the concept. [M10](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2024/unit_of_work/unit_of_work.py), [M11](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2024/unit_of_work/unit_of_work_basic.py)

## Find the consistency boundary first

Write the invariant in ordinary language: “Creating a batch and recording its initial allocation either both succeed or neither persists.” Give one layer responsibility for the transaction. If each repository method commits itself, a higher-level operation cannot reliably combine them into one unit. An ORM may already supply the session and unit-of-work behavior you need; an extra abstraction must earn its cost.

The [original SQLite example](../examples/transaction_example.py) groups two writes and verifies rollback if the second fails. It deliberately addresses one database transaction. It does not claim atomicity between a database and an email or HTTP call.

Decide what a caller can observe after failure, whether retry is safe, and which component owns retries. For an external effect coupled to committed data, specify delivery semantics before adding queues. A durable outbox, deduplication, idempotency keys, and reconciliation are possible implementation techniques, **not mechanisms demonstrated by the cited basic examples**. A retry around an entire use case can duplicate a previously successful external effect.

## Decoupled does not mean asynchronous

The 2026 webhook event bus calls listeners in a loop. Its HTTP callback posts directly with a timeout and discards the response without checking status. An HTTP error response can therefore pass without being surfaced; a real adapter must define success statuses and propagate or handle delivery failure. This removes direct knowledge of individual listeners from the publisher, but the work still runs synchronously and no durable retry guarantee is supplied. [M20](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/webhook/v3/events.py), [M21](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/webhook/v3/webhooks.py)

Before replacing direct calls with events, ask who may subscribe, who owns subscriptions, what order matters, whether one failing listener stops others, and how results reach the caller. Prefer direct calls when the sequence and result are essential to the use case and there is only one stable collaborator. Local events can reduce dependency coupling while increasing coordination work; they do not remove that work.

## Historical events and projections

The inventory example computes current counts from recorded additions/removals and invalidates a cached view when appending a change. Its event store is an in-memory list. Separate functions derive different summaries from that history. These are observable demonstrations of event-derived state, not evidence of a production event-storage contract. [M12](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/inventory.py), [M13](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/event_store.py), [M14](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/event/v2/projections.py)

Use event sourcing when the history itself has domain value or reconstruction requirements justify it. Ordinary audit logging does not automatically require rebuilding all state from events. Define event meaning and versioning before promising replay. Be explicit about what happens when a projection is stale or rebuilding.

The ticket CQRS example has write documents and a separate query projection. Endpoints await projection immediately after writing; list/dashboard queries use the projection. This establishes that separating read and write models does not inherently require asynchronous messaging. It also leaves a possible failure between the two writes, so the sample is not an atomic multi-model update guarantee. [M15](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/cqrs/after.py)

## Worked choice and exit criteria

For a small booking service, start with a transaction around booking and seat allocation, then call one explicit notification boundary with a stated failure policy. Introduce pub-sub if independently evolving listeners justify it. Introduce a read model only after query needs diverge. Introduce event sourcing only if retained domain history is a first-class requirement. Do not infer microservices, a broker, or eventual consistency from the word “event.”

Verify rollback, duplicate requests, concurrent conflicts, listener failures, and projection repair at the boundary where each guarantee is implemented. Continue to [errors and observability](errors-and-observability.md), [async and performance](async-and-performance.md), and [architecture boundaries](architecture-boundaries.md).
