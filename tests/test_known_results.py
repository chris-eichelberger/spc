"""Whole runs against theory."""

import itertools
import math
import random
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import pytest

from spc.config import parse_config
from spc.energy import SLACK
from spc.engine import Compartment
from spc.language import parse_program
from spc.protein import Protein
from spc.runner import Simulation, load
from spc.space import Mixed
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
    """The original documentation derives (sqrt(5) - 1) / 2 = 0.618 for the share of ones."""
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
            # Every spare part that was borrowed has been given back.
            assert final.pop("spare()") == 3500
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


def scarcest(*amounts: float) -> float:
    """Reactions in a tick in predation's 2,000 places. In each, whichever is scarcest decides."""
    per_place = [n / 2000 for n in amounts]
    total = 0.0
    few = [0.0] * len(per_place)  # the chance of having fewer than k of each
    for k in range(1, 12):
        few = [
            f + math.exp(-x) * x ** (k - 1) / math.factorial(k - 1)
            for f, x in zip(few, per_place, strict=True)
        ]
        total += math.prod(1 - f for f in few)
    return 2000 * total


def expected_predation(ticks: int) -> list[tuple[float, float]]:
    """Average sheep and wolves at every tick, worked out from the rules and nothing else."""
    sheep, wolves, grass, soil = 700.0, 200.0, 4000.0, [0.0, 0.0, 0.0]
    rows = [(sheep, wolves)]
    for _ in range(ticks):
        births = scarcest(92, sheep, grass)
        kills = scarcest(800, sheep, wolves)
        deaths = scarcest(80, wolves)
        # Nearly every spring is wound, and only some soil finds an enzyme to help it grow.
        grown = scarcest(2000, 2000, sum(soil)) / sum(soil) if sum(soil) else 0
        steps = [grown * amount for amount in soil]
        sheep += births - kills
        wolves += kills / 2 - deaths
        grass += steps[2] - births
        soil[0] += kills / 2 + deaths - steps[0]
        soil[1] += steps[0] - steps[1]
        soil[2] += steps[1] - steps[2]
        rows.append((sheep, wolves))
    return rows


def predation(seed: int) -> list[dict[str, int]]:
    return counts(simulate("predation", seed=seed, ticks=600))


@pytest.fixture(scope="module")
def predation_runs() -> list[list[dict[str, int]]]:
    with ProcessPoolExecutor(WORKERS) as pool:
        return list(pool.map(predation, range(12)))


def test_predation_rates_follow_the_law_of_mass_action(
    predation_runs: list[list[dict[str, int]]],
) -> None:
    """The basis of the Lotka-Volterra equations.

    An animal can take part in one reaction in a tick, so enzymes sometimes want the same one. That
    makes each reaction a few per cent slower than it would be alone.
    """
    enzymes = {
        "sheep_breeds": (92, ["sheep", "grass"]),
        "wolf_hunts": (800, ["sheep", "wolves"]),
        "wolf_dies": (80, ["wolves"]),
    }
    for name, (copies, eaten) in enzymes.items():
        found = expected = 0.0
        for rows in predation_runs:
            for before, after in itertools.islice(itertools.pairwise(rows), 0, None, 10):
                found += after[f"{name} reactions"]
                expected += scarcest(copies, *(before[thing] for thing in eaten))
        assert 0.93 < found / expected < 1.01


def lag(first: Sequence[float], second: Sequence[float]) -> int:
    """How many ticks later the second series does what the first did."""
    return max(
        range(120), key=lambda n: statistics.correlation(first[: len(first) - n], second[n:])
    )


