"""Where particles are, and how they move.

Particles meet only in the same place. When everything is `Mixed`, each lands in a place at random
in every tick, so position means nothing. When places are `Connected`, they keep their contents, and
particles step at random to the places next door.
"""

import random
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from spc.protein import Protein
from spc.rules import BOUND
from spc.storage import Contents, Storage, Together


class Space(Protocol):
    @property
    def places(self) -> int: ...

    @property
    def total(self) -> int:
        """How many particles there are."""
        ...

    @property
    def contents(self) -> Contents:
        """Everything, wherever it is."""
        ...

    def add(
        self, particle: Protein, copies: int, among: Sequence[int] | None, rng: random.Random
    ) -> None:
        """Put each copy in one of these places at random, or in any place."""
        ...

    def remove(self, particle: Protein, where: int) -> None: ...

    def move(self, rng: random.Random) -> Mapping[int, list[Protein]]:
        """Move everything for one tick. Returns what is in each place, in random order."""
        ...


class Mixed:
    """Well mixed. Particles forget where they were, so only one store is needed."""

    def __init__(self, store: Storage, places: int) -> None:
        self.contents = store
        self.places = places

    @property
    def total(self) -> int:
        return self.contents.total

    def add(  # the last two are part of the interface, but make no difference here
        self,
        particle: Protein,
        copies: int,
        among: Sequence[int] | None,  # noqa: ARG002
        rng: random.Random,  # noqa: ARG002
    ) -> None:
        self.contents.add(particle, copies)

    def remove(self, particle: Protein, where: int) -> None:  # noqa: ARG002
        self.contents.remove(particle)

    def move(self, rng: random.Random) -> Mapping[int, list[Protein]]:
        found: dict[int, list[Protein]] = {}
        for particle in self.contents.shuffled(rng):
            found.setdefault(int(rng.random() * self.places), []).append(particle)
        return found


@dataclass(frozen=True)
class Layout:
    """Places in rows. Each connects to those beside, above and below it. A line is one row."""

    width: int
    height: int = 1

    @property
    def places(self) -> int:
        return self.width * self.height

    def neighbours(self, place: int) -> tuple[int, ...]:
        y, x = divmod(place, self.width)
        beside = [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
        return tuple(
            j * self.width + i for i, j in beside if 0 <= i < self.width and 0 <= j < self.height
        )

    def region(self, x: tuple[int, int], y: tuple[int, int] | None = None) -> tuple[int, ...]:
        """The places in these columns and rows, counted from 0 and including both ends."""
        first, last = y or (0, self.height - 1)
        if not (0 <= x[0] <= x[1] < self.width and 0 <= first <= last < self.height):
            raise ValueError(f"does not fit in {self.width} by {self.height} places")
        return tuple(
            j * self.width + i for j in range(first, last + 1) for i in range(x[0], x[1] + 1)
        )


@dataclass(frozen=True)
class Movement:
    """How likely a particle is, in one tick, to take each connection from its place.

    The chances are out of 1,000, and go by the particle's label. They are the same in both
    directions, so what only moves ends up spread evenly.
    """

    others: int  # for labels that aren't listed
    by_label: Mapping[str, int] = field(default_factory=dict)

    def of(self, particle: Protein) -> int:
        if particle.head == BOUND:  # as fast as its slowest part
            return min(map(self.of, particle.children))
        return self.by_label.get(str(particle.head), self.others)


class Connected:
    """Places that keep their contents, joined to their neighbours."""

    def __init__(self, layout: Layout, movement: Movement, store: Callable[[], Storage]) -> None:
        self.layout = layout
        self.places = layout.places
        self.total = 0
        self.stores = [store() for _ in range(self.places)]
        self.contents = Together(self.stores)
        self._movement = movement
        self._neighbours = [layout.neighbours(place) for place in range(self.places)]
        most = max(map(len, self._neighbours))
        if max(movement.others, *movement.by_label.values(), 0) * most > 1000:
            raise ValueError(f"with {most} connections, a chance can be at most {1000 // most}")

    def within(self, places: Sequence[int]) -> Contents:
        return Together([self.stores[place] for place in places])

    def add(
        self, particle: Protein, copies: int, among: Sequence[int] | None, rng: random.Random
    ) -> None:
        among = range(self.places) if among is None else among
        if len(among) == 1:
            self.stores[among[0]].add(particle, copies)
        else:
            for _ in range(copies):
                self.stores[among[int(rng.random() * len(among))]].add(particle)
        self.total += copies

    def remove(self, particle: Protein, where: int) -> None:
        self.stores[where].remove(particle)
        self.total -= 1

    def move(self, rng: random.Random) -> Mapping[int, list[Protein]]:
        found: list[list[Protein]] = [[] for _ in self.stores]
        moved: list[tuple[Protein, int, int]] = []
        for place, store in enumerate(self.stores):
            if not store.total:
                continue
            neighbours = self._neighbours[place]
            for particle in store.shuffled(rng):
                there = place
                if chance := self._movement.of(particle):
                    # Each neighbour has an equal share of the numbers below 1,000.
                    which = int(rng.random() * 1000) // chance
                    if which < len(neighbours):
                        there = neighbours[which]
                        moved.append((particle, place, there))
                found[there].append(particle)
        for particle, place, there in moved:
            self.stores[place].remove(particle)
            self.stores[there].add(particle)
        for particles in found:
            rng.shuffle(particles)  # so that newcomers are not always last
        return {place: particles for place, particles in enumerate(found) if particles}
