"""What happens in a tick: particles move, then react with what is in the same place.

This is the reference, written to be read. `spc.fast` does the same, faster.
"""

import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from spc.energy import SLACK, WOUND, total_energy
from spc.mass import Masses
from spc.protein import MAX_DEPTH, Protein
from spc.reactions import DEFAULT_TRIES, Place, Reaction, activate, continue_bound
from spc.rules import BOUND, Rule
from spc.space import Connected, Space
from spc.storage import Contents


class LimitReached(Exception):
    """The run has grown past a limit, so it should stop."""


@dataclass(frozen=True)
class Limits:
    particles: int = 1_000_000  # in the compartment
    size: int = 1_000  # labels and integers in one particle
    tries: int = DEFAULT_TRIES  # by one enzyme looking for particles in one tick


def complaint(particle: Protein, limits: Limits) -> str | None:
    """Why a particle is too large, if it is."""
    if particle.size > limits.size:
        shown = f"{str(particle)[:60]}..." if particle.depth <= MAX_DEPTH else particle.head
        return (
            f"a particle has {particle.size:,} parts, above the limit of {limits.size:,}: {shown}"
        )
    if particle.depth > MAX_DEPTH:
        return f"a {particle.head} particle is nested more than {MAX_DEPTH} deep"
    return None


def crowded(last: Protein, limits: Limits) -> str:
    return (
        f"there would be more than {limits.particles:,} particles; the last to be added was {last}"
    )


class Engine(Protocol):
    """What a simulation needs from the volume it runs. `spc.fast` has another."""

    masses: Masses | None
    conserve_energy: bool
    absorbed: int  # energy that light has added
    heat: int  # energy that reactions have lost
    cut_short: Counter[str]  # searches stopped by `limits.tries`

    @property
    def store(self) -> Contents:
        """Everything there is, wherever it is."""
        ...

    def within(self, places: Sequence[int]) -> Contents:
        """What is in these places."""
        ...

    def by_place(self, fits: Callable[[Protein], bool]) -> list[int]:
        """How many particles pass a test, in each place."""
        ...

    def add(
        self, particle: Protein, copies: int = 1, among: Sequence[int] | None = None
    ) -> None: ...

    def advance(self) -> Counter[str]:
        """Run for one tick. Returns how many times each enzyme reacted."""
        ...


type Event = tuple[Protein, Reaction]  # what acted, and what it did


class Compartment:
    """A fixed volume, thought of as a number of equal places.

    In each tick every particle moves as its `space` allows, and can then react only with what is in
    the same place. The more particles there are, the more often they meet.
    """

    def __init__(
        self,
        rules: Mapping[str, Rule],
        space: Space,
        rng: random.Random,
        limits: Limits | None = None,
        masses: Masses | None = None,
        *,
        conserve_energy: bool = False,
        light: int = 0,
    ) -> None:
        self.rules = rules
        self.space = space
        self.rng = rng
        self.limits = limits or Limits()
        self.masses = masses  # if given, every reaction must conserve mass
        self.conserve_energy = conserve_energy  # if true, only light may add any
        self.light = light  # packets in each tick
        self.absorbed = 0  # energy that light has added
        self.heat = 0  # energy that reactions have lost
        self.cut_short: Counter[str] = Counter()  # searches stopped by `limits.tries`

    @property
    def store(self) -> Contents:
        """Everything there is, wherever it is."""
        return self.space.contents

    def add(self, particle: Protein, copies: int = 1, among: Sequence[int] | None = None) -> None:
        """Put each copy in one of these places at random, or in any place."""
        if problem := complaint(particle, self.limits):
            raise LimitReached(problem)
        if self.space.total + copies > self.limits.particles:
            raise LimitReached(crowded(particle, self.limits))
        self.space.add(particle, copies, among, self.rng)

    def within(self, places: Sequence[int]) -> Contents:
        assert isinstance(self.space, Connected)
        return self.space.within(places)

    def by_place(self, fits: Callable[[Protein], bool]) -> list[int]:
        assert isinstance(self.space, Connected)  # otherwise particles are nowhere in particular
        return [store.count(fits) for store in self.space.stores]

    def advance(self) -> Counter[str]:
        """Run for one tick. Returns how many times each enzyme reacted.

        Binding and letting go are not reactions.
        """
        return Counter(
            str((acting.children[0] if acting.head == BOUND else acting).head)
            for acting, reaction in self.tick()
            if reaction.kind == "react"
        )

    def tick(self) -> list[Event]:
        """Move the particles, let the enzymes react, then apply every change at once.

        Packets of light land in places at random too. Those that find nothing to do are wasted.
        """
        places = self.space.move(self.rng)
        light = Counter(int(self.rng.random() * self.space.places) for _ in range(self.light))
        happened = {
            where: self.react(particles, light[where]) for where, particles in places.items()
        }
        self.apply(happened)
        events = [event for local in happened.values() for event in local]
        if self.conserve_energy:
            self._account(events)
        return events

    def apply(self, happened: Mapping[int, list[Event]]) -> None:
        """Make the changes in each place. What a reaction makes appears where it happened."""
        for where, events in happened.items():
            for _, reaction in events:
                for particle in reaction.consumed:
                    self.space.remove(particle, where)
        for where, events in happened.items():
            for _, reaction in events:
                for particle in reaction.emitted:
                    self.add(particle, among=(where,))

    def _account(self, events: list[Event]) -> None:
        for _, reaction in events:
            gained = total_energy(reaction.emitted) - total_energy(reaction.consumed)
            if reaction.kind == "light":
                self.absorbed += gained
            else:
                self.heat -= gained

    def react(self, particles: list[Protein], light: int = 0) -> list[Event]:
        """Give each enzyme in one place a turn, unless another has already bound it.

        Then each packet of light winds one slack spring, if any is left free.
        """
        place = Place(particles, self.limits.tries, self.masses, self.conserve_energy)
        events: list[Event] = []
        for position, particle in enumerate(particles):
            is_bound = particle.head == BOUND
            if place.is_held(position) or not (is_bound or particle.head in self.rules):
                continue
            place.hold(position)
            if is_bound:
                reaction = continue_bound(self.rules, particle, place, self.rng)
            else:
                reaction = activate(self.rules, particle, place, self.rng)
            if reaction is None:
                place.release(position)
            else:
                events.append((particle, reaction))
        wound = min(light, place.count_free(SLACK))
        events += [(SLACK, Reaction((), (SLACK,), (WOUND,), "light"))] * wound
        self.cut_short += place.cut_short
        return events
