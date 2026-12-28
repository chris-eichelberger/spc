"""What does it cost TSP to keep each kind of enzyme in its own region?

Run with: uv run python spikes/tsp_split.py   (takes about two minutes)

Compares when only the shortest trips are left, in `programs/tsp_split.json`, with

  everywhere   the same sheet and contents, but all the enzymes spread over it
  derived      the average amounts in each place, worked out from the rules and how things move

The derivation has nothing fitted. It treats the contents of a place as independent.
"""

import json
import statistics
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path

import numpy as np

from spc.config import parse_config
from spc.runner import load
from spc.space import Layout

PROGRAM = Path(__file__).parent.parent / "programs/tsp_split.json"
SHEET = Layout(12, 5)
BUILD, FINISH, COMPARE = (list(SHEET.region(x)) for x in ((0, 3), (4, 7), (8, 11)))
TRIPS, ENZYMES, MOVE = 500, 10, 0.16  # all the trips, enzymes in a place, chance of each step
BEST = 1 / 12  # 10 of the 120 orders of five cities give the shortest trip
TURNS = 20  # enzymes in a place act one after another, in this many steps
EVERY = 10


def derived_finish(spares: int, distances: int) -> float:
    """The average tick by which nothing but the shortest tours is left."""
    places = SHEET.places
    move = np.zeros((places, places))
    for place in range(places):
        neighbours = list(SHEET.neighbours(place))
        move[neighbours, place] = MOVE
        move[place, place] = 1 - MOVE * len(neighbours)
    paths = np.zeros((5, places))  # by how many cities have been added
    paths[0, BUILD] = TRIPS / len(BUILD)
    long, best = np.zeros(places), np.zeros(places)
    spare = np.full(places, spares / places)
    each = distances / places  # of each distance, in a place
    unvisited = np.array([[1], [0.75], [0.5], [0.25], [0]])  # roads to new cities
    ticks = 0.0
    while (left := (paths.sum() + long.sum()) / TRIPS) > 1e-7:
        ticks += 1 - (1 - min(left, 1)) ** TRIPS  # the chance that any trip is left
        paths, long, best, spare = paths @ move.T, move @ long, move @ best, move @ spare

        # Each builder picks a free path, then a road from its end. It also needs a spare.
        free, here = paths[:, BUILD].copy(), spare[BUILD].copy()
        roads = np.full(len(BUILD), each)
        built = np.zeros_like(free)
        for _ in range(TURNS):
            total = np.maximum(free.sum(0), 1e-12)
            picked = free / total * -np.expm1(-total) * ENZYMES / TURNS
            chance = unvisited * -np.expm1(-4 * roads) * -np.expm1(-here)
            now = np.minimum(picked * chance, free)
            free, built = free - now, built + now
            here = np.maximum(here - now.sum(0), 0)
            roads = np.maximum(roads - now.sum(0) / 20, 0)  # held until the tick ends

        closed = np.zeros(places)
        closed[FINISH] = paths[4, FINISH] * -np.expm1(-each)  # the road home must be there
        lost = np.zeros(places)
        lost[COMPARE] = long[COMPARE] * -np.expm1(-best[COMPARE])  # and here, a shortest tour

        paths[:, BUILD] -= built
        paths[1:, BUILD] += built[:-1]
        paths[4] -= closed
        long += closed * (1 - BEST) - lost
        best += closed * BEST
        spare[BUILD] -= built.sum(0)
        spare = np.maximum(spare + 2 * closed + 7 * lost, 0)
    return ticks


def finish(job: tuple[bool, int, int, int]) -> int:
    """When the engine has only tours of one length left."""
    split, spares, distances, seed = job
    data = json.loads(PROGRAM.read_text()) | {"seed": seed, "ticks": 6000, "observe_every": EVERY}
    data["constants"]["spare"] = spares
    for entry in data["infuse"]:
        if entry["particles"][0].startswith("distance"):
            entry["copies"] = distances
        elif not split and entry["particles"][0] in ("extend()", "close()", "refine()"):
            entry["copies"] *= 3  # as many in each place as in its own region
            del entry["region"]
    simulation = load(PROGRAM, parse_config(json.dumps(data)))
    for row in simulation.rows():
        tick = row["tick"]
        if tick and not row["unfinished paths"]:
            tours = (p for p, _ in simulation.store.largest(10**6) if p.head == "tour")
            if len({str(tour.children[0]) for tour in tours}) == 1:
                return tick
    raise RuntimeError("never finished")


def main() -> None:
    cases = [(True, 2000, 50, 40), (True, 6000, 150, 20), (False, 2000, 50, 20)]
    jobs = [(split, s, d, seed) for split, s, d, runs in cases for seed in range(runs)]
    with ProcessPoolExecutor(20) as pool:
        found = pool.map(finish, jobs)
        print("enzymes     spares  of each distance  finished (standard error)  derived")
        for split, spares, distances, runs in cases:
            ticks = [next(found) for _ in range(runs)]
            error = statistics.stdev(ticks) / sqrt(runs)
            derived = f"{derived_finish(spares, distances):,.0f}" if split else "-"
            print(
                f"{'split' if split else 'everywhere':<11} {spares:>6,}  {distances:>16}  "
                f"{f'{statistics.mean(ticks):,.0f} ({error:.0f})':>25}  {derived:>7}"
            )


if __name__ == "__main__":
    main()
