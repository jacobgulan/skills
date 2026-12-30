# Dependency injection: separate construction from use

**Use when:** a service creates its own database or client, tests need to avoid external effects, or the same behavior must run with different collaborators. Start with a visible construction point and pass the collaborator the consumer actually needs.

**Direct teaching.** ArjanCodes defines dependency injection (DI) as giving a component its collaborators from outside rather than hardcoding their creation inside it. His article shows constructor and method injection: a constructor dependency belongs to the object's ongoing behavior, while a method dependency can vary per operation. It also calls attention to resource lifetimes and scopes in larger applications. [D02](https://arjancodes.com/blog/python-dependency-injection-best-practices/) An official `2025/di` code set contrasts a pipeline with hardcoded loading and export with manually supplied loader, transformer, and exporter; it then shows a small container and a FastAPI provider as additional wiring mechanisms. [D14](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/di)

**Distinguish the two decisions.** DI answers **who creates and supplies the collaborator?** Dependency inversion (DIP) answers **what does the consumer depend on?** A constructor that accepts a concrete `CsvReader` uses DI but remains coupled to that type. A use case that accepts a small `Reader` contract and receives a `CsvReader` at the edge combines DI and DIP. ArjanCodes' dependency-inversion article replaces a concrete email sender with a sender contract and then injects email or SMS implementations. [D03](https://arjancodes.com/blog/dependency-inversion-principle-in-python-programming/) The SOLID article applies the same idea to an authorizer. [D01](https://www.arjancodes.com/blog/solid-principles-in-python-programming/) A formal ABC or Protocol is optional until it clarifies a real contract; DI itself does not require one. That last distinction is our implementation guidance from the examples.

**Decision procedure.**

1. Identify a collaborator that performs an effect or varies independently of the consumer. If the code creates it within business logic, move construction to the program entry point, route, job handler, or framework provider. The official manual-wiring example does exactly this in `main()`. [D14](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/di)
2. Decide its lifetime. Supply a stable collaborator through a constructor. Supply a per-call selection through a function or method argument. These choices convey different semantics; the DI article explains both. [D02](https://arjancodes.com/blog/python-dependency-injection-best-practices/)
3. Define only the behavior the consumer uses. If multiple implementations or a significant architecture boundary exists, use a narrow Protocol, ABC, or callable. ArjanCodes' image-filter variants show these forms as alternative ways to express one extension seam. [D13](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/abstraction)
4. Wire at one visible entry point. For a small graph, explicit constructor calls are enough. Consider a container or framework provider when object creation, lifecycle, and scoping become repetitive; both are demonstrated in the same official example set. This is a choice about wiring complexity, not an instruction to install a DI framework. [D14](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/di)
5. Verify the seam with a simple substitute and an integration check. A fake can show business decisions without network or database access, while a separate test of the concrete adapter confirms the real binding. ArjanCodes highlights injecting mocks or stubs for isolated tests. [D02](https://arjancodes.com/blog/python-dependency-injection-best-practices/)

**Compact original example (our application).**

```python
from collections.abc import Callable

def send_receipt(order_id: str, deliver: Callable[[str], None]) -> None:
    deliver(f"Receipt for {order_id}")

class EmailClient:
    def send(self, message: str) -> None:
        print(message)  # Stand-in for an external service

def main() -> None:
    sender = EmailClient()
    send_receipt("A42", sender.send)
```

Here `send_receipt` receives behavior; `main` chooses the sender. A test can pass `messages.append`. If delivery later needs retries, status, and scheduling, replace the callable with a purpose-specific interface. The callable is an original example of our lightest-seam advice, consistent with the official callable variant and functional report variant. [D13](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/abstraction) [D19](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/solid)

**Cross-source synthesis.** What architects call the *composition root* is the place that selects concrete implementations and assembles the graph. The manual `main()` in `2025/di` and the FastAPI endpoint in `2026/ports` visibly do that, though those sources do not mandate one literal `container.py` file. [D14](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2025/di) [D15](https://github.com/ArjanCodes/examples/tree/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/ports)

**When not to apply:** avoid injecting immutable values or local helpers solely to satisfy a rule. Avoid a global service locator that hides dependencies. Avoid a container whose registration strings and scopes are harder to follow than direct construction. A collaborator holding a transaction, request identity, file handle, or cache needs an explicit lifetime; reusing it across requests by accident can cause correctness or isolation problems. The DI article discusses scope and lifecycle, but does not specify a universal lifetime policy. [D02](https://arjancodes.com/blog/python-dependency-injection-best-practices/)

**Failure modes:** constructing the concrete dependency inside the use case after defining a Protocol; an injected interface much broader than its consumer; confusing testability with permission to mock every internal function; request-scoped resources stored in a singleton; a wiring layer that conceals which implementation runs. Start with a visible graph and make each added abstraction earn its cost. [D07](https://www.arjancodes.com/blog/effective-use-of-design-patterns-in-software-development/)

**Related:** [Design principles](design-principles.md) · [Architecture boundaries](architecture-boundaries.md) · [Functions and composition](functions-and-composition.md) · [Testing and refactoring](testing-and-refactoring.md) · [Project tooling](project-tooling.md).
