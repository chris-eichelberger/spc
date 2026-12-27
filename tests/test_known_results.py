"""Whole runs against theory, and against a run saved from the 2009 Java program."""

import cmath
import itertools
import math
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import pytest
from java2009 import run_fibonacci, run_kinetics

from spc.config import parse_config
from spc.engine import Compartment
from spc.language import parse_program
from spc.protein import Protein
from spc.runner import Simulation, load
from spc.storage import ExactCounts

ROOT = Path(__file__).parent.parent
WORKERS = 12


def simulate(name: str, **changes: object) -> Simulation:
    path = ROOT / f"programs/{name}.json"
    return load(path, parse_config(path.read_text()).model_copy(update=changes))


def counts(simulation: Simulation) -> list[dict[str, int]]:
    """Every row, for runs whose measurements are never blank."""
    return [{k: v for k, v in row.items() if v is not None} for row in simulation.rows()]


def share_of_ones(seed: int) -> float:
    rows = [r for r in counts(simulate("nand", seed=seed)) if r["tick"] > 50]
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


def nand_chain(seed: int) -> list[dict[str, int]]:
    return counts(simulate("nand_chain", seed=seed))


def nand_chain_speed(wires: float) -> float:
    """In each of 5 places, the enzymes or the pairs of wires decide, whichever are scarcer."""
    enzymes, found = share_of(50, 5), share_of(round(wires), 5, 300)
    return 5 * sum(
        min(e, w // 2) * p * q for e, p in enumerate(enzymes) for w, q in enumerate(found)
    )


def test_nand_chain_runs_at_the_predicted_speed() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(nand_chain, range(20)))
    stages = [300.0, 0.0, 0.0]
    for t in range(101):
        for i, wires in enumerate(stages):
            average = statistics.mean(run[t][f"stage {i}"] for run in runs)
            assert average == pytest.approx(wires, abs=4)
        first, second = map(nand_chain_speed, stages[:2])
        stages = [stages[0] - first, stages[1] + first - second, stages[2] + second]


def settled_fibonacci(seed: int) -> dict[str, int]:
    simulation = simulate("fibonacci", seed=seed, observe_every=400)
    list(simulation.rows())
    return {str(p): n for p, n in simulation.store.largest(100)}


def test_fibonacci_settles_on_its_answer() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for final in pool.map(settled_fibonacci, range(16)):
            assert final == {"answer(5, 5)": 100, "split()": 100, "join()": 100}


def finished_tsp(seed: int) -> tuple[list[int | None], list[list[int]], dict[tuple[int, int], int]]:
    """The shortest tour at each measurement, the tours at the end, and the distances."""
    simulation = simulate("tsp", seed=seed, observe_every=10)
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
    return counts(simulate("predation", seed=seed, observe_every=10))


def test_wolves_and_sheep_live_together() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for rows in pool.map(predation, range(8)):
            assert min(row["sheep"] for row in rows) >= 10
            assert min(row["wolves"] for row in rows) >= 10
            # In the first 300 ticks, a boom in sheep feeds one in wolves.
            sheep_peak, wolf_peak = (
                max(rows[:30], key=lambda row: row[name])["tick"] for name in ("sheep", "wolves")
            )
            assert sheep_peak < wolf_peak


def share_of(copies: int, places: int, most: int = 60) -> list[float]:
    """The chance that a place holds 0, 1, 2... of these, as each lands in one at random."""
    return [
        math.comb(copies, n) * (1 / places) ** n * (1 - 1 / places) ** (copies - n)
        for n in range(min(copies, most) + 1)
    ]


def expected_speed(enzyme: int, substrate: int, places: int) -> float:
    """Reactions in a tick: in each place, whichever is scarcer decides."""
    return places * sum(
        min(e, s) * p * q
        for e, p in enumerate(share_of(enzyme, places))
        for s, q in enumerate(share_of(substrate, places))
    )


def oscillators(places: int, ticks: int, seed: int) -> list[complex]:
    """Average displacement and velocity at every tick, as a share of the first displacement."""
    rows = counts(simulate("oscillator", places=places, ticks=ticks, seed=seed))
    start = rows[0]["total displacement"]
    return [complex(r["total displacement"], r["total velocity"]) / start for r in rows]


