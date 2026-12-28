"""Running a rule: binding particles from one place, and working out what changes."""

import logging
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import islice
from math import log as natural_log
from typing import Literal as OneOf
from typing import Protocol

from spc.energy import total_energy
from spc.mass import SPARE, Masses
from spc.protein import MAX_INT, MIN_INT, Protein
from spc.rules import (
    BOUND,
    CONSUME,
    CONSUME_ONE,
    Anything,
    Binary,
    Bind,
    Call,
    Equals,
    Expr,
    Literal,
    Make,
    Name,
    Outcome,
    Pattern,
    Rest,
    Rule,
    Shape,
    Spread,
    Unary,
)

log = logging.getLogger(__name__)

# How many particles one enzyme may hold up against its patterns before giving up for the tick.
DEFAULT_TRIES = 10_000

# What each name stands for. A `rest...` name stands for a tuple.
type Values = dict[str, Protein | tuple[Protein, ...]]


class Random(Protocol):
    """Satisfied by `random.Random` and `numpy.random.Generator`."""

    def random(self) -> float: ...


class Failed(Exception):
    """This reaction cannot proceed, so it is abandoned. Normal, not an error in the rule."""


@dataclass(frozen=True, slots=True)
class Reaction:
    """What an enzyme's turn changes. Everything bound is used up for this tick.

    An enzyme that holds its particles takes a turn to bind them, and another to react or to
    release them. `consumed` and `emitted` then include the enzyme, as it changes form.

    Light winding a spring has the same form, though no enzyme takes part.
    """

    bound: tuple[Protein, ...]
    consumed: tuple[Protein, ...]
    emitted: tuple[Protein, ...]
    kind: OneOf["react", "bind", "release", "light"] = "react"


# --- expressions -------------------------------------------------------------------------------


def evaluate(expr: Expr, values: Values, rng: Random) -> Protein:
    match expr:
        case Literal(value):
            return Protein(value)
        case Name(name):
            return _one(values[name])
        case Make(label, children):
            parts: list[Protein] = []
            for child in children:
                if isinstance(child, Spread):
                    parts.extend(_several(values[child.name]))
                else:
                    parts.append(evaluate(child, values, rng))
            return Protein(label, *parts)
        case Binary("==", left, right):
            return Protein(int(evaluate(left, values, rng) == evaluate(right, values, rng)))
        case Binary("!=", left, right):
            return Protein(int(evaluate(left, values, rng) != evaluate(right, values, rng)))
    result = _compute(expr, values, rng)
    if not MIN_INT <= result <= MAX_INT:
        raise Failed(f"{expr} does not fit in 64 bits")
    return Protein(result)


def _one(value: Protein | tuple[Protein, ...]) -> Protein:
    if isinstance(value, tuple):
        raise TypeError("a `rest...` name was used as a single value")
    return value


def _several(value: Protein | tuple[Protein, ...]) -> tuple[Protein, ...]:
    if isinstance(value, Protein):
        raise TypeError("a single value was used as a `rest...` name")
    return value


def integer(expr: Expr, values: Values, rng: Random) -> int:
    value = evaluate(expr, values, rng)
    if not isinstance(value.head, int):
        raise Failed(f"{expr} is {value}, not an integer")
    return value.head


def _compute(expr: Expr, values: Values, rng: Random) -> int:
    match expr:
        case Unary("not", operand):
            return int(integer(operand, values, rng) == 0)
        case Unary("-", operand):
            return -integer(operand, values, rng)
        case Binary("and", left, right):
            return int(bool(integer(left, values, rng) and integer(right, values, rng)))
        case Binary("or", left, right):
            return int(bool(integer(left, values, rng) or integer(right, values, rng)))
        case Binary(operator, left, right):
            return _arithmetic(operator, integer(left, values, rng), integer(right, values, rng))
        case Call(function, arguments):
            numbers = [integer(a, values, rng) for a in arguments]
            match function:
                case "abs":
                    return abs(numbers[0])
                case "min":
                    return min(numbers)
                case "max":
                    return max(numbers)
                case "chance":
                    part, whole = numbers
                    if whole <= 0:
                        raise Failed(f"chance out of {whole}")
                    return int(rng.random() * whole < part)
    raise TypeError(f"cannot evaluate {expr!r}")


