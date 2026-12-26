"""The operators, and the evaluation of an enzyme against a window of particles.

`docs/language.md` is the written definition of each operator; keep the two in step.
"""

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from spc.matching import Window, build_pattern
from spc.protein import MAX_INT, Protein

log = logging.getLogger(__name__)

NOOP = Protein("NOOP")
# Results of evaluation that are bookkeeping rather than particles.
_NOT_PARTICLES = frozenset({"NOOP", "COMPLEX", "BLOCK"})


class Random(Protocol):
    """Satisfied by `random.Random` and `numpy.random.Generator`."""

    def random(self) -> float: ...


class ProgramError(Exception):
    """The enzyme itself is malformed: a bug, not a reaction that failed to happen."""


class Failed(Exception):
    """This activation cannot proceed, so the whole reaction is abandoned."""


@dataclass(frozen=True, slots=True)
class Reaction:
    """What a successful activation changes. Everything bound is used up for this tick."""

    bound: tuple[Protein, ...]
    emitted: tuple[Protein, ...]
    denatured: tuple[Protein, ...]


class Activation:
    """The state of one enzyme's attempt to react."""

    def __init__(self, window: Window, rng: Random) -> None:
        self.window = window
        self.rng = rng
        self.held: list[int] = []
        self.refs: list[Protein] = []  # what $1, $2, ... mean; REBIND can change these
        self.emitted: list[Protein] = []
        self.denatured: list[Protein] = []

    def evaluate(self, node: Protein) -> Protein:
        if node.is_int:
            return node
        operator = OPERATORS.get(node.head)
        if operator is None:
            if not node.head[0].isalpha() or node.head == "int":
                raise ProgramError(f"{node.head!r} cannot be evaluated here")
            return Protein(node.head, *map(self.evaluate, node.children))
        operator.check_arity(len(node.children))
        return operator.run(self, node.children)

    def evaluate_int(self, node: Protein) -> int:
        value = self.evaluate(node)
        if not value.is_int:
            raise Failed(f"expected an integer, got {value}")
        return value.head

    def evaluate_logic(self, node: Protein) -> int:
        """As an integer, except that a MATCH means "did it bind?"."""
        if node.head == "MATCH":
            OPERATORS["MATCH"].check_arity(len(node.children))
            return int(self.bind(node.children[0]) is not None)
        return self.evaluate_int(node)

    def bind(self, pattern: Protein) -> Protein | None:
        position = self.window.bind(build_pattern(pattern, self._resolve))
        if position is None:
            return None
        protein = self.window.particles[position]
        self.held.append(position)
        self.refs.append(protein)
        return protein

    def _resolve(self, node: Protein) -> Protein | None:
        if node.head in OPERATORS:
            return self.evaluate(node)
        if node.head.startswith("$"):
            raise ProgramError(f"parameter {node.head} has no value")
        return None

    def snapshot(self) -> tuple[int, list[Protein], int, int]:
        return len(self.held), list(self.refs), len(self.emitted), len(self.denatured)

    def restore(self, state: tuple[int, list[Protein], int, int]) -> None:
        held, self.refs, emitted, denatured = state
        for position in self.held[held:]:
            self.window.release(position)
        del self.held[held:], self.emitted[emitted:], self.denatured[denatured:]


def activate(enzyme: Protein, window: Window, rng: Random) -> Reaction | None:
    """Let an enzyme try to react. It either commits everything or changes nothing.

    The caller must hold the enzyme's own particle, if it is in the window, so that it
    cannot bind itself. Returns None, with every binding released, if nothing happened.
    """
    act = Activation(window, rng)
    start = act.snapshot()
    try:
        act.evaluate(enzyme)
    except Failed as reason:
        log.debug("reaction abandoned: %s", reason)
        act.restore(start)
        return None
    except BaseException:
        act.restore(start)
        raise
    if not act.emitted and not act.denatured:
        act.restore(start)
        return None
    bound = tuple(window.particles[i] for i in act.held)
    return Reaction(bound, tuple(act.emitted), tuple(act.denatured))