def test_oscillators_that_step_together_follow_a_cosine() -> None:
    """In a single place, each of them steps in every tick."""
    for t, average in enumerate(oscillators(1, 400, 1)):
        assert average.real == pytest.approx(math.cos(0.02 * t), abs=0.015)


def test_oscillators_that_drift_apart_fade_as_predicted() -> None:
    """If each steps with chance p in a tick, their average is (1 - p + p * exp(-iw)) ** ticks."""
    ticks = 1000
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(partial(oscillators, 100, ticks), range(8)))
    p = expected_speed(100, 100, places=100) / 100
    for t in range(0, ticks + 1, 50):
        predicted = (1 - p + p * cmath.exp(-0.02j)) ** t
        assert statistics.mean(abs(run[t]) for run in runs) == pytest.approx(
            abs(predicted), abs=0.012
        )
        assert statistics.mean(run[t].real for run in runs) == pytest.approx(
            predicted.real, abs=0.03
        )


# --- reaction rates, which should behave as real ones do


def with_constants(name: str, ticks: int, seed: int, **constants: int) -> list[dict[str, int]]:
    config = parse_config((ROOT / f"programs/{name}.json").read_text())
    constants = config.constants | constants
    return counts(simulate(name, ticks=ticks, seed=seed, constants=constants))


def first_speed(enzyme: int, substrate: int) -> float:
    """Reactions in the first tick, averaged over many runs."""
    amounts = {"enzyme": enzyme, "substrate": substrate}
    return statistics.mean(
        with_constants("kinetics", 1, seed, **amounts)[1]["convert reactions"] for seed in range(60)
    )


def test_more_enzyme_or_more_substrate_makes_a_reaction_faster() -> None:
    cases = [(500, 200), (1000, 200), (2000, 200), (1000, 1000), (1000, 20000), (2000, 20000)]
    with ProcessPoolExecutor(WORKERS) as pool:
        speeds = list(pool.map(first_speed, *zip(*cases, strict=True)))
    for case, speed in zip(cases, speeds, strict=True):
        # Counts vary by about their square root; allow four standard errors of 60 runs.
        assert speed == pytest.approx(expected_speed(*case, 5000), abs=4 * (speed / 60) ** 0.5)
    # Doubling the enzyme nearly doubles the speed, whether substrate is scarce or plentiful.
    assert speeds[1] / speeds[0] == pytest.approx(1.9, abs=0.15)
    assert speeds[2] / speeds[1] == pytest.approx(1.9, abs=0.15)
    assert 1.95 < speeds[5] / speeds[4] < 2.05


def test_speed_follows_mass_action_when_all_is_scarce_and_the_enzyme_when_it_is_not() -> None:
    assert expected_speed(100, 100, 5000) == pytest.approx(100 * 100 / 5000, rel=0.02)
    assert expected_speed(1000, 50000, 5000) == pytest.approx(1000, rel=0.001)


def test_bystanders_make_no_difference() -> None:
    rules = parse_program("enzyme convert(): consume substrate() emit product()")
    speeds = []
    for bystanders in (0, 4000):
        total = 0
        for seed in range(100):
            made = Compartment(rules, ExactCounts(), 1000, random.Random(seed))
            for head, copies in (("convert", 200), ("substrate", 200), ("idle", bystanders)):
                made.add(Protein(head), copies)
            total += len(made.tick())
        speeds.append(total / 100)
    for speed in speeds:
        assert speed == pytest.approx(expected_speed(200, 200, 1000), abs=2.5)


def test_substrate_runs_down_at_the_expected_speed() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(partial(with_constants, "kinetics", 50), range(8)))
    left = 1000.0
    for t in range(51):
        assert statistics.mean(run[t]["substrate"] for run in runs) == pytest.approx(left, abs=20)
        left -= expected_speed(1000, round(left), 5000)


BINDING = """
enzyme collide(): consume free() substrate() emit complex()
enzyme part(): consume complex() when chance(25, 1000) emit free() substrate()
"""
BINDING_PLACES = 400
HELPERS = {"collide": 5, "part": 2}  # in each place, on average
# Each `part` in the same place as a complex has a try at it, and their number is Poisson.
RELEASE = 1 - math.exp(-HELPERS["part"] * 25 / 1000)


