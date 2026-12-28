"""Measurements taken from a compartment during a run."""

import random
from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial
from typing import Protocol

from spc.protein import Protein
from spc.reactions import match_pattern
from spc.rules import Bind, Pattern, Rest, Shape
from spc.storage import Contents

_UNUSED = random.Random(0)  # patterns cannot contain `chance`


class Observer(Protocol):
    @property
    def name(self) -> str: ...

    def measure(self, store: Contents) -> int | None:
        """The measurement, or None if there is nothing to measure."""
        ...


def fits(pattern: Pattern, particle: Protein) -> bool:
    return match_pattern(pattern, particle, {}, _UNUSED) is not None


@dataclass(frozen=True, slots=True)
class CountObserver:
    """How many particles fit a pattern."""

    name: str
    pattern: Pattern

    def measure(self, store: Contents) -> int:
        return store.count(partial(fits, self.pattern))


class _ValueObserver:
    """Reads the integer that a pattern's one named value takes, as in `tour(length, ...)`."""

    def __init__(self, name: str, pattern: Pattern) -> None:
        names = list(_names(pattern))
        if len(names) != 1:
            raise ValueError("give a name to the one value to use, as in tour(length, ...)")
        self.name = name
        self.pattern = pattern
        self._value_name = names[0]

    def value(self, particle: Protein) -> int | None:
        """None if the particle doesn't fit, or the value isn't an integer."""
        found = match_pattern(self.pattern, particle, {}, _UNUSED)
        match found and found[self._value_name]:
            case Protein(head=int(number)):
                return number
        return None


class MinimumObserver(_ValueObserver):
    """The smallest value, or None if nothing fits."""

    def measure(self, store: Contents) -> int | None:
        return store.minimum(self.value)


class SumObserver(_ValueObserver):
    """The values of all the particles that fit, added up."""

    def measure(self, store: Contents) -> int:
        return store.sum(self.value)


def _names(pattern: Pattern | Rest) -> Iterator[str]:
    """The names a pattern gives to single values."""
    match pattern:
        case Bind(name):
            yield name
        case Shape(_, children):
            for child in children:
                yield from _names(child)
