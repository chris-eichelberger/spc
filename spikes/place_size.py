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


def two_cells(narrower: float) -> tuple[int, int, float]:
    """The places, and the enzymes in each with their chance of success in a tick."""
    enzymes = round(20 / narrower)
    return round(20 * narrower), enzymes, 1 / (enzymes * narrower**2)


def derived_two_cells(narrower: float) -> float:
    """A in the cell that uses it up, following the chance of every number of A and B in a place.

    Each enzyme picks one A and succeeds with its chance. So a place uses up the A it has, or as
    many as there are enzymes that succeed, whichever is less. Places next door are taken to vary
    independently. In fact they rise and fall together a little, which changes the result by about
    1%: see `rules_alone`.
    """
    places, enzymes, chance = two_cells(narrower)
    half, average = places // 2, 100 / places
    most = max(24, int(2 * average + 9 * sqrt(2 * average)) + 6)
    n = np.arange(most)
    succeed = np.array(
        [comb(enzymes, k) * chance**k * (1 - chance) ** (enzymes - k) for k in range(most)]
    )
    uses = np.tril(np.tile(succeed, (most, 1)), -1)  # the chance, with this many A (row)
    np.fill_diagonal(uses, 1 - uses.sum(1))

    # Adding independent numbers multiplies the transforms of their chances. If each particle
    # comes along with chance p, the transform of n of them is (1 - p + p * wave) ** n.
    wave = np.exp(-2j * np.pi * n / most)

    def along(p: float) -> NDArray[np.complex128]:
        return np.asarray((1 - p + p * wave)[None, :] ** n[:, None], dtype=np.complex128)

    leave = along(0.2)
    stay = np.array([along(0.8 if place == 0 else 0.6) for place in range(half)])
    poisson = np.exp(-average) * np.cumprod(np.r_[1, average / n[1:]])
    # The left cell: place, number of A, number of B. The right one mirrors it, with A for B.
    chances: Amounts = np.repeat(np.outer(poisson, poisson)[None], half, 0)
    for _ in range(round(60 * narrower**2) + 50):
        leaving = leave.T @ chances @ leave
        mixed: NDArray[np.complex128] = stay.transpose(0, 2, 1) @ chances @ stay
        mixed[1:] *= leaving[:-1]
        mixed[:-1] *= leaving[1:]
        mixed[-1] *= leaving[-1].T
        moved: Amounts = np.fft.ifft2(mixed).real.astype(np.float64)
        chances = np.zeros_like(moved)
        for used in range(most):
            changed = moved * uses[:, used][None, :, None]
            chances[:, : most - used, used:] += changed[:, used:, : most - used]
        chances /= chances.sum((1, 2), keepdims=True)
    return float((chances.sum(2) * n).sum())


def rules_alone(job: tuple[float, int, bool]) -> float:
    """The same amount from 1,000 simulations of whole numbers, with no code of the engines.

    Unless places are `linked`, their contents are swapped between simulations in every tick. That
    leaves what happens in each place alone, but places next door no longer vary together.
    """
    narrower, seed, linked = job
    places, enzymes, chance = two_cells(narrower)
    rng = np.random.default_rng([seed, linked])
    left = np.arange(places) < places // 2
    a, b = (rng.multinomial(100, np.full(places, 1 / places), size=1000) for _ in range(2))

    def move(counts: NDArray[np.int64]) -> NDArray[np.int64]:
        down = rng.binomial(counts, 0.2)
        up = rng.binomial(counts - down, 0.25)  # 0.2 of them all
        down[:, 0] = up[:, -1] = 0
        found = counts - down - up
        found[:, :-1] += down[:, 1:]
        found[:, 1:] += up[:, :-1]
        return found

    start = round(60 * narrower**2) + 50
    amounts = []
    for tick in range(start + 200):
        a, b = move(a), move(b)
        succeed = rng.binomial(enzymes, chance, size=a.shape)
        change = np.minimum(b, succeed) * ~left - np.minimum(a, succeed) * left
        a, b = a + change, b - change
        if not linked:
            other = rng.random(a.shape).argsort(0)
            a, b = np.take_along_axis(a, other, 0), np.take_along_axis(b, other, 0)
        if tick >= start:
            amounts.append((a[:, left].sum() + b[:, ~left].sum()) / 2000)
    return statistics.mean(amounts)


def measured_two_cells(job: tuple[float, int]) -> float:
    narrower, seed = job
    places, enzymes, chance = two_cells(narrower)
    tick = max(round(narrower**2), 1)
    data = json.loads(TWO_CELLS.read_text())
    data |= {"seed": seed, "places": places, "ticks": 400 * tick, "observe_every": tick}
    data["constants"]["speed"] = round(1000 * chance)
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
    print("               engine          rules alone     places unlinked   derived")
    for ratio, runs in ((0.5, 360), (1, 360), (2, 180), (5, 36)):
        found = [summarise(measured_two_cells, [(ratio, seed) for seed in range(runs)])]
        if ratio <= 2:
            found += [
                summarise(rules_alone, [(ratio, seed, linked) for seed in range(18)])
                for linked in (True, False)
            ]
        columns = "".join(f"{average:>9.3f} ({error:.3f})" for average, error in found)
        print(f"  {20 * ratio:>4.0f} places{columns:<51}{derived_two_cells(ratio):>6.3f}")


if __name__ == "__main__":
    main()