def bound_speed(enzyme: int, substrate: int, seed: int) -> float:
    """How often complexes come apart per tick, once the number of them is steady."""
    rules = parse_program(BINDING)
    made = Compartment(rules, ExactCounts(), BINDING_PLACES, random.Random(seed))
    for head, copies in (("free", enzyme), ("substrate", substrate)):
        made.add(Protein(head), copies)
    for head, copies in HELPERS.items():
        made.add(Protein(head), copies * BINDING_PLACES)
    for _ in range(100):
        made.tick()
    return statistics.mean(
        sum(enzyme.head == "part" for enzyme, _ in made.tick()) for _ in range(600)
    )


def test_enzymes_that_stay_bound_follow_michaelis_menten() -> None:
    """Nothing here is fitted: the top speed and the constant both follow from the rules.

    An enzyme and a substrate meet with chance 1 / places, and a complex parts with chance RELEASE.
    So the top speed is RELEASE * enzyme, and the constant is RELEASE * places.
    """
    constant = RELEASE * BINDING_PLACES
    cases = [(20, 10), (20, 20), (20, 40), (20, 160), (40, 160)]
    jobs = [(*case, seed) for case in cases for seed in range(8)]
    with ProcessPoolExecutor(WORKERS) as pool:
        speeds = list(pool.map(bound_speed, *zip(*jobs, strict=True)))
    for i, (enzyme, substrate) in enumerate(cases):
        # The equation is about free substrate, which is what complexes don't hold.
        b = enzyme + substrate + constant
        complexes = (b - math.sqrt(b * b - 4 * enzyme * substrate)) / 2
        free = substrate - complexes
        predicted = RELEASE * enzyme * free / (constant + free)
        assert statistics.mean(speeds[8 * i : 8 * i + 8]) == pytest.approx(predicted, rel=0.07)


# Average reactions in 11 ticks for each amount of substrate, over 20 runs, from
# reference/documentation/cheminfo/vmax.ods. The published figure divided these by the seconds
# that the computer took.
JAVA_KINETICS = {
    100: 77.95, 300: 203.95, 700: 335.75, 1000: 368.05, 1300: 377.6, 2000: 353.25,
    3000: 272.6, 5000: 184.6, 7000: 136.65,
}  # fmt: skip


def java_kinetics(substrate: int) -> float:
    return statistics.mean(run_kinetics(seed, substrate) for seed in range(40))


def test_with_the_2009_quirks_the_engine_matches_the_saved_kinetics() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        averages = pool.map(java_kinetics, JAVA_KINETICS)
        for saved, average in zip(JAVA_KINETICS.values(), averages, strict=True):
            assert average == pytest.approx(saved, rel=0.06)


def nand_with_cofactor(cofactor: int, seed: int) -> list[dict[str, int]]:
    return with_constants("nand_cofactor", 60, seed, cofactor=cofactor)


def expected_nand_speed(cofactor: int) -> float:
    """In each place, the scarcest of pairs of wires, enzymes and cofactors decides."""
    wires, enzymes, cofactors = (share_of(n, 1000, 30) for n in (2000, 1000, cofactor))
    return 1000 * sum(
        min(w // 2, e, c) * p * q * r
        for w, p in enumerate(wires)
        for e, q in enumerate(enzymes)
        for c, r in enumerate(cofactors)
    )


def test_nand_with_a_cofactor_follows_its_rate_equation() -> None:
    """Each reaction changes the share of ones, a, by 1 - a - a * a wires on average.

    The solution is close to the exponential fitted in 2009, but isn't one.
    """
    root5, settled = math.sqrt(5), (math.sqrt(5) - 1) / 2
    amounts = [0, 100, 500, 2000, 8000]
    jobs = [(cofactor, seed) for cofactor in amounts for seed in range(8)]
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(nand_with_cofactor, *zip(*jobs, strict=True)))
    speeds = []
    for i, cofactor in enumerate(amounts):
        group, speed = runs[8 * i : 8 * i + 8], expected_nand_speed(cofactor)
        measured = statistics.mean(row["nand reactions"] for rows in group for row in rows[1:])
        assert measured == pytest.approx(speed, rel=0.03)
        speeds.append(measured)
        for t in range(61):
            u = (settled - 0.5) / (settled + 1.5) * math.exp(-root5 * speed / 2000 * t)
            share = (settled - u * (settled + 1)) / (1 + u)
            assert statistics.mean(rows[t]["ones"] for rows in group) / 2000 == pytest.approx(
                share, abs=0.015
            )
    assert speeds == sorted(speeds)  # more cofactor never slows it, as it did in 2009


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
