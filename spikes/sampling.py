"""How far can a capped sample be trusted?

Run with: uv run python spikes/sampling.py   (takes about a minute on 12 cores)

Runs programs whole and sampled, with several caps. Each is first made larger, by multiplying its
places and every amount, so that there is something to leave out.

  nand        how far the share of ones is from the whole run's, which should fall as 1/sqrt(kept)
  predation   whether sheep and wolves both last, as few wolves are left between their peaks
  tsp         how often the best round trip of eight cities is found, though it is rare at first
  memory      what a cap holds memory to, however many particles it stands for
"""

import itertools
import random
import statistics
import tracemalloc
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from math import dist, sqrt
from pathlib import Path

from spc.config import Config, parse_config
from spc.engine import LimitReached
from spc.runner import Simulation, load

PROGRAMS = Path(__file__).parent.parent / "programs"
WORKERS = 18


def larger(name: str, times: int, sample: int | None, seed: int) -> Simulation:
    """A program with this many times the volume, and everything in it."""
    path = PROGRAMS / f"{name}.json"
    config = parse_config(path.read_text(encoding="utf-8"))
    # Constants include amounts, but also chances and names, so only multiply what is infused.
    constants = config.constants
    infuse = [
        item.model_copy(
            update={
                "copies": times
                * (item.copies if isinstance(item.copies, int) else constants[item.copies[1:]])
            }
        )
        for item in config.infuse
    ]
    light = config.light if isinstance(config.light, int) else constants[config.light[1:]]
    changes = {
        "places": config.places * times,
        "infuse": infuse,
        "light": light * times,
        "sample": sample,
        "seed": seed,
        "limits": config.limits.model_copy(update={"particles": 10**7}),
    }
    return load(path, config.model_copy(update=changes))


def nand(sample: int | None, seed: int) -> tuple[float, int]:
    """The share of ones, once it has settled, and how many particles were kept."""
    simulation = larger("nand", 5, sample, seed)
    for _ in range(40):
        simulation.compartment.advance()
    ones, zeros = (o.measure(simulation.store) for o in reversed(simulation.observers[:2]))
    assert ones is not None
    assert zeros is not None
    kept = simulation.sample
    return ones / (ones + zeros), kept["particles"] if kept else simulation.store.total


def predation(sample: int | None, seed: int) -> tuple[int, int]:
    """The fewest sheep and wolves seen. A kind that has died out can't return."""
    simulation = larger("predation", 5, sample, seed)
    fewest = [10**9, 10**9]
    for _ in range(100):
        for _ in range(10):
            simulation.compartment.advance()
        for i, observer in enumerate(simulation.observers[:2]):
            fewest[i] = min(fewest[i], observer.measure(simulation.store) or 0)
    return fewest[0], fewest[1]


def cities(count: int) -> list[list[int]]:
    """Distances between cities placed at random, always the same ones."""
    rng = random.Random(1)
    where = [(rng.randrange(1000), rng.randrange(1000)) for _ in range(count)]
    return [[round(dist(a, b)) for b in where] for a in where]


def tsp(count: int, copies: int, sample: int | None, seed: int) -> Simulation:
    far = cities(count)
    each = range(count)
    config = {
        "enzymes": "tsp.spc",
        "seed": seed,
        "ticks": 100,
        "places": copies * count // 25,
        "sample": sample,
        "constants": {"all_cities": 2**count - 1},
        "conserve_mass": True,
        "infuse": [
            {"copies": copies * count**2, "particles": ["spare()"]},
            {"copies": 2 * copies, "particles": ["extend()", "close()", "refine()"]},
            {
                "copies": copies,
                "particles": [f"path({1 << i}, {1 << i}, 0, {1 << i})" for i in each],
            },
            {
                "copies": copies // 2,
                "particles": [
                    f"distance({1 << i}, {1 << j}, {far[i][j]})"
                    for i in each
                    for j in each
                    if i != j
                ],
            },
        ],
        "observe": [{"name": "best", "minimum": "tour(length, ...)"}],
        "limits": {"particles": 10**7},
    }
    source = (PROGRAMS / "tsp.spc").read_text(encoding="utf-8")
    return Simulation(Config.model_validate(config), source)


