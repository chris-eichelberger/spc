"""One well-mixed compartment, and what happens to it in a tick."""

import random
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from spc.protein import MAX_DEPTH, Protein
from spc.reactions import DEFAULT_TRIES, Reaction, Window, activate
from spc.rules import Rule
from spc.storage import Storage


class LimitReached(Exception):
    """The run has grown past a limit, so it should stop."""


@dataclass(frozen=True)
class Limits:
    particles: int = 1_000_000  # in the compartment
    size: int = 1_000  # labels and integers in one particle
    tries: int = DEFAULT_TRIES  # by one enzyme looking for particles in one tick


type Event = tuple[Protein, Reaction]  # an enzyme, and what it did


class Compartment:
    def __init__(
        self,
        rules: Mapping[str, Rule],
        store: Storage,
        window: int,
        rng: random.Random,
        limits: Limits | None = None,
    ) -> None:
        self.rules = rules
        self.store = store
        self.window = window
        self.rng = rng
        self.limits = limits or Limits()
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
        """Sample a window, let its enzymes react, then apply every change at once."""
        events = self.react(self.store.sample(self.window, self.rng))
        for _, reaction in events:
            for particle in reaction.consumed:
                self.store.remove(particle)
        for _, reaction in events:
            for particle in reaction.emitted:
                self.add(particle)
        return events

    def react(self, particles: list[Protein]) -> list[Event]:
        """Give each enzyme one turn, in window order, unless another has already bound it."""
        window = Window(particles, self.limits.tries)
        events: list[Event] = []
        for position, particle in enumerate(particles):
            if particle.head not in self.rules or window.is_held(position):
                continue
            window.hold(position)
            reaction = activate(self.rules, particle, window, self.rng)
            if reaction is None:
                window.release(position)
            else:
                events.append((particle, reaction))
        self.cut_short += window.cut_short
        return events
