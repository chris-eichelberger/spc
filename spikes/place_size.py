"""How big should a place be?

Run with: uv run python spikes/place_size.py   (takes about two minutes)

Makes places narrower and adjusts movement and chances to describe the same thing, so that only the
size of a place differs. Moving takes the same chance each tick, so with places m times narrower a
tick stands for 1/m² of the time. Times are given in ticks of the coarsest places.

  meetings    how long particles take to be caught by one enzyme that stays where it is
  two cells   how much A is left in the cell that uses it up, as in `programs/two_cells.json`

Nothing in the derivations is fitted. `tests/test_place_size.py` checks a few of the same cases.
"""

import json
import random
import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from math import comb, sqrt
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from spc.config import parse_config
from spc.engine import Compartment
from spc.language import parse_particle, parse_program
from spc.runner import load
from spc.space import Chances, Connected, Layout
from spc.storage import ExactCounts

TWO_CELLS = Path(__file__).parent.parent / "programs/two_cells.json"
CATCH = "enzyme catch(): consume S() when chance($chance, 1000)"
LOOSE = 2  # particles to be caught; with many, some would arrive together and have to wait

type Amounts = NDArray[np.float64]


def movement(layout: Layout, chance: float) -> Amounts:
    """The chance of going from each place (column) to each other (row) in a tick."""
    move = np.eye(layout.places)
    for place in range(layout.places):
        for neighbour in layout.neighbours(place):
            move[neighbour, place] = chance
            move[place, place] -= chance
    return move


def middle(layout: Layout) -> int:
    [place] = layout.region(
        *((size // 2, size // 2) for size in (layout.width, layout.height, layout.depth))
    )
    return place


def derived_wait(layout: Layout, moves: int, chance: int) -> float:
    """The average ticks until a particle that starts anywhere is caught, exactly."""
    free = movement(layout, moves / 1000)
    free[middle(layout)] *= 1 - chance / 1000
    return float(np.linalg.solve(np.eye(layout.places) - free.T, np.ones(layout.places)).mean())


def repeats(layout: Layout, moves: int) -> float:
    """How many more times two particles share a place, having met once, than chance would give.

    A wait is then: places x (1 / chance + repeats).
    """
    return derived_wait(layout, moves, 1000) / layout.places - 1


def measured_wait(job: tuple[Layout, int, int, int]) -> float:
    layout, moves, chance, seed = job
    rules = parse_program(CATCH, {"chance": chance})
    space = Connected(layout, Chances(moves, {"catch": 0}), ExactCounts)
    compartment = Compartment(rules, space, random.Random(seed))
    compartment.add(parse_particle("S()"), LOOSE)
    compartment.add(parse_particle("catch()"), among=[middle(layout)])
    waited = 0
    while left := space.total - 1:
        waited += left
        compartment.tick()
    return waited / LOOSE


def derived_two_cells(narrower: float) -> float:
    """A in the cell that uses it up, if the number in each place varies as a Poisson count.

    Each enzyme picks one A and succeeds with its chance. So a place uses up the A it has, or as
    many as there are enzymes that succeed, whichever is less.
    """
    places, enzymes = round(20 * narrower), round(20 / narrower)
    chance = 1 / (enzymes * narrower**2)
    succeed = [comb(enzymes, n) * chance**n * (1 - chance) ** (enzymes - n) for n in range(41)]

    def used(amount: Amounts) -> Amounts:
        exactly = np.exp(-amount)
        fewer, total = np.zeros(places), np.zeros(places)
        for n in range(1, enzymes + 1):
            fewer = fewer + exactly
            exactly = exactly * amount / n
            total += sum(succeed[n:]) * (1 - fewer)
        return total

    move = movement(Layout(places), 0.2)
    left = np.arange(places) < places // 2
    a = np.full(places, 100 / places)
    for _ in range(round(60 * narrower**2) + 50):
        a = move @ a
        a = np.where(left, a - used(a), a + used(200 / places - a))
    return float(a[left].sum())


def measured_two_cells(job: tuple[float, int]) -> float:
    narrower, seed = job
    places, enzymes = round(20 * narrower), round(20 / narrower)
    tick = max(round(narrower**2), 1)
    data = json.loads(TWO_CELLS.read_text())
    data |= {"seed": seed, "places": places, "ticks": 400 * tick, "observe_every": tick}
    data["constants"]["speed"] = round(1000 / (enzymes * narrower**2))
    half = places // 2
    regions = data["space"]["regions"] = {
        "left": {"x": [0, half - 1]},
        "right": {"x": [half, places - 1]},
    }
    regions |= {f"place_{x}": {"x": [x, x]} for x in range(places)}
    data["infuse"] = [data["infuse"][0]] + [
        {
            "copies": enzymes,
            "particles": ["a_to_b()" if x < half else "b_to_a()"],
            "region": f"place_{x}",
        }
        for x in range(places)
    ]
    rows = list(load(TWO_CELLS, parse_config(json.dumps(data))).rows())[50:]
    return statistics.mean(n for row in rows if (n := row["A on the left"]) is not None)


def summarise[Job](
    measure: Callable[[Job], float], jobs: list[Job], workers: int = 18
) -> tuple[float, float]:
    """The average, and its standard error."""
    with ProcessPoolExecutor(workers) as pool:
        found = list(pool.map(measure, jobs, chunksize=max(len(jobs) // (4 * workers), 1)))
    return statistics.mean(found), statistics.stdev(found) / sqrt(len(found))


def main() -> None:
    print("Repeat meetings, moving 160 (sheet) or 80 (layers) per 1,000")
    for layout, moves in (
        *((Layout(n, n), 160) for n in (6, 12, 24, 48)),
        *((Layout(n, n, n), 80) for n in (4, 8, 12)),
    ):
        print(f"  {layout.places:>5,} places, {layout.depth:>2} deep: {repeats(layout, moves):.2f}")

    print("\nTicks until caught    chance   measured (standard error)   derived")
    for layout, moves, chance, narrower in (
        (Layout(6, 6), 160, 500, 1),
        (Layout(24, 24), 160, 500, 4),
        (Layout(24, 24), 160, 756, 4),  # 1 / chance + repeats is the same as for the first
        (Layout(6, 6), 160, 100, 1),
        (Layout(12, 12), 160, 100, 2),
        (Layout(4, 4, 4), 80, 250, 1),
        (Layout(8, 8, 8), 80, 500, 2),
    ):
        jobs = [(layout, moves, chance, seed) for seed in range(300)]
        average, error = (n / narrower**2 for n in summarise(measured_wait, jobs))
        size = f"{layout.width} x {layout.height} x {layout.depth}"
        derived = derived_wait(layout, moves, chance) / narrower**2
        shown = f"{average:.1f} ({error:.1f})"
        print(f"  {size:<18}  {chance:>6}   {shown:>25}   {derived:>7.1f}")

    print("\nTwo cells: A left where it is used up, of 100")
    for ratio in (0.5, 1, 2, 5, 10):
        shown = "-"
        if ratio <= 5:
            average, error = summarise(measured_two_cells, [(ratio, s) for s in range(18)])
            shown = f"{average:.2f} ({error:.2f})"
        print(f"  {20 * ratio:>4.0f} places  {shown:>12}   derived {derived_two_cells(ratio):.2f}")


if __name__ == "__main__":
    main()