def test_wolves_and_sheep_cycle_as_predicted(predation_runs: list[list[dict[str, int]]]) -> None:
    predicted = expected_predation(600)
    for t in range(0, 201, 20):  # later, chance has moved the runs out of step
        for name, expected in zip(("sheep", "wolves"), predicted[t], strict=True):
            found = [rows[t][name] for rows in predation_runs]
            # One run differs from another by up to 17%, and wolves are about 3% above the theory.
            error = statistics.stdev(found) / math.sqrt(len(found))
            assert error < 0.08 * expected
            assert statistics.mean(found) == pytest.approx(
                expected, abs=4 * error + 0.04 * expected
            )
    predicted_lag = lag(*zip(*predicted, strict=True))
    assert 40 < predicted_lag < 55  # about a quarter of a cycle of 194 ticks
    for rows in predation_runs:
        sheep, wolves = ([row[name] for row in rows] for name in ("sheep", "wolves"))
        # They go on swinging, and wolves follow sheep by about a quarter of a cycle.
        for part in (sheep[300:], wolves[300:]):
            assert max(part) > 1.4 * min(part) > 0
        assert lag(sheep, wolves) == pytest.approx(predicted_lag, abs=12)


@pytest.mark.parametrize(("light", "springs"), [(300, 300), (50, 1000), (1000, 50)])
def test_light_is_absorbed_as_predicted(light: int, springs: int) -> None:
    """In each place, the packets or the slack springs decide, whichever are scarcer."""
    absorbed = []
    for seed in range(300):
        made = Compartment(
            {}, Mixed(ExactCounts(), 100), random.Random(seed), conserve_energy=True, light=light
        )
        made.add(SLACK, springs)
        made.tick()
        absorbed.append(made.absorbed)
    error = statistics.stdev(absorbed) / math.sqrt(len(absorbed))
    assert statistics.mean(absorbed) == pytest.approx(
        expected_speed(light, springs, places=100), abs=4 * error + 1e-9
    )


# --- the Belousov-Zhabotinsky reaction


def bz(job: tuple[int, int, dict[str, int], str]) -> list[dict[str, int]]:
    """A run whose cerium starts as either kind."""
    seed, ticks, constants, cerium = job
    config = simulate("bz").config
    infuse = [
        item.model_copy(update={"particles": [cerium]}) if item.particles == ["cerium(3)"] else item
        for item in config.infuse
    ]
    constants = config.constants | constants
    return counts(simulate("bz", seed=seed, ticks=ticks, constants=constants, infuse=infuse))


def bursts(cerium: Sequence[float]) -> list[int]:
    """When each burst began, from the cerium(4) in each place on average."""
    found, bursting = [], cerium[0] > 1
    for t, n in enumerate(cerium):
        if not bursting and n > 2:
            found.append(t)
        bursting = n > 2 or (bursting and n > 1)
    return found


def expected_cerium(ticks: int) -> list[float]:
    """Cerium(4) in each place, worked out from the rules with nothing fitted.

    Enzymes act one after another through the tick, so those that act later find less. What they
    make waits for the next tick. It treats the numbers of each particle in a place as independent,
    which they stop being once some have reacted. That makes the time between bursts up to 11% too
    long at these speeds, 4% at half of them and 2% at a quarter.
    """
    acid, bromide, bromate, spent, three, four = 0.2, 0.2, 5.0, 5.0, 4.0, 0.0
    parts = 5  # of a tick
    start, brake, burst, limit, reset, pump = (n / 200 / parts for n in (1, 120, 60, 20, 10, 4))

    def some(n: float) -> float:
        return 1 - math.exp(-n)

    rows = []
    for _ in range(ticks):
        made = [0.0] * 6
        for _ in range(parts):
            a = start * some(bromate) * some(bromide)
            b = brake * some(acid) * some(bromide)
            c = burst * some(bromate) * some(acid) * some(three)
            d = limit * (some(acid) - acid * math.exp(-acid))  # it takes two
            e = reset * some(four) * some(spent)
            f = pump * some(spent)
            acid, bromide, bromate = acid - b - c - 2 * d, bromide - a - b, bromate - a - c
            spent, three, four = spent - e - f, three - c, four - e
            new = (a + 2 * c, e, d + f, a + 2 * b + d, e, c)
            made = [m + n for m, n in zip(made, new, strict=True)]
        acid, bromide, bromate = acid + made[0], bromide + made[1], bromate + made[2]
        spent, three, four = spent + made[3], three + made[4], four + made[5]
        rows.append(four)
    return rows


