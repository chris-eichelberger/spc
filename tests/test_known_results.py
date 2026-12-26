"""Whole runs against theory, and against a run saved from the 2009 Java program."""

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


def share_of_ones(seed: int) -> float:
    rows = [r for r in simulate("nand", seed=seed).rows() if r["tick"] > 300]
    return statistics.mean(r["ones"] / (r["ones"] + r["zeros"]) for r in rows)


def test_nand_settles_at_the_golden_ratio() -> None:
    """The dissertation derives (sqrt(5) - 1) / 2 = 0.618 for the share of ones."""
    with ProcessPoolExecutor(WORKERS) as pool:
        shares = list(pool.map(share_of_ones, range(8)))
    assert statistics.mean(shares) == pytest.approx(0.618, abs=0.004)
    assert max(abs(s - 0.618) for s in shares) < 0.015


def test_nand_chain_moves_everything_to_the_last_stage() -> None:
    last = list(simulate("nand_chain", ticks=400, observe_every=400).rows())[-1]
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