# --- the operator table ---------------------------------------------------------------------

type Run = Callable[[Activation, tuple[Protein, ...]], Protein]


@dataclass(frozen=True, slots=True)
class Operator:
    name: str
    least: int
    most: int | None
    run: Run

    @property
    def arity(self) -> str:
        if self.most is None:
            return f"{self.least} or more"
        return str(self.least) if self.least == self.most else f"{self.least} or {self.most}"

    def check_arity(self, count: int) -> None:
        if count < self.least or (self.most is not None and count > self.most):
            raise ProgramError(f"{self.name} takes {self.arity} arguments, not {count}")


OPERATORS: dict[str, Operator] = {}


def operator(name: str, least: int, most: int | None):
    """Register a function that receives its arguments unevaluated."""

    def register(run: Run) -> Run:
        OPERATORS[name] = Operator(name, least, most, run)
        return run

    return register


def arithmetic(name: str, least: int, most: int | None):
    """Register a function on evaluated integers, whose integer result must be in range."""

    def register(function: Callable[..., int]) -> Callable[..., int]:
        def run(act: Activation, args: tuple[Protein, ...]) -> Protein:
            result = int(function(*[act.evaluate_int(a) for a in args]))
            if not 0 <= result <= MAX_INT:
                raise Failed(f"{name} overflowed")
            return Protein(result)

        OPERATORS[name] = Operator(name, least, most, run)
        return function

    return register


# --- binding and changing the environment ---------------------------------------------------


@operator("MATCH", 1, 1)
def _match(act, args):
    protein = act.bind(args[0])
    if protein is None:
        raise Failed(f"nothing to bind for {args[0]}")
    return protein


@operator("DEREF", 1, 1)
def _deref(act, args):
    index = act.evaluate_int(args[0])
    if not 1 <= index <= len(act.refs):
        raise Failed(f"${index} is not bound")
    return act.refs[index - 1]


@operator("LASTBOUND", 0, 0)
def _lastbound(act, args):
    if not act.refs:
        raise Failed("nothing is bound yet")
    return act.refs[-1]


@operator("REBIND", 2, 2)
def _rebind(act, args):
    index = act.evaluate_int(args[0])
    value = act.evaluate(args[1])
    if not 1 <= index <= len(act.refs):
        raise Failed(f"${index} is not bound")
    act.refs[index - 1] = value
    return value


@operator("EMIT", 1, 1)
def _emit(act, args):
    value = act.evaluate(args[0])
    if value.head in _NOT_PARTICLES:
        raise Failed(f"{value} is not a particle")
    act.emitted.append(value)
    return value


@operator("DENATURE", 1, None)
def _denature(act, args):
    for arg in args:
        value = act.evaluate(arg)
        bound = sum(act.window.particles[i] == value for i in act.held)
        if act.denatured.count(value) >= bound:
            raise Failed(f"cannot denature {value}: no bound copy left")
        act.denatured.append(value)
    return NOOP


# --- control --------------------------------------------------------------------------------


@operator("IF", 2, 3)
def _if(act, args):
    condition = args[0]
    if condition.head == "MATCH":
        holds = bool(act.evaluate_logic(condition))
    else:
        holds = act.evaluate(condition).head != 0
    if holds:
        return act.evaluate(args[1])
    return act.evaluate(args[2]) if len(args) == 3 else NOOP


@operator("EXISTS", 1, 1)
def _exists(act, args):
    state = act.snapshot()
    try:
        act.evaluate(args[0])
    except Failed:
        act.restore(state)
        return Protein(0)
    return Protein(1)


@operator("COMPLEX", 0, None)
def _complex(act, args):
    return Protein("COMPLEX", *[act.evaluate(a) for a in args])