def _arithmetic(operator: str, a: int, b: int) -> int:
    match operator:
        case "+":
            return a + b
        case "-":
            return a - b
        case "*":
            return a * b
        case "/":
            if b == 0:
                raise Failed("division by zero")
            quotient = abs(a) // abs(b)
            return quotient if (a < 0) == (b < 0) else -quotient
        case "&":
            return a & b
        case "|":
            return a | b
        case "<":
            return int(a < b)
        case "<=":
            return int(a <= b)
        case ">":
            return int(a > b)
        case ">=":
            return int(a >= b)
    raise TypeError(f"unknown operator {operator!r}")


# --- patterns ----------------------------------------------------------------------------------


def match_pattern(pattern: Pattern, protein: Protein, values: Values, rng: Random) -> Values | None:
    """The values including any new names, or None if the protein doesn't fit."""
    if isinstance(pattern, Shape) and pattern.label != protein.head:
        return None  # the usual case, so skip the copy
    found = dict(values)
    return found if _fits(pattern, protein, found, rng) else None


def _fits(pattern: Pattern, protein: Protein, values: Values, rng: Random) -> bool:
    match pattern:
        case Anything():
            return True
        case Bind(name):
            values[name] = protein
            return True
        case Equals(expr):
            try:
                return evaluate(expr, values, rng) == protein
            except Failed:
                return False  # no such value, so nothing equals it
        case Shape(label, parts):
            children = protein.children
            if protein.head != label:
                return False
            for i, part in enumerate(parts):
                if isinstance(part, Rest):  # always last
                    remaining = children[i:]
                    return part.name is None or (
                        values.setdefault(part.name, remaining) == remaining
                    )
                if i == len(children) or not _fits(part, children[i], values, rng):
                    return False
            return len(children) == len(parts)
    raise TypeError(f"not a pattern: {pattern!r}")