def test_bz_keeps_time_and_recovers_from_any_start() -> None:
    jobs: list[tuple[int, int, dict[str, int], str]] = [
        (s, 2600, {}, "cerium(3)") for s in range(8)
    ]
    jobs += [(s, 2600, {}, "cerium(4)") for s in range(8, 12)]
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(bz, jobs))
    cerium = [[row["cerium(4)"] / 200 for row in run] for run in runs]
    gaps = [b - a for run in cerium for a, b in itertools.pairwise(bursts(run))]
    derived = bursts(expected_cerium(3000))
    assert 0.85 < statistics.mean(gaps) / (derived[-1] - derived[-2]) < 1
    assert statistics.stdev(gaps) < 0.12 * statistics.mean(gaps)
    # Of 4, wherever it began. The highest burst varies from run to run by about 0.18.
    highest = [max(run[1000:]) for run in cerium]
    assert statistics.mean(highest) == pytest.approx(3.35, abs=4 * 0.18 / math.sqrt(len(cerium)))
    assert min(highest) > 2.4
    assert all(min(run[1000:]) < 0.15 for run in cerium)


def test_bz_bursts_happen_in_the_order_of_the_real_reaction() -> None:
    """Bromous acid peaks first, then cerium(4), then bromide."""
    rows = bz((1, 2000, {}, "cerium(3)"))
    for start in bursts([row["cerium(4)"] / 200 for row in rows])[1:4]:
        near = range(start - 60, start + 250)
        peaks = [
            max(near, key=lambda t: rows[t][name])
            for name in ("bromous acid", "cerium(4)", "bromide")
        ]
        assert peaks == sorted(peaks)
        assert peaks[2] - peaks[0] > 50


def test_bz_needs_the_right_supply() -> None:
    """Too much bromate holds it in one state. In a closed beaker, more of it lasts for longer."""
    jobs = [
        (1, 1200, {"pumps": 16}, "cerium(3)"),
        (1, 2000, {"pumps": 0, "bromate": 1000}, "cerium(3)"),
        (1, 3500, {"pumps": 0, "bromate": 4000}, "cerium(3)"),
    ]
    with ProcessPoolExecutor(WORKERS) as pool:
        flooded, small, large = pool.map(bz, jobs)
    assert min(row["cerium(4)"] for row in flooded[600:]) > 700  # of 800
    ends = [bursts([row["cerium(4)"] / 200 for row in run]) for run in (small, large)]
    assert len(ends[0]) < len(ends[1])
    for run in (small, large):
        assert run[-1]["bromate"] < 40
        assert max(row["cerium(4)"] for row in run[-300:]) < 40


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
            made = Compartment(rules, Mixed(ExactCounts(), 1000), random.Random(seed))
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


# An enzyme with a substrate that never runs out, as each product turns straight back into it.
HOLDING = """
enzyme convert():
  consume substrate() when chance(500, 1000) hold
  when chance($react, 1000) emit substrate()
  when chance(30, 1000) release

enzyme block(): consume convert() hold when chance(30, 1000) release
"""
HOLDING_PLACES = 2000


def held(enzyme: int, substrate: int, inhibitor: int, react: int, seed: int) -> tuple[float, float]:
    """Once steady: reactions per tick, and how many enzymes hold a substrate."""
    rules = parse_program(HOLDING, {"react": react})
    made = Compartment(rules, Mixed(ExactCounts(), HOLDING_PLACES), random.Random(seed))
    for head, copies in (("convert", enzyme), ("substrate", substrate), ("block", inhibitor)):
        made.add(Protein(head), copies)
    for _ in range(200):
        made.tick()
    together = Protein("bound", Protein("convert"), Protein("substrate"))
    reactions = complexes = 0
    ticks = 1500
    for _ in range(ticks):
        reactions += sum(
            acting == together and reaction.kind == "react" for acting, reaction in made.tick()
        )
        complexes += made.store.count(together.__eq__)
    return reactions / ticks, complexes / ticks


