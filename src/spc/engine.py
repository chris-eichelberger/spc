"""One well-mixed compartment, and what happens to it in a tick."""

import random
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from spc.energy import SLACK, WOUND, total_energy
from spc.mass import Masses
from spc.protein import MAX_DEPTH, Protein
from spc.reactions import DEFAULT_TRIES, Place, Reaction, activate, continue_bound
from spc.rules import BOUND, Rule
from spc.storage import Storage


class LimitReached(Exception):
    """The run has grown past a limit, so it should stop."""


@dataclass(frozen=True)
class Limits:
    particles: int = 1_000_000  # in the compartment
    size: int = 1_000  # labels and integers in one particle
    tries: int = DEFAULT_TRIES  # by one enzyme looking for particles in one tick


type Event = tuple[Protein, Reaction]  # what acted, and what it did


class Compartment:
    """A fixed volume, thought of as a number of equal places.

    Particles move about freely, so in each tick every one of them lands in a place at random. It
    can react only with what is there. The more particles there are, the more often they meet.
    """

    def __init__(
        self,
        rules: Mapping[str, Rule],
        store: Storage,
        places: int,
        rng: random.Random,
        limits: Limits | None = None,
        masses: Masses | None = None,
        *,
        conserve_energy: bool = False,
        light: int = 0,
    ) -> None:
        self.rules = rules
        self.store = store
        self.places = places
        self.rng = rng
        self.limits = limits or Limits()
        self.masses = masses  # if given, every reaction must conserve mass
        self.conserve_energy = conserve_energy  # if true, only light may add any
        self.light = light  # packets in each tick
        self.absorbed = 0  # energy that light has added
        self.heat = 0  # energy that reactions have lost
        self.cut_short: Counter[str] = Counter()  # searches stopped by `limits.tries`

    def add(self, particle: Protein, copies: int = 1) -> None:
        if particle.size > self.limits.size:
            shown = f"{str(particle)[:60]}..." if particle.depth <= MAX_DEPTH else particle.head
            raise LimitReached(
                f"a particle has {particle.size:,} parts, above the limit of "
                f"{self.limits.size:,}: {shown}"
            )
        if particle.depth > MAX_DEPTH:
            raise LimitReached(f"a {particle.head} particle is nested more than {MAX_DEPTH} deep")
        if self.store.total + copies > self.limits.particles:
            raise LimitReached(
                f"there would be more than {self.limits.particles:,} particles; "
                f"the last to be added was {particle}"
            )
        self.store.add(particle, copies)

    def tick(self) -> list[Event]:
        """Scatter the particles, let the enzymes react, then apply every change at once.

        Packets of light land in places at random too. Those that find nothing to do are wasted.
        """
        places: dict[int, list[Protein]] = {}
        for particle in self.store.shuffled(self.rng):
            places.setdefault(int(self.rng.random() * self.places), []).append(particle)
        light = Counter(int(self.rng.random() * self.places) for _ in range(self.light))
        events = [
            event
            for where, particles in places.items()
            for event in self.react(particles, light[where])
        ]
        self.apply(events)
        if self.conserve_energy:
            self._account(events)
        return events

    def apply(self, events: list[Event]) -> None:
        for _, reaction in events:
            for particle in reaction.consumed:
                self.store.remove(particle)
        for _, reaction in events:
            for particle in reaction.emitted:
                self.add(particle)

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