class Place:
    """The particles that meet in one tick. Each can be held by at most one reaction.

    Given `masses`, every reaction here must conserve mass. With `conserve_energy`, none may
    create energy.
    """

    def __init__(
        self,
        particles: Iterable[Protein],
        tries: int = DEFAULT_TRIES,
        masses: Masses | None = None,
        conserve_energy: bool = False,
    ) -> None:
        self.masses = masses
        self.conserve_energy = conserve_energy
        self.particles = tuple(particles)
        self.tries = tries
        self.cut_short: Counter[str] = Counter()  # searches stopped by `tries`, by enzyme name
        self._held = [False] * len(self.particles)
        self._stuck: set[Protein] = set()
        # Where each kind of particle is free, grouped by label.
        self._free: dict[str | int, dict[Protein, list[int]]] = {}
        for position, particle in enumerate(self.particles):
            kinds = self._free.setdefault(particle.head, {})
            kinds.setdefault(particle, []).append(position)

    def find(
        self, enzyme: Protein, patterns: Sequence[Pattern], values: Values, rng: Random
    ) -> tuple[list[int], Values] | None:
        """Hold one free particle for each pattern. Returns their positions and the new values.

        Each pattern tries what is free in random order, going back to try others until every
        pattern fits. If nothing works, nothing is held.
        """
        if enzyme in self._stuck:
            return None
        self._tries_left = self.tries
        self._gave_up = False
        found = self._search(patterns, values, rng)
        if found is None:
            if self._gave_up:
                self.cut_short[str(enzyme.head)] += 1
            else:
                # What is free only shrinks during a tick, so equal enzymes would fail again.
                self._stuck.add(enzyme)
        return found

    def _search(
        self, patterns: Sequence[Pattern], values: Values, rng: Random
    ) -> tuple[list[int], Values] | None:
        if not patterns:
            return [], values
        for position in self._candidates(patterns[0], values, rng):
            if self._tries_left == 0:
                self._gave_up = True
                return None
            self._tries_left -= 1
            found = match_pattern(patterns[0], self.particles[position], values, rng)
            if found is None:
                continue
            self.hold(position)
            rest = self._search(patterns[1:], found, rng)
            if rest is not None:
                return [position, *rest[0]], rest[1]
            self.release(position)
        return None

    def _candidates(self, pattern: Pattern, values: Values, rng: Random) -> Iterator[int]:
        """A free particle of each kind that might fit, in random order.

        Every free particle is equally likely to come first, so a kind with three copies has three
        shares. Each choice is made afresh: were enzymes to share anything, such as an order to try
        things in, those that fail a `when` would tend to repeat each other's choices.
        """
        match pattern:
            case Shape(label):
                kinds = [free for free in self._free.get(label, {}).values() if free]
                if len(kinds) > 1:
                    # Give every particle a random waiting time. The first of n equal ones comes
                    # n times as soon on average.
                    waits = [-natural_log(1 - rng.random()) / len(free) for free in kinds]
                    order = sorted(range(len(kinds)), key=waits.__getitem__)
                    kinds = [kinds[i] for i in order]
            case Equals(expr):
                wanted = evaluate(expr, values, rng)
                free = self._free.get(wanted.head, {}).get(wanted)
                kinds = [free] if free else []
            case _:
                raise TypeError(f"{pattern} cannot stand for a whole particle")
        for free in kinds:
            # Which of several equal ones matters if they are enzymes, as some have had their turn.
            yield free[int(rng.random() * len(free))]

    def balance(
        self, consumed: Iterable[Protein], emitted: Iterable[Protein]
    ) -> tuple[list[int], int]:
        """Check that no energy is created, and make up any difference in mass with spare parts.

        Holds as many as are needed. Returns their positions, and how many to give off instead.
        """
        consumed, emitted = tuple(consumed), tuple(emitted)
        if self.conserve_energy:
            self._check_energy(consumed, emitted)
        if self.masses is None:
            return [], 0
        needed = self.masses.total(emitted) - self.masses.total(consumed)
        if needed <= 0:
            return [], -needed
        spares = self._free.get(SPARE.head, {}).get(SPARE, [])[:needed]
        if len(spares) < needed:
            raise Failed(f"{needed} spare() are needed, and {len(spares)} are free")
        for position in spares:
            self.hold(position)
        return spares, 0

    @staticmethod
    def _check_energy(consumed: Iterable[Protein], emitted: Iterable[Protein]) -> None:
        """Energy may be lost, as heat, but never gained."""
        try:
            gained = total_energy(emitted) - total_energy(consumed)
        except ValueError as problem:
            raise Failed(str(problem)) from None
        if gained > 0:
            raise Failed(f"this would create {gained} units of energy")

    def count_free(self, particle: Protein) -> int:
        return len(self._free.get(particle.head, {}).get(particle, ()))

    def is_held(self, position: int) -> bool:
        return self._held[position]

    def hold(self, position: int) -> None:
        if self._held[position]:
            raise ValueError(f"particle {position} is already held")
        self._held[position] = True
        self._positions(position).remove(position)

    def release(self, position: int) -> None:
        if not self._held[position]:
            raise ValueError(f"particle {position} is not held")
        self._held[position] = False
        self._positions(position).append(position)

    def _positions(self, position: int) -> list[int]:
        particle = self.particles[position]
        return self._free[particle.head][particle]

    def free(self) -> list[Protein]:
        return [p for p, held in zip(self.particles, self._held, strict=True) if not held]


# --- reactions ---------------------------------------------------------------------------------


def activate(
    rules: Mapping[str, Rule], enzyme: Protein, place: Place, rng: Random
) -> Reaction | None:
    """Let an enzyme try to react. It either commits everything or changes nothing.

    The caller must hold the enzyme's own particle, if it is in the place, so that it
    cannot bind itself. Returns None, with every binding released, if nothing happened.
    """
    rule = rule_of(rules, enzyme)
    held: list[int] = []
    reaction = None
    try:
        reaction = _react(rule, enzyme, place, rng, held)
    except Failed as reason:
        log.debug("%s abandoned: %s", enzyme, reason)
    finally:
        if reaction is None:
            for position in held:
                place.release(position)
    return reaction


def rule_of(rules: Mapping[str, Rule], enzyme: Protein) -> Rule:
    rule = rules.get(str(enzyme.head))
    if rule is None:
        raise ValueError(f"{enzyme} is not an enzyme")
    if len(enzyme.children) != len(rule.params):
        raise ValueError(f"{enzyme} should have {len(rule.params)} parameters")
    return rule


