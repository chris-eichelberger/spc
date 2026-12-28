"""Holds particles. The engine uses only the `Storage` interface, so it can be swapped."""

import random
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Protocol

from spc.protein import Protein


class Contents(Protocol):
    """What can be measured."""

    @property
    def total(self) -> int:
        """How many particles there are."""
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


class Storage(Contents, Protocol):
    """What can also be changed."""

    def add(self, particle: Protein, copies: int = 1) -> None: ...

    def remove(self, particle: Protein, copies: int = 1) -> None:
        """Raises ValueError if there are too few."""
        ...

    def shuffled(self, rng: random.Random) -> list[Protein]:
        """Every particle, in random order. They stay in storage."""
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

    def shuffled(self, rng: random.Random) -> list[Protein]:
        particles = list(self._counts.elements())
        rng.shuffle(particles)
        return particles

    def count(self, fits: Callable[[Protein], bool]) -> int:
        return sum(copies for particle, copies in self._counts.items() if fits(particle))

    def minimum(self, value: Callable[[Protein], int | None]) -> int | None:
        return min((v for p in self._counts if (v := value(p)) is not None), default=None)

    def sum(self, value: Callable[[Protein], int | None]) -> int:
        return sum((value(p) or 0) * copies for p, copies in self._counts.items())

    def largest(self, limit: int) -> list[tuple[Protein, int]]:
        return self._counts.most_common(limit)


class Together:
    """Several stores, measured as one."""

    def __init__(self, stores: Sequence[Contents]) -> None:
        self._stores = stores

    @property
    def total(self) -> int:
        return sum(store.total for store in self._stores)

    def count(self, fits: Callable[[Protein], bool]) -> int:
        return sum(store.count(fits) for store in self._stores)

    def minimum(self, value: Callable[[Protein], int | None]) -> int | None:
        found = (store.minimum(value) for store in self._stores)
        return min((v for v in found if v is not None), default=None)

    def sum(self, value: Callable[[Protein], int | None]) -> int:
        return sum(store.sum(value) for store in self._stores)

    def largest(self, limit: int) -> list[tuple[Protein, int]]:
        counts: Counter[Protein] = Counter()
        for store in self._stores:
            counts.update(dict(store.largest(store.total)))
        return counts.most_common(limit)
