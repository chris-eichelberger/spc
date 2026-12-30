"""How round does a patch grow, if places are squares, hexagons, cubes or stacked layers?

Run with: uv run python spikes/roundness.py   (takes under a minute)

A patch starts at one place. In each tick it spreads to the places next door, then grows by 10%
where it is thin, up to a limit. In life it would become a circle or a ball. On a grid it goes
faster in some directions.

  derived    the shape that a patch tends to, from the speed of its front in every direction
  found      how much longer the front takes to reach some places than others equally far away,
             not counting the time that the patch needs to get started

The amounts are averages, with no chance in them. All arrangements have places of the same volume,
and the same speed of spreading, so only the arrangement differs.
"""

import itertools
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from math import sqrt

import numpy as np
from numpy.typing import NDArray

type Numbers = NDArray[np.float64]
type Step = tuple[int, ...]

GROWTH = 0.1
SPREADING = (0.01, 0.03)  # diffusion constants, in places per tick
FAR = {2: 60, 3: 18}  # how far the front goes, by the number of dimensions


def turned(step: Step) -> list[Step]:
    """Every step that is the same but for its direction."""
    signs = itertools.product((1, -1), repeat=len(step))
    return sorted(
        {
            tuple(s * n for s, n in zip(sign, order, strict=True))
            for sign in signs
            for order in itertools.permutations(step)
        }
    )


@dataclass(frozen=True)
class Arrangement:
    """Places at whole-number coordinates, which `axes` turns into real positions."""

    name: str
    steps: tuple[tuple[Step, float], ...]  # to each neighbour, and how readily it is taken
    axes: tuple[tuple[float, ...], ...]  # where a step along each coordinate leads
    volume: float  # of each place, before all are scaled to have a volume of 1

    @property
    def dimensions(self) -> int:
        return len(self.axes)

    def positions(self, coordinates: Numbers) -> Numbers:
        found: Numbers = coordinates @ np.array(self.axes) / self.volume ** (1 / self.dimensions)
        return found

    def moves(self, spreading: float) -> tuple[Numbers, Numbers]:
        """Each step as a distance, and its chance in a tick that gives this speed of spreading."""
        steps = self.positions(np.array([step for step, _ in self.steps], float))
        weights = np.array([weight for _, weight in self.steps])
        per_tick = weights @ (steps**2).sum(axis=1) / (2 * self.dimensions)
        return steps, weights * spreading / per_tick


def even(*steps: Step) -> tuple[tuple[Step, float], ...]:
    return tuple((way, 1.0) for step in steps for way in turned(step))


FLAT = ((1.0, 0.0), (0.0, 1.0))
SOLID = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
HEXAGON: tuple[Step, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))
ARRANGEMENTS = (
    Arrangement("squares", even((1, 0)), FLAT, 1),
    Arrangement(
        "hexagons",
        tuple((step, 1.0) for step in HEXAGON),
        ((1.0, 0.0), (0.5, sqrt(3) / 2)),
        sqrt(3) / 2,
    ),
    Arrangement("cubes", even((1, 0, 0)), SOLID, 1),
    # Seen along a diagonal, these are layers of hexagons.
    Arrangement("layers", even((1, 1, 0)), SOLID, 2),
    Arrangement(
        "body-centred",
        (*((step, 2.0) for step in turned((1, 1, 1))), *even((2, 0, 0))),
        SOLID,
        4,
    ),
)


def directions(dimensions: int, many: int) -> Numbers:
    """Directions spread evenly over a circle or a ball."""
    n = np.arange(many)
    if dimensions == 2:
        angle = 2 * np.pi * n / many
        return np.column_stack((np.cos(angle), np.sin(angle)))
    up, angle = 1 - (2 * n + 1) / many, np.pi * (1 + sqrt(5)) * n
    across = np.sqrt(1 - up**2)
    return np.column_stack((across * np.cos(angle), across * np.sin(angle), up))


