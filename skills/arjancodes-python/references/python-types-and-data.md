# Python types and data: choose the boundary first

**Use when:** you are deciding how a Python value enters the system, what invariants it must preserve, and which contract a consumer actually needs. ArjanCodes presents type annotations as communication to readers and static tools, including `Protocol` for structural behavior and `TypedDict` for dictionary shape. A separate set of official examples uses dataclasses, attrs, and Pydantic to express different amounts of constructor behavior. Those are related choices, not interchangeable guarantees. [P06](https://arjancodes.com/blog/how-to-improve-python-code-with-type-hinting/) [P13](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_dataclass.py) [P14](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_attrs.py) [P15](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_pydantic.py)

## Decide what the data must do

1. **Local, already trusted data:** a small tuple, dictionary, or simple dataclass may be enough. Arjan explicitly notes that a class can be unnecessary when its only role is basic storage, while his revised class example uses small dataclasses when names and grouped fields improve the model. This is a choice about clarity and behavior, not a blanket rule against classes. [P04](https://arjancodes.com/blog/best-practices-for-class-design-in-object-oriented-programming/)
2. **A value with an invariant:** the official dataclass commerce example checks price, weight, and tax range in `__post_init__`; it also uses `default_factory` for the mutable product list. That makes validation visible but requires maintaining the checks yourself. The paired attrs example moves validators into field definitions and customizes equality, while the Pydantic version expresses positivity and bounds through model field types and constraints. These are concrete examples of three mechanisms, not evidence that one library always wins. [P13](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_dataclass.py) [P14](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_attrs.py) [P15](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_pydantic.py)
3. **Untrusted external input:** use an explicit runtime parsing or validation step at the boundary. A type annotation alone tells a checker what you intend; it does not check JSON at runtime. Arjan's Pydantic example demonstrates field constraints, and his type-hint article frames hints mainly as support for comprehension and tooling. Choosing a boundary model and then converting it to an internal value is our practical extension of those examples. [P15](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2023/attrs/ecommerce_example_pydantic.py) [P06](https://arjancodes.com/blog/how-to-improve-python-code-with-type-hinting/)

## Type the behavior a consumer uses

If code only calls `send(message)`, describe that operation rather than insisting on an entire service hierarchy. In Arjan's IoT example, `IOTService` accepts devices satisfying a small `Protocol`; its concrete devices need no nominal inheritance from that protocol. His type-hint article describes `Protocol` as a way to capture duck typing for static analysis. `TypedDict`, by contrast, documents known keys and value types in a dictionary; it is not a substitute for parsing an unknown payload. [P16](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2022/protocols_abc/protocol/iot/service.py) [P06](https://arjancodes.com/blog/how-to-improve-python-code-with-type-hinting/)

An abstract base class can still be the right tool when inherited implementation matters. Arjan's custom-collection article distinguishes `collections.abc` mixins, which provide derived collection methods, from a Protocol used only to describe shape. Do not turn “prefer Protocol” into a universal ban on inheritance: the collection case deliberately uses an ABC to obtain behavior. [P07](https://arjancodes.com/blog/best-practices-for-python-custom-collections/)

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class Shipment:
    order_id: str
    destination: str

class LabelWriter(Protocol):
    def write(self, shipment: Shipment) -> str: ...

def prepare_label(shipment: Shipment, writer: LabelWriter) -> str:
    return writer.write(shipment)
```

This original example keeps the internal record small and types the sole operation required of a writer. If `destination` arrives from an API, validate and normalize it before constructing `Shipment`; `frozen=True` itself does not validate an address. The same distinction matters for immutability. An official 2026 example explicitly reassigns a frozen dataclass field (which fails), then appends to a list held by another frozen field (which succeeds). Prefer immutable member types when deep stability is required. [P24](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dataclass/main.py)

## Properties and deeper data-model hooks

A property suits a cheap derived value. For repeated attribute behavior across several fields, Arjan's descriptor lesson shows how `__get__`, `__set__`, and related hooks can centralize conversion; a later code example validates each assignment through one descriptor class. He also cautions that a single property or an ordinary method is usually clearer, especially when assignment may now raise unexpectedly. A 2026 example makes the cost visible by replacing async properties that fetch repeatedly with explicit `load` and `save` operations. [P30](https://arjancodes.com/blog/python-descriptors-for-property-management-and-attribute-access/) [P31](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/descriptors/validated.py) [P34](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/props/with_async.py)

For class-creation hooks, the threshold is higher still: Arjan describes metaclasses as rare tools for specialized class customization. Prefer an ordinary class, function, or explicit registry unless class creation itself is the behavior you must change. This is a narrow selection rule, not a complete account of Python's data model. [P32](https://arjancodes.com/blog/understanding-python-metaclasses-for-advanced-class-customization/)

## When not to add a data abstraction

Do not introduce a Pydantic model for every internal temporary value, or a Protocol for every one-off concrete class. Those are our scope limits, grounded in Arjan's repeated concern that abstractions must solve a real problem. A record with no identity or invariant can stay a tuple or dictionary when names are already clear; a domain object with behavior and lifecycle may deserve a cohesive class. Avoid treating a `TypedDict` or a `frozen` dataclass as security or runtime validation. Check mutable defaults and nested mutable fields, and specify whether validation occurs only at construction or also after mutation. [P08](https://arjancodes.com/blog/effective-use-of-design-patterns-in-software-development/) [P04](https://arjancodes.com/blog/best-practices-for-class-design-in-object-oriented-programming/) [P24](https://github.com/ArjanCodes/examples/blob/be939a5cfa5f970a98a4658756d86cbe70e417a9/2026/dataclass/main.py)

**Related:** [functions and composition](functions-and-composition.md), [design principles](design-principles.md), [architecture boundaries](architecture-boundaries.md), [domain modeling](domain-modeling.md), [testing and refactoring](testing-and-refactoring.md).
