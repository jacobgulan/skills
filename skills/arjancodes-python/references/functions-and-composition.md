# Functions and composition: make variation explicit

**Use when:** one workflow has separable calculations, side effects, or interchangeable behavior, and a class hierarchy is making the change harder to see. Arjan's functional-programming article argues for deterministic functions and reduced mutable state; his checkout refactor splits validation and charging and then passes the variable operations as callables. These are compatible ideas: keep calculations easy to reason about, and give the state-changing step an explicit place. They do not imply that all Python code should be purely functional. [P01](https://arjancodes.com/blog/functional-programming-principles-in-python/) [P02](https://academy.arjancodes.com/blog/python-function-optimization-tips-for-better-code-maintainability)

## Start with responsibilities and inputs

When a function validates several unrelated facts, mutates account state, and emits output, split along operations that can be named, reused, or tested separately. Arjan's checkout example evolves from one long function to focused validators, a charger, and an orchestration function. He then narrows validator inputs from whole objects to the values each check needs. Apply that move where it lowers coupling; do not create a tiny wrapper for every expression merely to increase the function count. [P02](https://academy.arjancodes.com/blog/python-function-optimization-tips-for-better-code-maintainability)

Pure computations are good candidates for this separation because their result depends on the given input. Keep I/O, clock reads, random sources, and mutation visible in the calling workflow. This is our application of the purity and side-effect discussion, reinforced by Arjan's caching example, which caches a deterministic calculation. A mutable global or hidden network call would undermine the same reasoning. [P01](https://arjancodes.com/blog/functional-programming-principles-in-python/) [P03](https://arjancodes.com/blog/python-functools-module-for-code-optimization/)

Generators provide another form of function composition when values can be handled one at a time. Arjan's 2026 log example connects `read_logs`, parsing, filtering, and normalization as iterable stages; the consumer drives evaluation. A companion example slows the consumer to show that a synchronous generator pipeline advances as items are requested. Use this for local streaming transformations when eager lists would add memory use or delay the first result. It does not by itself implement distributed backpressure, retries, or concurrency. [P28](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/generators/02_composition.py) [P29](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/generators/03_backpressure.py)

```python
from collections.abc import Callable
from dataclasses import dataclass

@dataclass(frozen=True)
class Quote:
    subtotal: int
    discount: int

def total_due(quote: Quote) -> int:
    if quote.subtotal < 0 or not 0 <= quote.discount <= quote.subtotal:
        raise ValueError("Expected a nonnegative subtotal and a discount within it")
    return quote.subtotal - quote.discount

def collect_payment(quote: Quote, charge: Callable[[int], None]) -> None:
    charge(total_due(quote))
```

Here `total_due` is a pure calculation, while `collect_payment` marks the effect boundary. The injected `charge` may be a plain function or a callable object. This original example is a small design option, not an ArjanCodes quotation. This example deliberately rejects negative subtotals and discounts outside the subtotal; that is its chosen illustrative business policy. For a real payment operation, input parsing, currency/rounding, failure, and idempotency still need explicit design. [P01](https://arjancodes.com/blog/functional-programming-principles-in-python/) [P02](https://academy.arjancodes.com/blog/python-function-optimization-tips-for-better-code-maintainability)

## Choose the smallest useful form of variation

Python functions are first-class values, so a one-method “strategy” can often be a callable. In the official trading-bot example, the bot receives buy and sell strategies as functions; a `partial` prebinds each threshold so the bot still sees a one-argument callable. The same example directory also contains a closure version. Arjan's `functools` article explains `partial` and `wraps`: use the former to configure a function and the latter to retain metadata when wrapping one. These are mechanisms, not a directive to replace every object with a function. [P11](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/partial_functions/strategy_fn_partial.py) [P03](https://arjancodes.com/blog/python-functools-module-for-code-optimization/)

Prefer a plain function when the variant is one operation and has no evolving state. A closure or `partial` fits fixed configuration. Use an object when it holds cohesive state, multiple related operations, or an invariant that must travel together. Arjan's class-design article explicitly chooses modules for functions without shared object state, yet also advocates small cohesive classes where an object is useful. An official 2026 example expresses simple catalog synchronization options as data passed to a function, avoiding subclasses whose main role would be configuration. These sources support a case-by-case decision rather than a functions-only rule. [P04](https://arjancodes.com/blog/best-practices-for-class-design-in-object-oriented-programming/) [P23](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/oop/03_feature_variation_after.py)

## Compose across independent change points

Arjan's composition lesson shows notification dispatch separated from the different notification senders. The service holds objects with a common sending contract rather than inheriting a specialized service for every channel. A newer pricing example similarly puts fixed and usage-based pricing behind a small `PricingModel` protocol inside a plan. The useful question is whether two concerns can vary independently. If so, pass or store one as a collaborator and keep their contracts narrow. If the subtype truly shares behavior and must satisfy the same lifecycle, inheritance can remain appropriate. [P05](https://arjancodes.com/blog/composition-over-inheritance-in-software-development/) [P25](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/type/04_pricing_composition.py)

**When not to apply:** avoid decorating ordinary calls with hidden I/O, filling every signature with unrelated callbacks, or replacing a coherent stateful object with loose functions and parallel dictionaries. A wrapper changes call semantics and order; `functools.wraps` preserves metadata but does not make a side effect pure. If the workflow has just one stable implementation, leave it direct. These are practical guardrails based on the examples and on Arjan's broader advice to avoid premature indirection. [P03](https://arjancodes.com/blog/python-functools-module-for-code-optimization/) [P08](https://arjancodes.com/blog/effective-use-of-design-patterns-in-software-development/)

**Related:** [Python types and data](python-types-and-data.md), [design patterns](design-patterns.md), [dependency injection](dependency-injection.md), [architecture boundaries](architecture-boundaries.md), [testing and refactoring](testing-and-refactoring.md), [errors and observability](errors-and-observability.md).
