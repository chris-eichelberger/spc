"""Whole runs against theory, and against a run saved from the 2009 Java program."""

import cmath
import itertools
import math
import statistics
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import pytest
from java2009 import run_fibonacci

from spc.config import parse_config
from spc.runner import Simulation, load

ROOT = Path(__file__).parent.parent
WORKERS = 8


def simulate(name: str, **changes: object) -> Simulation:
    path = ROOT / f"programs/{name}.json"
    return load(path, parse_config(path.read_text()).model_copy(update=changes))


def counts(simulation: Simulation) -> list[dict[str, int]]:
    """Every row, for runs whose measurements are never blank."""
    return [{k: v for k, v in row.items() if v is not None} for row in simulation.rows()]


def share_of_ones(seed: int) -> float:
    rows = [r for r in counts(simulate("nand", seed=seed)) if r["tick"] > 300]
    return statistics.mean(r["ones"] / (r["ones"] + r["zeros"]) for r in rows)


def test_nand_settles_at_the_golden_ratio() -> None:
    """The dissertation derives (sqrt(5) - 1) / 2 = 0.618 for the share of ones."""
    with ProcessPoolExecutor(WORKERS) as pool:
        shares = list(pool.map(share_of_ones, range(8)))
    assert statistics.mean(shares) == pytest.approx(0.618, abs=0.004)
    assert max(abs(s - 0.618) for s in shares) < 0.015


def test_nand_chain_moves_everything_to_the_last_stage() -> None:
    last = counts(simulate("nand_chain", ticks=400, observe_every=400))[-1]
    # A lone wire has no partner, so one can be left behind at each stage.
    assert last["stage 0"] <= 1
    assert last["stage 1"] <= 1
    assert last["stage 0"] + last["stage 1"] + last["stage 2"] == 300


def settled_fibonacci(seed: int) -> dict[str, int]:
    simulation = simulate("fibonacci", seed=seed, observe_every=800)
    list(simulation.rows())
    return {str(p): n for p, n in simulation.store.largest(100)}


def test_fibonacci_settles_on_its_answer() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for final in pool.map(settled_fibonacci, range(16)):
            assert final == {"answer(5, 5)": 100, "split()": 100, "join()": 100}


def finished_tsp(seed: int) -> tuple[list[int | None], list[list[int]], dict[tuple[int, int], int]]:
    """The shortest tour at each measurement, the tours at the end, and the distances."""
    simulation = simulate("tsp", seed=seed, observe_every=50)
    shortest = [row["shortest tour"] for row in simulation.rows()]
    final: dict[str | int, list[list[int]]] = {}
    for particle, _ in simulation.store.largest(10**6):
        numbers = [int(str(child)) for child in particle.children]
        final.setdefault(particle.head, []).append(numbers)
    assert "path" not in final
    return shortest, final["tour"], {(a, b): length for a, b, length in final["distance"]}


def test_tsp_ends_with_only_the_shortest_round_trip() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for shortest, tours, distances in pool.map(finished_tsp, range(8)):
            cities = {a for a, _ in distances}
            best = min(
                sum(distances[road] for road in itertools.pairwise([*trip, trip[0]]))
                for trip in itertools.permutations(cities)
            )
            assert shortest[0] is None
            assert shortest[-1] == best
            for length, *stops in tours:
                assert length == best
                assert sorted(stops) == sorted(cities)


def predation(seed: int) -> list[dict[str, int]]:
    return counts(simulate("predation", seed=seed, ticks=1000, observe_every=10))


def test_wolves_and_sheep_live_together() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for rows in pool.map(predation, range(8)):
            assert min(row["sheep"] for row in rows) >= 5
            assert min(row["wolves"] for row in rows) >= 30
            # The first boom in sheep feeds one in wolves.
            sheep_peak, wolf_peak = (
                max(rows[:50], key=lambda row: row[name])["tick"] for name in ("sheep", "wolves")
            )
            assert sheep_peak < wolf_peak


def oscillators(window: int, ticks: int, seed: int) -> list[complex]:
    """Average displacement and velocity at every tick, as a share of the first displacement."""
    rows = counts(simulate("oscillator", window=window, ticks=ticks, seed=seed))
    start = rows[0]["total displacement"]
    return [complex(r["total displacement"], r["total velocity"]) / start for r in rows]


def test_oscillators_that_step_together_follow_a_cosine() -> None:
    """A window that holds everything lets each of them step in every tick."""
    for t, average in enumerate(oscillators(200, 400, 1)):
        assert average.real == pytest.approx(math.cos(0.02 * t), abs=0.015)


def test_oscillators_that_drift_apart_fade_as_predicted() -> None:
    """If each steps with chance p in a tick, their average is (1 - p + p * exp(-iw)) ** ticks."""
    ticks = 1000
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(partial(oscillators, 100, ticks), range(8)))
    p = 0.472  # measured, as it depends on how many of each kind the window happens to hold
    for t in range(0, ticks + 1, 50):
        predicted = (1 - p + p * cmath.exp(-0.02j)) ** t
        assert statistics.mean(abs(run[t]) for run in runs) == pytest.approx(
            abs(predicted), abs=0.012
        )
        assert statistics.mean(run[t].real for run in runs) == pytest.approx(
            predicted.real, abs=0.03
        )


def saved_java_run() -> tuple[list[str], dict[int, list[int]]]:
    header, *rows = (ROOT / "tests/data/fibonacci5_java_2009.tsv").read_text().splitlines()
    names = header.split("\t")[1:]
    table = [[int(cell) for cell in row.split("\t")] for row in rows]
    return names, {row[0]: row[1:] for row in table}


def distances(java: bool, replicates: int) -> dict[tuple[int, str], float]:
    """How far the saved run is from ours, in standard deviations: one for each count."""
    names, saved = saved_java_run()
    run = partial(run_fibonacci, ticks=list(saved), java=java)
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(run, range(replicates)))
    found = {}
    for i, (tick, wanted) in enumerate(saved.items()):
        for name, count in zip(names, wanted, strict=True):
            ours = [r[i][name] for r in runs]
            # Counts are whole numbers, so treat a spread below 1 as 1.
            spread = max(1, statistics.stdev(ours))
            found[tick, name] = (count - statistics.mean(ours)) / spread
    return found


def test_with_the_2009_quirks_the_engine_matches_the_saved_java_run() -> None:
    found = distances(java=True, replicates=24)
    assert max(map(abs, found.values())) < 3.5, found
    assert statistics.fmean(z * z for z in found.values()) ** 0.5 < 1.5


def test_without_the_quirks_it_does_not() -> None:
    """So the test above can tell the difference."""
    found = distances(java=False, replicates=8)
    assert max(map(abs, found.values())) > 10
