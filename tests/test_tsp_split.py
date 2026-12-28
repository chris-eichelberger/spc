"""TSP with each kind of enzyme in its own region, in `programs/tsp_split.json`."""

import itertools
import json
import math
import statistics
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from spc.config import parse_config
from spc.runner import load
from spc.space import Layout

PROGRAM = Path(__file__).parent.parent / "programs/tsp_split.json"
SHEET = Layout(12, 5)
BUILD, FINISH, COMPARE = (set(SHEET.region(x)) for x in ((0, 3), (4, 7), (8, 11)))
TRIPS, RUNS, EVERY = 500, 12, 10

type Tours = list[list[int]]  # length, then stops


def run(seed: int) -> tuple[int, Tours]:
    """When only equally long tours were left, and those tours."""
    data = json.loads(PROGRAM.read_text()) | {"seed": seed, "ticks": 6000, "observe_every": EVERY}
    simulation = load(PROGRAM, parse_config(json.dumps(data)))
    for row in simulation.rows():
        tick = row["tick"]
        if row["unfinished paths"] or not tick:
            continue
        tours = [
            [int(str(child)) for child in particle.children]
            for particle, copies in simulation.store.largest(10**6)
            if particle.head == "tour"
            for _ in range(copies)
        ]
        if len({length for length, *_ in tours}) == 1:
            return tick, tours
    raise AssertionError("never finished")


@pytest.fixture(scope="module")
def runs() -> list[tuple[int, Tours]]:
    with ProcessPoolExecutor(RUNS) as pool:
        return list(pool.map(run, range(RUNS)))


def test_only_the_shortest_round_trip_is_left(runs: list[tuple[int, Tours]]) -> None:
    config = parse_config(PROGRAM.read_text())
    [roads] = [i.particles for i in config.infuse if i.particles[0].startswith("distance")]
    distances = {}
    for road in roads:
        start, end, length = map(int, road.removeprefix("distance(").rstrip(")").split(","))
        distances[start, end] = length
    lengths = [
        sum(distances[road] for road in itertools.pairwise([*trip, trip[0]]))
        for trip in itertools.permutations([1, 2, 4, 8, 16])
    ]
    for _, tours in runs:
        assert {length for length, *_ in tours} == {min(lengths)}
        assert all(sorted(stops) == [1, 2, 4, 8, 16] for _, *stops in tours)
    # Every order of cities is equally likely, and none of the shortest is ever destroyed.
    share = lengths.count(min(lengths)) / len(lengths)
    error = math.sqrt(TRIPS * share * (1 - share) / RUNS)
    average = statistics.mean(len(tours) for _, tours in runs)
    assert average == pytest.approx(TRIPS * share, abs=4 * error)


def fastest_finish() -> float:
    """The average time if every enzyme worked at once, so that only movement took time.

    A path gains a city in each tick spent in the first region. If it strays before it has all
    five, it must come back. With all five, it is closed on reaching the second region. Then it is
    destroyed on reaching the third, if it is one of the 11 in 12 that are too long.
    """
    neighbours = [SHEET.neighbours(place) for place in range(SHEET.places)]
    empty = [0.0] * SHEET.places
    # Paths with 1 to 5 cities, then tours that are too long.
    stages = [[TRIPS / len(BUILD) * (p in BUILD) for p in range(SHEET.places)], *[empty] * 5]
    ticks = 0.0
    while (left := sum(map(sum, stages)) / TRIPS) > 1e-7:
        ticks += 1 - (1 - min(left, 1)) ** TRIPS  # the chance that any of them is left
        moved = [
            [n + 0.16 * sum(old[m] - n for m in neighbours[p]) for p, n in enumerate(old)]
            for old in stages
        ]
        stages = [list(stage) for stage in moved]
        for p in BUILD:
            for n in range(4):
                stages[n][p] -= moved[n][p]
                stages[n + 1][p] += moved[n][p]
        for p in FINISH:
            stages[4][p] = 0
            stages[5][p] += moved[4][p] * 11 / 12
        for p in COMPARE:
            stages[5][p] = 0
    return ticks


def test_the_time_is_mostly_spent_crossing_between_regions(runs: list[tuple[int, Tours]]) -> None:
    """Enzymes also wait for materials. Including that gives 1,130: see `spikes/tsp_split.py`."""
    fastest = fastest_finish()
    assert fastest == pytest.approx(922, abs=5)
    assert fastest < statistics.mean(tick for tick, _ in runs) < 1.5 * fastest
