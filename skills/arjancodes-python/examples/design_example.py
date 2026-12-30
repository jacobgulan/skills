"""Original design exercise, Python 3.11+. No network or third-party packages.

An instructional in-memory adapter; no cross-thread or durable guarantees.
See references/worked-examples.md for the design decisions and their limits.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class ParcelCount:
    value: int

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value <= 0:
            raise ValueError("Parcel count must be a positive integer")


class Route(Enum):
    VAN = "van"
    FREIGHT = "freight"


class CapacityUnavailable(Exception):
    """The reservation made no change because capacity was insufficient."""


class Capacity(Protocol):
    def reserve(self, route: Route, count: ParcelCount) -> int:
        """Reserve all requested slots and return remaining capacity.

        On CapacityUnavailable, leave capacity unchanged. A concurrent adapter
        must enforce this contract atomically; a pre-check alone is insufficient.
        """
        ...


def standard_route(count: ParcelCount) -> Route:
    """Example business policy: at most three parcels travel by van."""
    return Route.VAN if count.value <= 3 else Route.FREIGHT


@dataclass(frozen=True)
class Allocation:
    route: Route
    parcels: ParcelCount
    remaining: int


def allocate(
    count: ParcelCount,
    capacity: Capacity,
    choose_route: Callable[[ParcelCount], Route] = standard_route,
) -> Allocation:
    route = choose_route(count)
    if not isinstance(route, Route):
        raise ValueError("Routing policy must return a Route")
    remaining = capacity.reserve(route, count)
    return Allocation(route, count, remaining)


@dataclass
class InMemoryCapacity:
    """Single-thread exercise adapter; the instance owns its mutable state."""

    available: dict[Route, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if any(
            not isinstance(route, Route) or type(value) is not int or value < 0
            for route, value in self.available.items()
        ):
            raise ValueError("Capacity must map routes to nonnegative integers")
        self.available = dict(self.available)

    def reserve(self, route: Route, count: ParcelCount) -> int:
        current = self.available.get(route, 0)
        if current < count.value:
            raise CapacityUnavailable(route.value)
        remaining = current - count.value
        self.available[route] = remaining
        return remaining


def main() -> None:
    capacity = InMemoryCapacity({Route.VAN: 5, Route.FREIGHT: 20})
    result = allocate(ParcelCount(2), capacity)
    print(f"Allocated {result.parcels.value} to {result.route.value}; {result.remaining} slots remain")


if __name__ == "__main__":
    main()
