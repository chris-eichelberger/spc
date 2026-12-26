"""Running a rule: binding particles from a window, and working out what changes."""

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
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

    def __init__(self, particles: Iterable[Protein]) -> None:
        self.particles = tuple(particles)
        self._held = [False] * len(self.particles)

    def bind(self, pattern: Pattern, values: Values, rng: Random) -> tuple[int, Values] | None:
        """Hold the first free particle that fits. Returns its position and the new values."""
        for i, particle in enumerate(self.particles):
            if self._held[i]:
                continue
            found = match_pattern(pattern, particle, values, rng)
            if found is not None:
                self._held[i] = True
                return i, found
        return None

    def is_held(self, position: int) -> bool:
        return self._held[position]

    def hold(self, position: int) -> None:
        if self._held[position]:
            raise ValueError(f"particle {position} is already held")
        self._held[position] = True

    def release(self, position: int) -> None:
        if not self._held[position]:
            raise ValueError(f"particle {position} is not held")
        self._held[position] = False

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
    groups: list[tuple[str, list[Protein]]] = []
    for binding in rule.bindings:
        group: list[Protein] = []
        for pattern in binding.patterns:
            bound = window.bind(pattern, values, rng)
            if bound is None:
                raise Failed(f"nothing fits {pattern}")
            position, values = bound
            held.append(position)
            group.append(window.particles[position])
        groups.append((binding.kind, group))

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
    for kind, group in groups:
        if kind == CONSUME:
            consumed.extend(group)
        elif kind == CONSUME_ONE:
            consumed.append(group[int(rng.random() * len(group))])

    if not emitted and not consumed:
        return None
    return Reaction(tuple(window.particles[i] for i in held), tuple(consumed), tuple(emitted))
