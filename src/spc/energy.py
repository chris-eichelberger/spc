"""What energy is, and which particles hold it.

`energy(n)` is a spring holding n units. Winding it changes its shape and not its parts, so it has
the same mass whatever n is. A plain integer is only a record, and holds none.
"""

from collections.abc import Iterable
from functools import lru_cache

from spc.protein import Protein

ENERGY = "energy"

# A free spring carries energy from the light to the reactions, as ATP does.
SLACK = Protein(ENERGY, 0)
WOUND = Protein(ENERGY, 1)


@lru_cache(maxsize=100_000)
def energy_of(particle: Protein) -> int:
    """All the energy in a particle, at any depth. ValueError if part of it makes no sense."""
    total = 0
    for part in particle.walk():
        if part.head != ENERGY:
            continue
        amount = part.children[0].head if len(part.children) == 1 else None
        if not isinstance(amount, int) or amount < 0:
            raise ValueError(f"{part} should hold one integer, 0 or more")
        total += amount
    return total


def total_energy(particles: Iterable[Protein]) -> int:
    return sum(map(energy_of, particles))