def expected_held(enzyme: int, substrate: int, inhibitor: int, react: int) -> float:
    """How many enzymes hold a substrate when as many bind in each tick as come apart.

    A free enzyme meets something with chance 1 - (1 - 1 / places) ** copies. If it meets both a
    substrate and an inhibitor, either is equally likely to have the first turn.
    """
    apart = react / 1000 + (1 - react / 1000) * 0.03
    miss = 1 - 1 / HOLDING_PLACES
    complexes = blocked = 0.0
    for _ in range(5000):
        free = enzyme - complexes - blocked
        binds = 0.5 * (1 - miss ** (substrate - complexes))
        blocks = 1 - miss ** (inhibitor - blocked)
        complexes += 0.1 * (free * binds * (1 - blocks / 2) - apart * complexes)
        blocked += 0.1 * (free * blocks * (1 - binds / 2) - 0.03 * blocked)
    return complexes


def test_enzymes_that_hold_their_substrate_follow_michaelis_menten() -> None:
    """Nothing here is fitted: the top speed and both constants follow from the rules.

    With chances b to bind, c to react and u to release, and r = c + (1 - c) * u for coming apart,
    speed = c * E * S / (K * (1 + I / Ki) + S), where K = r * places / b, Ki = u * places, and S and
    I are what is free. An inhibitor that binds the enzyme raises K but not the top speed.
    """
    cases = [
        (enzyme, substrate, inhibitor, react)
        for enzyme, inhibitor, react in ((40, 0, 20), (80, 0, 20), (40, 0, 60), (40, 150, 20))
        for substrate in (60, 200, 800)
    ]
    cases.append((40, 200, 0, 0))  # binding alone, which must reach equilibrium
    jobs = [(*case, seed) for case in cases for seed in range(8)]
    with ProcessPoolExecutor(WORKERS) as pool:
        results = list(pool.map(held, *zip(*jobs, strict=True), chunksize=1))
    for i, case in enumerate(cases):
        enzyme, substrate, inhibitor, react = case
        c, group = react / 1000, results[8 * i : 8 * i + 8]
        complexes = expected_held(*case)
        for measured, predicted in zip(
            zip(*group, strict=True), (c * complexes, complexes), strict=True
        ):
            error = statistics.stdev(measured) / len(measured) ** 0.5
            assert statistics.mean(measured) == pytest.approx(predicted, abs=4 * error)
            assert error <= 0.05 * predicted  # so that this could fail
        if inhibitor == 0:
            # The textbook equation counts every meeting, though an enzyme that meets two substrates
            # in a tick can use only one. So it is too high, by a share of at most S / (2 * places).
            constant = (c + (1 - c) * 0.03) * HOLDING_PLACES / 0.5
            free = substrate - complexes
            textbook = enzyme * free / (constant + free)
            assert 1 - free / (2 * HOLDING_PLACES) <= complexes / textbook <= 1


def test_michaelis_menten_program_uses_up_its_substrate_on_time() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        runs = list(pool.map(partial(with_constants, "michaelis_menten", 1000), range(8)))
    free, complexes, product = 500.0, 0.0, 0.0
    for tick in range(1001):
        if tick % 10 == 0:
            for name, amount in (("substrate", free), ("bound", complexes), ("product", product)):
                average = statistics.mean(run[tick // 10][name] for run in runs)
                assert average == pytest.approx(amount, abs=15 if name != "bound" else 5)
        binds = (50 - complexes) * 0.5 * (1 - (1 - 1 / 2000) ** free)
        reacts, releases = 0.02 * complexes, 0.98 * 0.03 * complexes
        free += releases - binds
        complexes += binds - reacts - releases
        product += reacts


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
