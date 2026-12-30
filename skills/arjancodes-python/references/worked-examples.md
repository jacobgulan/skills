# Original worked examples

Use these only when a concrete implementation helps. They are original application examples for this knowledge base, not copied ArjanCodes lesson code. Both use Python 3.11+ and the standard library. They make no network calls or persistent filesystem changes.

## From policy to explicit dependency

Read [design_example.py](../examples/design_example.py) alongside [functions and composition](functions-and-composition.md), [domain modeling](domain-modeling.md), or [dependency injection](dependency-injection.md).

The design evolves by real need:

1. The routing rule is a pure function; it needs no class hierarchy.
2. `ParcelCount` gives a positive integer a domain name and runtime check. It deliberately rejects booleans, which are integer subclasses in Python.
3. `allocate` receives its policy and capacity collaborator. No dependency-injection framework is necessary.
4. The consumer's `Capacity` protocol describes one operation and its failure contract.
5. `InMemoryCapacity` owns mutable state and can be used for deterministic tests. Its guarantee is local, single-thread behavior; a real concurrent adapter must implement atomic reservation independently.

The example's “at most three parcels use a van” rule is invented for the exercise. Change it by supplying another function. Introduce an object only if a policy gains cohesive state or lifecycle. `InMemoryCapacity.available` remains directly inspectable for teaching; a hardened domain API could encapsulate it when uncontrolled mutation becomes a real risk. Request deduplication, durable storage, transport parsing, and cross-thread coordination are outside this example.

## One transaction, one owner

Read [transaction_example.py](../examples/transaction_example.py) alongside [events and transactions](events-and-transactions.md) and [errors and observability](errors-and-observability.md).

`register_batch` creates a batch and its unique label in one SQLite transaction. A duplicate label makes the second write fail, and rollback removes the first write from that attempt. Existing committed data survives. The function refuses to take over a caller's active transaction, so ownership is explicit. The caller owns closing the connection.

This demonstrates database atomicity under the tested sequential failure cases. It does not implement a repository framework, concurrent reservation, distributed transactions, exactly-once delivery, or retry policy. A network call inside this transaction would not become rollback-safe merely because the database rolls back.

## Run and verify

From the skill directory:

```text
python examples/design_example.py
python examples/transaction_example.py
python -m unittest discover -s examples -p "test_*.py" -v
```

[test_examples.py](../examples/test_examples.py) checks invariants, policy substitution, unchanged state on failure, state isolation, paired commit, rollback of a partial write, connection reuse, and transaction ownership. Tests assert observable outcomes. They intentionally do not claim that passing a fake's tests proves a future database adapter correct.
