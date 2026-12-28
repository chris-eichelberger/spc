"""Waves in the unstirred Belousov-Zhabotinsky reaction, in `programs/bz_waves.json`."""

import itertools
import json
import math
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from spc.config import parse_config
from spc.language import parse_particle
from spc.runner import load
from spc.space import Connected

PROGRAM = Path(__file__).parent.parent / "programs/bz_waves.json"
WIDTH, MIDDLE = 60, 29.5
LIT = 4.4  # cerium(4) in a place, of 12.5
EVERY = 4  # ticks between looks

type Sheet = list[int]  # cerium(4) in every place


def sheets(job: tuple[int, int, int, int]) -> list[Sheet]:
    seed, ticks, trigger, moves = job
    data = json.loads(PROGRAM.read_text())
    data |= {"seed": seed, "ticks": ticks, "observe_every": EVERY}
    data["constants"]["trigger"] = trigger
    data["space"]["moves_per_1000"]["others"] = moves
    simulation = load(PROGRAM, parse_config(json.dumps(data)))
    space = simulation.compartment.space
    assert isinstance(space, Connected)
    lit = parse_particle("cerium(4)").__eq__
    return [[store.count(lit) for store in space.stores] for _ in simulation.rows()]


def distance(place: int) -> float:
    y, x = divmod(place, WIDTH)
    return math.hypot(x + y % 2 / 2 - MIDDLE - 0.25, (y - MIDDLE) * math.sqrt(3) / 2)


RINGS = [[p for p in range(WIDTH**2) if r <= distance(p) < r + 2] for r in range(27)]


def radius(sheet: Sheet) -> float:
    """How far the wave from the middle has gone."""
    rings = (statistics.mean(sheet[p] for p in ring) for ring in RINGS)
    return next((r for r, average in enumerate(rings) if average < LIT), len(RINGS))


def speed(runs: Sequence[list[Sheet]]) -> float:
    """Places in a tick, from ticks 40 to 120."""
    radii = [statistics.mean(radius(run[t // EVERY]) for run in runs) for t in range(40, 121, 8)]
    return statistics.linear_regression(range(40, 121, 8), radii).slope


@pytest.fixture(scope="module")
def runs() -> dict[str, list[list[Sheet]]]:
    kinds = {
        "whole": [(2, 240, 500, 160)],
        "triggered": [(seed, 120, 500, 160) for seed in range(10, 15)],
        "slow": [(seed, 120, 500, 80) for seed in range(5)],
        "left alone": [(seed, 100, 0, 160) for seed in range(3, 6)],
    }
    with ProcessPoolExecutor(14) as pool:
        found = pool.map(sheets, itertools.chain.from_iterable(kinds.values()))
        return {kind: list(itertools.islice(found, len(jobs))) for kind, jobs in kinds.items()}


def test_the_sheet_rests_until_something_sets_it_off(runs: dict[str, list[list[Sheet]]]) -> None:
    """Left alone, a wave may still start by chance: one had by tick 76 in 10 of 54 sheets.

    The most any of those had lit by then was 4%, where a trigger lights over 10%.
    """
    for run in runs["left alone"]:
        assert max(sum(n > LIT for n in sheet) for sheet in run[:20]) < 0.06 * WIDTH**2
    for run in runs["triggered"]:
        assert sum(n > LIT for n in run[20]) > 0.1 * WIDTH**2


def test_waves_move_as_fast_as_expected(runs: dict[str, list[list[Sheet]]]) -> None:
    """A separate simulation of the same rules gives 0.143, and 0.109 with half the movement.

    In theory, speed goes with the square root of movement, which would make that 0.101.
    """
    fast, slow = speed(runs["triggered"]), speed(runs["slow"])
    assert fast == pytest.approx(0.143, abs=0.03)
    assert slow == pytest.approx(0.109, abs=0.03)
    assert slow < 0.95 * fast


def test_waves_are_round(runs: dict[str, list[list[Sheet]]]) -> None:
    areas = [0] * 6
    for run in runs["triggered"]:
        for place, n in enumerate(run[25]):
            y, x = divmod(place, WIDTH)
            if n > LIT and distance(place) < 28:
                angle = math.atan2((y - MIDDLE) * math.sqrt(3) / 2, x + y % 2 / 2 - MIDDLE - 0.25)
                areas[int((angle / math.pi + 1) * 3) % 6] += 1
    radii = [math.sqrt(area) for area in areas]
    assert max(radii) < 1.25 * min(radii)


def test_a_wave_leaves_the_middle_dark_and_never_turns_back(
    runs: dict[str, list[list[Sheet]]],
) -> None:
    [run] = runs["whole"]
    inside = [p for p in range(WIDTH**2) if distance(p) < 5]
    middle = [statistics.mean(sheet[p] for p in inside) for sheet in run]
    assert max(middle) > 11
    assert middle[-1] < 0.5 * max(middle)
    assert sum(n > LIT for n in run[-1]) > 0.2 * WIDTH**2  # while others are still lit
    for x, y in itertools.product(range(0, WIDTH, 6), repeat=2):
        block = [(y + j) * WIDTH + x + i for i in range(6) for j in range(6)]
        bursts, bursting = 0, False
        for sheet in run:
            average = statistics.mean(sheet[p] for p in block)
            bursts += not bursting and average > 5
            bursting = average > 5 or (bursting and average > 3)
        assert bursts <= 1  # even where two waves met
