"""The 2009 Java engine's quirks, layered on the real engine. For tests only.

Nothing here is used by the simulator, and the simulator has no hooks for it. It exists to check the
engine against a saved Java run, and can go once Phase 3 has compared old and new results.
The quirks are findings 1-4 in PLAN.md.
"""

import random
from collections import Counter
from collections.abc import Sequence
from typing import override

from spc.engine import Compartment, Event
from spc.language import parse_program
from spc.protein import Protein
from spc.reactions import Place, Random, Values, activate, evaluate
from spc.rules import Bind, Equals, Pattern, Shape
from spc.storage import ExactCounts

# The 2009 Fibonacci program, in today's language.
RULES = """
enzyme decon():
  consume  query(n)
  when     n < 2
  emit     answer(n, n)
  when     n >= 2
  emit     query(n - 1)  query(n - 2)

enzyme recon():
  consume one  answer(n, x)  answer(n + 1, y)
  keep         limit(max_n)
  when         n + 1 < max_n
  emit         answer(n + 2, x + y)
"""

# With prefix matching, asking for 2 could bind 3, and the original then went on with the 3. The
# rule above computes `n + 1` instead, which is the same only when matching is exact. Here
# `second` stands for the number of the answer that was really bound; JavaPlace fills it in.
JAVA_RECON = """
enzyme recon(second):
  consume one  answer(n, x)  answer(n + 1, y)
  keep         limit(max_n)
  when         second < max_n
  emit         answer(second + 1, x + y)
"""


def _bits(n: int) -> list[int]:
    return [i for i in range(n.bit_length() - 1, -1, -1) if n >> i & 1]


def _same(wanted: Protein, found: Protein) -> bool:
    """An integer was its list of set bits, and any number starting with the same bits fitted."""
    if isinstance(wanted.head, int) and isinstance(found.head, int):
        bits = _bits(wanted.head)
        return _bits(found.head)[: len(bits)] == bits
    return wanted == found


def _fits(pattern: Pattern, particle: Protein, values: Values, rng: Random) -> Values | None:
    """Matching with that rule, for the kinds of pattern Fibonacci needs."""
    if not isinstance(pattern, Shape) or pattern.label != particle.head:
        return None
    found = dict(values)
    for part, child in zip(pattern.children, particle.children, strict=True):
        if isinstance(part, Bind):
            found[part.name] = child
        elif not (isinstance(part, Equals) and _same(evaluate(part.expr, found, rng), child)):
            return None
    return found


class JavaStorage(ExactCounts):
    """Samples with replacement, and lets counts go negative."""

    def remove(self, particle: Protein, copies: int = 1) -> None:
        self._counts[particle] -= copies
        self._total -= copies

    def sample(self, size: int, rng: random.Random) -> list[Protein]:
        return rng.choices(list(self._counts), [max(0, n) for n in self._counts.values()], k=size)


class JavaPlace(Place):
    """Failed bindings are never released."""

    def __init__(self, remaining: list[Protein]) -> None:
        super().__init__([])
        self.remaining = remaining  # shared by every enzyme in the tick

    @override
    def find(
        self, enzyme: Protein, patterns: Sequence[Pattern], values: Values, rng: Random
    ) -> tuple[list[int], Values] | None:
        """Each pattern takes the first particle that fits, with no second try."""
        first = len(self.particles)
        for pattern in patterns:
            found = self._take_first(pattern, values, rng)
            if found is None:
                return None
            values = found
        return list(range(first, len(self.particles))), values

    def _take_first(self, pattern: Pattern, values: Values, rng: Random) -> Values | None:
        for i, particle in enumerate(self.remaining):
            found = _fits(pattern, particle, values, rng)
            if found is not None:
                del self.remaining[i]
                self.particles += (particle,)  # what this enzyme has bound
                if "second" in values and particle.head == "answer":
                    found["second"] = particle.children[0]
                return found
        return None

    def release(self, position: int) -> None:
        pass


def _discard(items: list[Protein], particle: Protein) -> None:
    if particle in items:
        items.remove(particle)


class WindowCompartment(Compartment):
    """Looks at one window of 100 particles in each tick, as in 2009, but without the quirks."""

    def sample(self) -> list[Protein]:
        return self.store.shuffled(self.rng)[:100]

    @override
    def tick(self) -> list[Event]:
        events = self.react(self.sample())
        self.apply(events)
        return events


class JavaCompartment(WindowCompartment):
    @override
    def sample(self) -> list[Protein]:
        assert isinstance(self.store, JavaStorage)
        return self.store.sample(100, self.rng)

    @override
    def react(self, particles: list[Protein]) -> list[Event]:
        free = list(particles)
        events: list[Event] = []
        for particle in particles:  # including any that are already consumed
            _discard(free, particle)
            place = JavaPlace(free)
            if is_enzyme := particle.head in self.rules:
                reaction = activate(self.rules, particle, place, self.rng)
                if reaction is not None:
                    events.append((particle, reaction))
            free.append(particle)  # may bring a consumed particle back
            for used in [*place.particles, *([particle] if is_enzyme else [])]:
                _discard(free, used)  # a second time
        return events


def run_fibonacci(seed: int, ticks: list[int], java: bool) -> list[Counter[str]]:
    """Counts by particle at each of `ticks`, starting as the saved run did."""
    make, store = (JavaCompartment, JavaStorage()) if java else (WindowCompartment, ExactCounts())
    rules, recon = parse_program(RULES), Protein("recon")
    if java:
        rules, recon = rules | parse_program(JAVA_RECON), Protein("recon", 0)
    compartment = make(rules, store, 1, random.Random(seed))
    for particle in (Protein("query", 5), Protein("limit", 5), Protein("decon"), recon):
        compartment.add(particle, 1000)
    results = []
    for tick in range(1, max(ticks) + 1):
        compartment.tick()
        if tick in ticks:
            results.append(Counter({str(p): n for p, n in store.largest(10**6)}))
    return results


def run_kinetics(seed: int, substrate: int) -> int:
    """Reactions in 11 ticks, when 1,000 `decon` meet only query(0), which they can turn once."""
    compartment = JavaCompartment(parse_program(RULES), JavaStorage(), 1, random.Random(seed))
    compartment.add(Protein("decon"), 1000)
    compartment.add(Protein("query", 0), substrate)
    return sum(len(compartment.tick()) for _ in range(11))
