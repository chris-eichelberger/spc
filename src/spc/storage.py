"""What a compartment holds. The engine uses only the `Storage` interface, so it can be swapped."""

import random
from collections import Counter
from collections.abc import Callable
from typing import Protocol

from spc.protein import Protein


class Storage(Protocol):
    @property
    def total(self) -> int:
        """How many particles there are."""
        ...

    def add(self, particle: Protein, copies: int = 1) -> None: ...

    def remove(self, particle: Protein, copies: int = 1) -> None:
        """Raises ValueError if there are too few."""
        ...

    def sample(self, size: int, rng: random.Random) -> list[Protein]:
        """Up to `size` particles in random order, without replacement. They stay in storage."""
        ...

    def count(self, fits: Callable[[Protein], bool]) -> int:
        """How many particles pass a test."""
        ...

    def minimum(self, value: Callable[[Protein], int | None]) -> int | None:
        """The smallest value of any particle, leaving out those whose value is None."""
        ...

    def sum(self, value: Callable[[Protein], int | None]) -> int:
        """The values of all particles added up, leaving out those whose value is None."""
        ...

    def largest(self, limit: int) -> list[tuple[Protein, int]]:
        """The most common kinds of particle, with their counts, most common first."""
        ...


class ExactCounts:
    """One entry and one count for each kind of particle present. Loses nothing."""

    def __init__(self) -> None:
        self._counts: Counter[Protein] = Counter()
        self._total = 0

    @property
    def total(self) -> int:
        return self._total

    def add(self, particle: Protein, copies: int = 1) -> None:
        if copies < 0:
            raise ValueError(f"cannot add {copies} copies")
        if copies:
            self._counts[particle] += copies
            self._total += copies

    def remove(self, particle: Protein, copies: int = 1) -> None:
        present = self._counts[particle]
        if not 0 <= copies <= present:
            raise ValueError(f"cannot remove {copies} copies of {particle}: there are {present}")
        if copies == present:
            del self._counts[particle]
        else:
            self._counts[particle] = present - copies
        self._total -= copies

    def sample(self, size: int, rng: random.Random) -> list[Protein]:
        size = min(size, self._total)
        return rng.sample(list(self._counts), size, counts=list(self._counts.values()))

    def count(self, fits: Callable[[Protein], bool]) -> int:
        return sum(copies for particle, copies in self._counts.items() if fits(particle))

    def minimum(self, value: Callable[[Protein], int | None]) -> int | None:
        return min((v for p in self._counts if (v := value(p)) is not None), default=None)

    def sum(self, value: Callable[[Protein], int | None]) -> int:
        return sum((value(p) or 0) * copies for p, copies in self._counts.items())

    def largest(self, limit: int) -> list[tuple[Protein, int]]:
        return self._counts.most_common(limit)