def front_speeds(arrangement: Arrangement, spreading: float, facing: Numbers) -> Numbers:
    """The speed of a flat front that faces each way.

    Ahead of the front there is little, so growth has no limit there. An amount that thins out by
    e^-k for each unit of distance then multiplies by the same factor everywhere in each tick, which
    gives a speed. The front takes the slowest of these speeds, over every k (Weinberger 2002, in
    docs/research-notes.md).
    """
    steps, chances = arrangement.moves(spreading)
    along = facing @ steps.T
    slowest = np.full(len(facing), np.inf)
    for k in np.geomspace(0.05, 30, 600):
        factor = (1 + GROWTH) * (1 + (np.exp(k * along) - 1) @ chances)
        slowest = np.minimum(slowest, np.log(factor) / k)
    return slowest


def derived(arrangement: Arrangement, spreading: float, ways: int = 4000) -> float:
    """The longest radius over the shortest, for a patch that has grown for ever.

    Nothing gets ahead of a flat front, whichever way it faces, so the patch is what is left within
    all of them.
    """
    facing = directions(arrangement.dimensions, 720 if arrangement.dimensions == 2 else ways)
    speeds = front_speeds(arrangement, spreading, facing)
    towards = facing @ facing.T
    reach = np.where(towards > 0.05, speeds / np.maximum(towards, 0.05), np.inf).min(axis=1)
    return float(reach.max() / reach.min())


def found(arrangement: Arrangement, spreading: float, far: int) -> float:
    """The latest arrival over the earliest, among places that are all about as far away.

    A patch starts slowly. Without allowing for that, nearer places in the ring would seem slower to
    reach than farther ones, and even a perfect circle would look out of round.
    """
    dimensions = arrangement.dimensions
    scale = arrangement.volume ** (1 / dimensions)
    middle = int((far + 5) * scale * (1.2 if arrangement.name == "hexagons" else 1))
    amount = np.zeros((2 * middle + 1,) * dimensions)
    amount[(middle,) * dimensions] = 1
    coordinates = np.moveaxis(np.indices(amount.shape), 0, -1).astype(float) - middle
    distance = np.linalg.norm(arrangement.positions(coordinates), axis=-1)
    _, chances = arrangement.moves(spreading)
    arrival = np.full(amount.shape, np.inf)
    real = np.ones(amount.shape, bool)
    if arrangement.name == "layers":  # the rest of the coordinates have no place
        real = coordinates.sum(axis=-1) % 2 == 0
    if arrangement.name == "body-centred":
        real = (coordinates % 2 == coordinates[..., :1] % 2).all(axis=-1)
    ring = real & (distance > far - 1) & (distance <= far)
    tick = 0
    while np.isinf(arrival[ring]).any():
        spread = amount * (1 - chances.sum())
        for (step, _), chance in zip(arrangement.steps, chances, strict=True):
            spread += chance * np.roll(amount, step, tuple(range(dimensions)))
        after = spread + GROWTH * spread * (1 - spread)
        crossed = (amount < 0.5) & (after >= 0.5) & np.isinf(arrival)
        arrival[crossed] = tick + (0.5 - amount[crossed]) / (after[crossed] - amount[crossed])
        amount, tick = after, tick + 1
    outer = real & (distance > far / 2) & (distance <= far)
    _, start = np.polyfit(distance[outer], arrival[outer], 1)
    pace = (arrival[ring] - start) / distance[ring]
    return float(pace.max() / pace.min())


def main() -> None:
    print("How much longer the longest radius is than the shortest")
    print(f"{'':14}{'neighbours':>11}{'spreading':>11}{'derived':>10}{'found':>8}")
    jobs = list(itertools.product(ARRANGEMENTS, SPREADING))
    with ProcessPoolExecutor(10) as pool:
        theory = pool.map(derived, *zip(*jobs, strict=True))
        measured = pool.map(found, *zip(*jobs, strict=True), [FAR[a.dimensions] for a, _ in jobs])
        for (arrangement, spreading), limit, ratio in zip(jobs, theory, measured, strict=True):
            print(
                f"{arrangement.name:14}{len(arrangement.steps):>11}{spreading:>11}"
                f"{limit - 1:>10.1%}{ratio - 1:>8.1%}"
            )


if __name__ == "__main__":
    main()
