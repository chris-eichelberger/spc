"""Runs every program on both engines, and reports how far apart they are and how fast.

    uv run python spikes/compare_engines.py [runs] [processes] [program ...]

Each measurement is averaged over the runs, at the end and over the whole run. If the engines
behave alike, differences divided by their standard errors have a spread of about 1. Neither
engine is taken to be right: `tests/exact.py` can settle a difference, if the case is small.
"""

import json
import math
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from spc.config import parse_config
from spc.runner import load

PROGRAMS = Path(__file__).parent.parent / "programs"
ENGINES = ("reference", "fast")
TICKS = {"bz_waves": 160, "bz": 1200, "predation": 200, "nand": 300, "nand_nor": 200}

type Job = tuple[str, str, int]


def run(job: Job) -> tuple[dict[str, float], float]:
    """Measurements from one run, and the milliseconds that a tick took."""
    name, engine, seed = job
    path = PROGRAMS / f"{name}.json"
    config = parse_config(json.dumps(json.loads(path.read_text()) | {"seed": seed}))
    ticks = min(config.ticks, TICKS.get(name, 1000))
    simulation = load(path, config.model_copy(update={"ticks": ticks, "engine": engine}))
    start = time.perf_counter()
    rows = list(simulation.rows())
    spent = 1000 * (time.perf_counter() - start) / ticks
    found: dict[str, float] = {}
    for column in rows[0]:
        values = [value for row in rows if (value := row[column]) is not None]
        if column == "tick" or not values:
            continue
        found[f"{column}, average"] = statistics.fmean(values)
        for part in (4, 2, 1):  # after a quarter of the run, half of it, and all
            if (value := rows[(len(rows) - 1) // part][column]) is not None:
                found[f"{column}, at tick {rows[(len(rows) - 1) // part]['tick']}"] = value
    acting = [
        row["tick"] or 0
        for row in rows
        if any(row[f"{rule} reactions"] for rule in simulation.rules)
    ]
    found["last reaction"] = max(acting, default=0)
    found["heat"] = simulation.compartment.heat
    found["light absorbed"] = simulation.compartment.absorbed
    return found, spent


def main(runs: str = "24", processes: str = "10", *names: str) -> None:
    chosen = names or tuple(sorted(path.stem for path in PROGRAMS.glob("*.json")))
    jobs = [
        (name, engine, seed + 1000 * (engine == "fast"))
        for name in chosen
        for seed in range(int(runs))
        for engine in ENGINES
    ]
    measured: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    spent: dict[tuple[str, str], list[float]] = defaultdict(list)
    with ProcessPoolExecutor(int(processes)) as pool:
        for (name, engine, _), (found, taken) in zip(jobs, pool.map(run, jobs), strict=True):
            spent[name, engine].append(taken)
            for what, value in found.items():
                measured[name, engine][what].append(value)
    print(f"{'program':<18}{'reference':>10}{'fast':>9}{'':>8}  differences, in standard errors")
    for name in chosen:
        old, new = (statistics.median(spent[name, engine]) for engine in ENGINES)
        apart = []
        for what, first in measured[name, "reference"].items():
            second = measured[name, "fast"].get(what, [])
            if len(first) < 3 or len(second) < 3:
                continue
            error = math.hypot(*(statistics.stdev(v) / math.sqrt(len(v)) for v in (first, second)))
            gap = statistics.fmean(second) - statistics.fmean(first)
            apart.append((gap / error if error else math.inf * gap if gap else 0.0, what))
        worst, what = max(apart, key=lambda item: abs(item[0]))
        spread = math.sqrt(statistics.fmean(z * z for z, _ in apart if z) if any(apart) else 0)
        print(
            f"{name:<18}{old:>7.2f} ms{new:>6.2f} ms{old / new:>7.1f}x"
            f"  spread {spread:.2f} of {len(apart)}, most {worst:+.1f} ({what})"
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
