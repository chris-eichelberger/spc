"""What particles weigh.

Every element of a particle is a motif with one fixed mass. An integer is a single element whatever
its value: a register of fixed size, whose shape holds the number. So computing changes no mass.
"""

import dataclasses
from collections.abc import Iterable, Iterator, Mapping
from functools import lru_cache

from spc.protein import Protein
from spc.rules import BOUND, Binding, Equals, Make, Outcome, Rule, Shape

# A free building block, of mass 1. Reactions take these up and give them off to stay balanced.
SPARE = Protein("spare")


class Masses:
    """Weighs particles. Every element weighs 1, except labels given another mass."""

    def __init__(self, rules: Mapping[str, Rule], labels: Mapping[str, int] | None = None) -> None:
        self._labels = dict(labels or {})
        for name in (*rules, BOUND, str(SPARE.head)):
            if name in self._labels:
                raise ValueError(f"the mass of {name} is fixed, so it cannot be set")
        if str(SPARE.head) in rules:
            raise ValueError("spare is the label of a building block, so no enzyme can have it")
        self._labels |= {name: instructions(rule) for name, rule in rules.items()}
        self._labels[BOUND] = 0  # an enzyme and what it holds weigh what they do apart
        self.of = lru_cache(maxsize=100_000)(self._weigh)

    def _weigh(self, particle: Protein) -> int:
        return sum(
            1 if isinstance(part.head, int) else self._labels.get(part.head, 1)
            for part in particle.walk()
        )

    def total(self, particles: Iterable[Protein]) -> int:
        return sum(map(self.of, particles))


def instructions(part: object) -> int:
    """How many elements a rule has. Each keyword, operator, name, label and integer is one."""
    match part:
        case Equals(expr):
            return instructions(expr)
        case Outcome(when, emit, release):
            return (when is not None) + bool(emit) + release + instructions((when, *emit))
        case Rule():
            return 1 + instructions((part.bindings, part.hold, part.outcomes))
        case Binding(_, patterns):
            return 1 + instructions(patterns)
        case tuple():
            return sum(map(instructions, part))
    if not dataclasses.is_dataclass(part):
        return 0  # a missing `when`, or the text of a name or an operator
    return 1 + instructions(tuple(getattr(part, f.name) for f in dataclasses.fields(part)))


def labels(part: object) -> Iterator[str]:
    """Every label in the patterns and products of a rule."""
    if isinstance(part, Shape | Make):
        yield part.label
    if isinstance(part, tuple):
        for item in part:
            yield from labels(item)
    elif dataclasses.is_dataclass(part):
        for field in dataclasses.fields(part):
            yield from labels(getattr(part, field.name))