def shortest(count: int) -> int:
    """The best round trip, by trying them all."""
    far = cities(count)
    return min(
        sum(far[a][b] for a, b in itertools.pairwise((0, *order, 0)))
        for order in itertools.permutations(range(1, count))
    )


def best_tour(sample: int | None, seed: int) -> int | None:
    simulation = tsp(8, 200, sample, seed)
    for _ in range(60):
        simulation.compartment.advance()
    return simulation.observers[0].measure(simulation.store)


def memory(copies: int, sample: int, ticks: int = 15) -> tuple[int, int, float, float]:
    """Particles it stands for, the most kept, and the MB held after a tick and at most."""
    tracemalloc.start()
    simulation = tsp(12, copies, sample, 1)
    most, held = 0, 0
    for _ in range(ticks):
        simulation.compartment.advance()
        kept = simulation.sample
        assert kept is not None
        most = max(most, kept["particles"])
        held = max(held, tracemalloc.get_traced_memory()[0])
    return simulation.store.total, most, held / 1e6, tracemalloc.get_traced_memory()[1] / 1e6


def main() -> None:
    caps: Sequence[int | None] = (None, 8000, 4000, 2000, 1000, 500)
    with ProcessPoolExecutor(WORKERS) as pool:
        wires = {c: [pool.submit(nand, c, s) for s in range(32)] for c in caps}
        herds = {
            c: [pool.submit(predation, c, s) for s in range(36)]
            for c in (None, 20_000, 10_000, 5_000, 2_500, 1_250)
        }
        tours = {
            c: [pool.submit(best_tour, c, s) for s in range(108)]
            for c in (None, 10_000, 5000, 2500, 1250, 600)
        }
        sizes = {
            (n, c): pool.submit(memory, n, c)
            for n, c in ((200, 20_000), (2000, 20_000), (2_000_000, 20_000), (2_000_000, 5_000))
        }

        whole = statistics.mean(f.result()[0] for f in wires[None])
        print("NAND, 15,000 particles: share of ones")
        for cap, futures in wires.items():
            shares = [f.result()[0] for f in futures]
            kept = futures[0].result()[1]
            error = sqrt(statistics.mean((s - whole) ** 2 for s in shares))
            print(
                f"  cap {cap or 'none':>6}  kept {kept:>6}  mean {statistics.mean(shares):.4f}"
                f"  typical error {error:.4f}  x sqrt(kept) {error * sqrt(kept):.2f}"
            )
        print("Predation, 49,000 particles, 1,000 ticks")
        for cap, lows in herds.items():
            found = [f.result() for f in lows]
            print(
                f"  cap {cap or 'none':>6}  both last in {sum(min(f) > 0 for f in found)} of"
                f" {len(found)}; fewest sheep and wolves, typically"
                f" {statistics.median(f[0] for f in found):,.0f} and"
                f" {statistics.median(f[1] for f in found):,.0f}"
            )
        best = shortest(8)
        print(f"TSP, eight cities: best is {best:,}")
        for cap, ends in tours.items():
            lengths = [f.result() for f in ends]
            finished = [n for n in lengths if n is not None]
            excess = statistics.mean(finished) / best - 1
            print(
                f"  cap {cap or 'none':>6}  best in {lengths.count(best)} of {len(lengths)};"
                f" no tour in {lengths.count(None)}; on average {excess:.1%} longer"
            )
        print("Memory, TSP with twelve cities, 15 ticks")
        for (_, cap), size in sizes.items():
            stands_for, most, held, peak = size.result()
            print(
                f"  cap {cap:>6,}  for {stands_for:>14,} particles: kept at most {most:,};"
                f" {held:.0f} MB, {peak:.0f} within a tick"
            )


if __name__ == "__main__":
    try:
        main()
    except LimitReached as problem:
        print(problem)
