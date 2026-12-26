"""Measurements taken from a compartment during a run."""

import random
from dataclasses import dataclass

from spc.protein import Protein
from spc.reactions import match_pattern
from spc.rules import Pattern
from spc.storage import Storage

_UNUSED = random.Random(0)  # patterns cannot contain `chance`


@dataclass(frozen=True, slots=True)
class CountObserver:
    """How many particles fit a pattern."""

    name: str
    pattern: Pattern

    def measure(self, store: Storage) -> int:
        def fits(particle: Protein) -> bool:
            return match_pattern(self.pattern, particle, {}, _UNUSED) is not None

        return store.count(fits)