@operator("BLOCK", 0, None)
def _block(act, args):
    return Protein("BLOCK", *args)


@operator("NOOP", 0, 0)
def _noop(act, args):
    return NOOP


@operator("PRINT", 0, None)
def _print(act, args):
    log.info("PRINT %s", " ".join(str(act.evaluate(a)) for a in args))
    return NOOP


# --- structure ------------------------------------------------------------------------------


@operator("EQUAL", 2, 2)
def _equal(act, args):
    return Protein(int(act.evaluate(args[0]) == act.evaluate(args[1])))


def _child(protein: Protein, index: int) -> Protein:
    if not 0 <= index < len(protein.children):
        raise Failed(f"{protein} has no such child")
    return protein.children[index]


@operator("GETCHILD", 2, 2)
def _getchild(act, args):
    protein = act.evaluate(args[0])
    return _child(protein, act.evaluate_int(args[1]))


@operator("GETCHILDREVERSE", 2, 2)
def _getchildreverse(act, args):
    protein = act.evaluate(args[0])
    return _child(protein, len(protein.children) - 1 - act.evaluate_int(args[1]))


@operator("APPEND", 2, None)
def _append(act, args):
    base, *extra = [act.evaluate(a) for a in args]
    if base.is_int:
        raise Failed(f"cannot append to the integer {base}")
    return Protein(base.head, *base.children, *extra)


# --- logic ----------------------------------------------------------------------------------


@operator("AND", 1, None)
def _and(act, args):
    result = MAX_INT
    for arg in args:
        result &= act.evaluate_logic(arg)
        if result == 0:
            break
    return Protein(result)


@operator("OR", 1, None)
def _or(act, args):
    result = 0
    for arg in args:
        result |= act.evaluate_logic(arg)
    return Protein(result)


@operator("XOR", 1, None)
def _xor(act, args):
    result = 0
    for arg in args:
        result ^= act.evaluate_logic(arg)
    return Protein(result)


@operator("NOT", 1, 1)
def _not(act, args):
    return Protein(int(act.evaluate_logic(args[0]) == 0))


# --- arithmetic -----------------------------------------------------------------------------


@arithmetic("LT", 2, 2)
def _lt(a, b):
    return a < b


@arithmetic("GT", 2, 2)
def _gt(a, b):
    return a > b


@arithmetic("ADD", 1, None)
def _add(*values):
    return sum(values)


@arithmetic("SUBTRACT", 1, None)
def _subtract(first, *rest):
    return max(0, first - sum(rest))


@arithmetic("ABSDIFF", 2, 2)
def _absdiff(a, b):
    return abs(a - b)


@arithmetic("MULTIPLY", 2, None)
def _multiply(*values):
    return math.prod(values)


@arithmetic("DIVIDE", 2, None)
def _divide(first, *rest):
    for divisor in rest:
        if divisor == 0:
            raise Failed("division by zero")
        first //= divisor
    return first


@arithmetic("POWER", 2, 2)
def _power(base, exponent):
    if base > 1 and exponent > 64:  # certain to overflow, so don't compute it
        return MAX_INT + 1
    return base**exponent


@arithmetic("SQRT", 1, 1)
def _sqrt(value):
    return math.isqrt(value)


@arithmetic("SHIFTL", 2, 2)
def _shiftl(value, bits):
    if value and bits > 64:
        return MAX_INT + 1
    return value << min(bits, 64)


@arithmetic("SHIFTR", 2, 2)
def _shiftr(value, bits):
    return value >> min(bits, 64)


# --- chance ---------------------------------------------------------------------------------


@operator("RANDOM", 0, 0)
def _random(act, args):
    return Protein(int(act.rng.random() < 0.5))


@operator("CHANCE", 2, 2)
def _chance(act, args):
    part, whole = (act.evaluate_int(a) for a in args)
    if whole == 0:
        raise Failed("CHANCE out of zero")
    return Protein(int(act.rng.random() * whole < part))