def _react(
    rule: Rule, enzyme: Protein, place: Place, rng: Random, held: list[int]
) -> Reaction | None:
    values: Values = dict(zip(rule.params, enzyme.children, strict=True))
    bound = place.find(enzyme, rule.patterns, values, rng)
    if bound is None:
        raise Failed("nothing in the place fits")
    positions, values = bound
    held.extend(positions)
    particles = tuple(place.particles[position] for position in positions)

    if rule.hold is not None:
        if rule.hold.when is not None and not integer(rule.hold.when, values, rng):
            raise Failed("the condition for binding does not hold")
        together = Protein(BOUND, enzyme, *particles)
        return Reaction(particles, (enzyme, *particles), (together,), "bind")

    emitted = emit(_choose(rule, values, rng), values, rng) if rule.outcomes else ()
    consumed, _ = _divide(rule, particles, rng)
    if not emitted and not consumed:
        return None
    spares, surplus = place.balance(consumed, emitted)
    held.extend(spares)
    taken = (SPARE,) * len(spares)
    return Reaction(particles + taken, consumed + taken, emitted + (SPARE,) * surplus)


def _choose(rule: Rule, values: Values, rng: Random) -> Outcome:
    """The first outcome whose condition is true."""
    for outcome in rule.outcomes:
        if outcome.when is None or integer(outcome.when, values, rng):
            return outcome
    raise Failed("no condition holds")


def emit(outcome: Outcome, values: Values, rng: Random) -> tuple[Protein, ...]:
    emitted: list[Protein] = []
    for expr in outcome.emit:
        particle = evaluate(expr, values, rng)
        if particle.is_int:
            raise Failed(f"cannot emit {particle}: an integer is not a particle")
        emitted.append(particle)
    return tuple(emitted)


def _divide(
    rule: Rule, particles: Iterable[Protein], rng: Random
) -> tuple[tuple[Protein, ...], tuple[Protein, ...]]:
    """Which of the bound particles a reaction consumes, and which it leaves."""
    consumed: list[Protein] = []
    left: list[Protein] = []
    remaining = iter(particles)
    for binding in rule.bindings:
        group = list(islice(remaining, len(binding.patterns)))
        if binding.kind == CONSUME:
            consumed.extend(group)
            continue
        if binding.kind == CONSUME_ONE:
            consumed.append(group.pop(int(rng.random() * len(group))))
        left.extend(group)
    return tuple(consumed), tuple(left)


# --- enzymes that hold what they bind ----------------------------------------------------------


def held_values(rules: Mapping[str, Rule], together: Protein, rng: Random) -> Values | None:
    """What each name stands for in a `bound(...)` particle, or None if no enzyme could make it."""
    if together.head != BOUND or not together.children:
        return None
    enzyme, *particles = together.children
    rule = rules.get(str(enzyme.head))
    if rule is None or rule.hold is None or len(enzyme.children) != len(rule.params):
        return None
    if len(particles) != len(rule.patterns):
        return None
    values: Values | None = dict(zip(rule.params, enzyme.children, strict=True))
    for pattern, particle in zip(rule.patterns, particles, strict=True):
        if values is None:
            return None
        values = match_pattern(pattern, particle, values, rng)
    return values


def continue_bound(
    rules: Mapping[str, Rule], together: Protein, place: Place, rng: Random
) -> Reaction | None:
    """Let an enzyme react with what it holds, or release it. None if it goes on holding."""
    values = held_values(rules, together, rng)
    if values is None:
        raise ValueError(f"{together} is not something an enzyme could hold")
    enzyme, *particles = together.children
    rule = rule_of(rules, enzyme)
    try:
        outcome = _choose(rule, values, rng)
        if outcome.release:
            return Reaction((), (together,), together.children, "release")
        _, left = _divide(rule, particles, rng)
        after = (enzyme, *left, *emit(outcome, values, rng))
        spares, surplus = place.balance((together,), after)
    except Failed as reason:
        log.debug("%s stays: %s", together, reason)
        return None
    taken = (SPARE,) * len(spares)
    return Reaction(taken, (together, *taken), after + (SPARE,) * surplus)
