"""Where particles are, and how they move.

Particles meet only in the same place. When everything is `Mixed`, each lands in a place at random
in every tick, so position means nothing. When places are `Connected`, they keep their contents, and
particles step at random to the places next door.
"""

import math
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


# Where each layer sits over the one below, in the hollows between its places. The fourth layer is
# straight above the first. Lengths are in distances between neighbours.
LAYER_SHIFTS = ((0.0, 0.0), (0.5, math.sqrt(3) / 6), (0.0, math.sqrt(3) / 3))


@dataclass(frozen=True)
class Layout:
    """Hexagonal places in rows, and layers of them packed as closely as oranges in a crate.

    Each place touches 6 others in its layer, 3 above and 3 below, all equally far away, so nothing
    favours the directions of the rows as a square grid would. A line is a single row.
    """

    width: int
    height: int = 1
    depth: int = 1

    @property
    def places(self) -> int:
        return self.width * self.height * self.depth

    def _place(self, x: int, y: int, z: int) -> int:
        return (z * self.height + y) * self.width + x

    def _column_row_layer(self, place: int) -> tuple[int, int, int]:
        rest, x = divmod(place, self.width)
        z, y = divmod(rest, self.height)
        return x, y, z

    def position(self, place: int) -> tuple[float, float, float]:
        """The centre of a place. Odd rows are shifted by half a place."""
        x, y, z = self._column_row_layer(place)
        across, along = LAYER_SHIFTS[z % 3]
        return x + y % 2 / 2 + across, y * math.sqrt(3) / 2 + along, z * math.sqrt(2 / 3)

    def neighbours(self, place: int) -> tuple[int, ...]:
        """The places it touches, which are those at a distance of 1."""
        x, y, z = self._column_row_layer(place)
        here = self.position(place)
        near = (
            self._place(i, j, k)
            for k in range(max(z - 1, 0), min(z + 2, self.depth))
            for j in range(max(y - 1, 0), min(y + 2, self.height))
            for i in range(max(x - 1, 0), min(x + 2, self.width))
        )
        return tuple(p for p in near if math.isclose(math.dist(here, self.position(p)), 1))

    def region(
        self,
        x: tuple[int, int] | None = None,
        y: tuple[int, int] | None = None,
        z: tuple[int, int] | None = None,
    ) -> tuple[int, ...]:
        """The places in these columns, rows and layers, counted from 0 and including both ends."""
        spans = []
        for given, size in ((x, self.width), (y, self.height), (z, self.depth)):
            first, last = given or (0, size - 1)
            if not 0 <= first <= last < size:
                raise ValueError(
                    f"does not fit in {self.width} columns, {self.height} rows and "
                    f"{self.depth} layers"
                )
            spans.append(range(first, last + 1))
        columns, rows, layers = spans
        return tuple(self._place(i, j, k) for k in layers for j in rows for i in columns)

    def just_inside(self, region: Sequence[int]) -> tuple[int, ...]:
        """The places of a region that touch one outside it."""
        inside = set(region)
        return tuple(p for p in sorted(inside) if not inside.issuperset(self.neighbours(p)))

    def just_outside(self, region: Sequence[int]) -> tuple[int, ...]:
        """The places that touch a region from outside it."""
        inside = set(region)
        return tuple(sorted({n for p in inside for n in self.neighbours(p)} - inside))


@dataclass(frozen=True)
class Chances:
    """A chance for each label, out of 1,000."""

    others: int  # for labels that aren't listed
    by_label: Mapping[str, int] = field(default_factory=dict)

    @property
    def highest(self) -> int:
        return max(self.others, *self.by_label.values(), 0)

    def of(self, particle: Protein) -> int:
        """Whatever an enzyme holds must come along, so together they have the lowest chance."""
        if particle.head == BOUND:
            return min(map(self.of, particle.children))
        return self.by_label.get(str(particle.head), self.others)


