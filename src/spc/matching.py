"""Patterns, and the window of particles that an enzyme can bind from."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from spc.protein import Protein

ANY = "_"
ANY_INT = "int"
REST = "..."
WILDCARDS = frozenset({ANY, ANY_INT, REST})


@dataclass(frozen=True, slots=True)
class Exact:
    """Matches one protein only."""

    protein: Protein


@dataclass(frozen=True, slots=True)
class AnyInt:
    """Matches any integer."""


@dataclass(frozen=True, slots=True)
class Anything:
    """Matches any one protein."""


@dataclass(frozen=True, slots=True)
class Shape:
    """Matches a label whose children match; `open` allows further children after them."""

    label: str
    children: tuple[Pattern, ...]
    open: bool


type Pattern = Exact | AnyInt | Anything | Shape


def build_pattern(node: Protein, resolve: Callable[[Protein], Protein | None]) -> Pattern:
    """Turn pattern source into a matcher.

    `resolve` returns the value of nodes that must be evaluated first (operators), or None
    for ordinary labels. Resolved values match exactly, whatever they contain.
    """
    if node.is_int:
        return Exact(node)
    if node.head == ANY:
        return Anything()
    if node.head == ANY_INT:
        return AnyInt()
    if (value := resolve(node)) is not None:
        return Exact(value)

    kids = node.children
    is_open = bool(kids) and kids[-1].head == REST
    if is_open:
        kids = kids[:-1]
    if any(k.head == REST for k in kids) or node.head == REST:
        raise ValueError("'...' is only allowed as the last child of a label")
    patterns = tuple(build_pattern(k, resolve) for k in kids)
    if not is_open and all(isinstance(p, Exact) for p in patterns):
        return Exact(Protein(node.head, *(p.protein for p in patterns)))
    return Shape(node.head, patterns, is_open)


def matches(pattern: Pattern, protein: Protein) -> bool:
    match pattern:
        case Exact(wanted):
            return wanted == protein
        case AnyInt():
            return protein.is_int
        case Anything():
            return True
        case Shape(label, children, is_open):
            found = protein.children
            if protein.head != label or len(found) < len(children):
                return False
            if len(found) > len(children) and not is_open:
                return False
            return all(matches(p, c) for p, c in zip(children, found, strict=False))


class Window:
    """The particles sampled for one tick. Each can be held by at most one reaction."""

    def __init__(self, particles: Iterable[Protein]) -> None:
        self.particles = tuple(particles)
        self._held = [False] * len(self.particles)

    def bind(self, pattern: Pattern) -> int | None:
        """Hold the first free particle that matches, and return its position."""
        for i, particle in enumerate(self.particles):
            if not self._held[i] and matches(pattern, particle):
                self._held[i] = True
                return i
        return None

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
