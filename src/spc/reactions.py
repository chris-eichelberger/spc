"""Running a rule: binding particles from a window, and working out what changes."""

import logging
from bisect import bisect_left, insort
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import islice
from typing import Protocol

from spc.protein import MAX_INT, MIN_INT, Protein
from spc.rules import (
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
    """What a successful reaction changes. Everything bound is used up for this tick."""

    bound: tuple[Protein, ...]
    consumed: tuple[Protein, ...]
    emitted: tuple[Protein, ...]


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


def _integer(expr: Expr, values: Values, rng: Random) -> int:
    value = evaluate(expr, values, rng)
    if not isinstance(value.head, int):
        raise Failed(f"{expr} is {value}, not an integer")
    return value.head


def _compute(expr: Expr, values: Values, rng: Random) -> int:
    match expr:
        case Unary("not", operand):
            return int(_integer(operand, values, rng) == 0)
        case Unary("-", operand):
            return -_integer(operand, values, rng)
        case Binary("and", left, right):
            return int(bool(_integer(left, values, rng) and _integer(right, values, rng)))
        case Binary("or", left, right):
            return int(bool(_integer(left, values, rng) or _integer(right, values, rng)))
        case Binary(operator, left, right):
            return _arithmetic(operator, _integer(left, values, rng), _integer(right, values, rng))
        case Call(function, arguments):
            numbers = [_integer(a, values, rng) for a in arguments]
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


class Window:
    """The particles sampled for one tick. Each can be held by at most one reaction."""

    def __init__(self, particles: Iterable[Protein], tries: int = DEFAULT_TRIES) -> None:
        self.particles = tuple(particles)
        self.tries = tries
        self.cut_short: Counter[str] = Counter()  # searches stopped by `tries`, by enzyme name
        self._held = [False] * len(self.particles)
        self._stuck: set[Protein] = set()
        # Where each kind of particle is free, in order, grouped by label.
        self._free: dict[str | int, dict[Protein, list[int]]] = {}
        for position, particle in enumerate(self.particles):
            kinds = self._free.setdefault(particle.head, {})
            kinds.setdefault(particle, []).append(position)

    def find(
        self, enzyme: Protein, patterns: Sequence[Pattern], values: Values, rng: Random
    ) -> tuple[list[int], Values] | None:
        """Hold one free particle for each pattern. Returns their positions and the new values.

        The search starts at a random place and goes round from there, trying other particles until
        every pattern fits. If nothing works, nothing is held.
        """
        if enzyme in self._stuck:
            return None
        # If equal enzymes all made the same choice, one false `when` would stop them all.
        self._start = int(rng.random() * len(self.particles))
        self._tries_left = self.tries
        self._gave_up = False
        found = self._search(patterns, values, rng)
        if found is None:
            # What is free only shrinks during a tick, so equal enzymes would fail again.
            self._stuck.add(enzyme)
            if self._gave_up:
                self.cut_short[str(enzyme.head)] += 1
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

    def _candidates(self, pattern: Pattern, values: Values, rng: Random) -> list[int]:
        """The next free particle of each kind that might fit, going round from the start."""
        match pattern:
            case Shape(label):
                kinds = self._free.get(label, {}).values()
                following = [self._next(positions) for positions in kinds if positions]
                return sorted(following, key=lambda p: (p < self._start, p))
            case Equals(expr):
                wanted = evaluate(expr, values, rng)
                positions = self._free.get(wanted.head, {}).get(wanted)
                return [self._next(positions)] if positions else []
        raise TypeError(f"{pattern} cannot stand for a whole particle")

    def _next(self, positions: list[int]) -> int:
        """The first of these positions at or after the start, or else the first of all."""
        return positions[bisect_left(positions, self._start) % len(positions)]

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
        insort(self._positions(position), position)

    def _positions(self, position: int) -> list[int]:
        particle = self.particles[position]
        return self._free[particle.head][particle]

    def free(self) -> list[Protein]:
        return [p for p, held in zip(self.particles, self._held, strict=True) if not held]


# --- reactions ---------------------------------------------------------------------------------


def activate(
    rules: Mapping[str, Rule], enzyme: Protein, window: Window, rng: Random
) -> Reaction | None:
    """Let an enzyme try to react. It either commits everything or changes nothing.

    The caller must hold the enzyme's own particle, if it is in the window, so that it
    cannot bind itself. Returns None, with every binding released, if nothing happened.
    """
    rule = rules.get(str(enzyme.head))
    if rule is None:
        raise ValueError(f"{enzyme} is not an enzyme")
    if len(enzyme.children) != len(rule.params):
        raise ValueError(f"{enzyme} should have {len(rule.params)} parameters")

    held: list[int] = []
    reaction = None
    try:
        reaction = _react(rule, enzyme, window, rng, held)
    except Failed as reason:
        log.debug("%s abandoned: %s", enzyme, reason)
    finally:
        if reaction is None:
            for position in held:
                window.release(position)
    return reaction


def _react(
    rule: Rule, enzyme: Protein, window: Window, rng: Random, held: list[int]
) -> Reaction | None:
    values: Values = dict(zip(rule.params, enzyme.children, strict=True))
    patterns = [p for binding in rule.bindings for p in binding.patterns]
    bound = window.find(enzyme, patterns, values, rng)
    if bound is None:
        raise Failed("nothing in the window fits")
    positions, values = bound
    held.extend(positions)
    particles = [window.particles[position] for position in positions]

    emitted: list[Protein] = []
    if rule.outcomes:
        for outcome in rule.outcomes:
            if outcome.when is None or _integer(outcome.when, values, rng):
                break
        else:
            raise Failed("no condition holds")
        for expr in outcome.emit:
            particle = evaluate(expr, values, rng)
            if particle.is_int:
                raise Failed(f"cannot emit {particle}: an integer is not a particle")
            emitted.append(particle)

    consumed: list[Protein] = []
    remaining = iter(particles)
    for binding in rule.bindings:
        group = list(islice(remaining, len(binding.patterns)))
        if binding.kind == CONSUME:
            consumed.extend(group)
        elif binding.kind == CONSUME_ONE:
            consumed.append(group[int(rng.random() * len(group))])

    if not emitted and not consumed:
        return None
    return Reaction(tuple(particles), tuple(consumed), tuple(emitted))