@dataclass(frozen=True)
class Channel:
    """Particles that let others through a membrane beside them, while they are open."""

    is_open: Callable[[Protein], bool]
    passes: Chances  # through each open one


@dataclass(frozen=True)
class Membrane:
    """The boundary around some places. A particle that tries to cross it may be turned back."""

    inside: frozenset[int]
    passes: Chances
    channels: Sequence[Channel] = ()

    def between(self, here: int, there: int) -> bool:
        return (here in self.inside) != (there in self.inside)


# For each membrane, and each kind of channel in it, how many are open in each place beside it.
type OpenChannels = list[list[dict[int, int]]]


class Connected:
    """Places that keep their contents, joined to their neighbours.

    `moves` holds the chance, in one tick, of taking each connection from a place. That chance, and
    those of passing a membrane or a channel, are the same in both directions. So what only moves
    ends up spread evenly, wherever the membranes are.
    """

    def __init__(
        self,
        layout: Layout,
        moves: Chances,
        store: Callable[[], Storage],
        membranes: Sequence[Membrane] = (),
    ) -> None:
        self.layout = layout
        self.places = layout.places
        self.total = 0
        self.stores = [store() for _ in range(self.places)]
        self.contents = Together(self.stores)
        self._moves = moves
        self._neighbours = [layout.neighbours(place) for place in range(self.places)]
        most = max(map(len, self._neighbours))
        if moves.highest * most > 1000:
            raise ValueError(f"with {most} connections, a chance can be at most {1000 // most}")
        self._membranes = membranes
        self._crossed = {  # which membranes lie between two neighbours
            (here, there): crossed
            for here, neighbours in enumerate(self._neighbours)
            for there in neighbours
            if (crossed := [i for i, m in enumerate(membranes) if m.between(here, there)])
        }
        self._beside = [  # the places on either side of each membrane
            sorted({here for (here, _), crossed in self._crossed.items() if i in crossed})
            for i in range(len(membranes))
        ]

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

    def _open_channels(self) -> OpenChannels:
        return [
            [
                {place: self.stores[place].count(channel.is_open) for place in places}
                for channel in membrane.channels
            ]
            for membrane, places in zip(self._membranes, self._beside, strict=True)
        ]

    def _turned_back(
        self,
        particle: Protein,
        here: int,
        there: int,
        open_channels: OpenChannels,
        rng: random.Random,
    ) -> bool:
        for i in self._crossed.get((here, there), ()):
            membrane = self._membranes[i]
            if int(rng.random() * 1000) < membrane.passes.of(particle):
                continue
            # Each open channel at either end is another chance to get through.
            blocked = 1.0
            for channel, count in zip(membrane.channels, open_channels[i], strict=True):
                if number := count[here] + count[there]:
                    blocked *= (1 - channel.passes.of(particle) / 1000) ** number
            if blocked == 1 or rng.random() < blocked:
                return True
        return False

    def move(self, rng: random.Random) -> Mapping[int, list[Protein]]:
        open_channels = self._open_channels()
        found: list[list[Protein]] = [[] for _ in self.stores]
        moved: list[tuple[Protein, int, int]] = []
        for place, store in enumerate(self.stores):
            if not store.total:
                continue
            neighbours = self._neighbours[place]
            for particle in store.shuffled(rng):
                there = place
                if chance := self._moves.of(particle):
                    # Each neighbour has an equal share of the numbers below 1,000.
                    which = int(rng.random() * 1000) // chance
                    if which < len(neighbours) and not self._turned_back(
                        particle, place, neighbours[which], open_channels, rng
                    ):
                        there = neighbours[which]
                        moved.append((particle, place, there))
                found[there].append(particle)
        for particle, place, there in moved:
            self.stores[place].remove(particle)
            self.stores[there].add(particle)
        for particles in found:
            rng.shuffle(particles)  # so that newcomers are not always last
        return {place: particles for place, particles in enumerate(found) if particles}
