"""The clock of cyanobacteria, against its published rates, using `spikes/kai_clock.py`."""

import itertools
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from math import sqrt

import pytest
from kai_clock import (
    ADDING,
    BOTH,
    CI,
    EVERY,
    HALF,
    KAIA,
    KAIC,
    NONE,
    PROGRAM,
    RATES,
    REFILL,
    SITES,
    SWAP,
    TICK,
    Run,
    S,
    constants,
    direct,
    engine,
    program,
    published,
    rules_alone,
    settled_period,
)

from spc.language import parse_particle, parse_program
from spc.reactions import Place, activate

FREE, HELD, TRAPPED = "grip(kaiB())", "grip(kaiA(), kaiB())", "grip(full(), kaiB(), kaiA())"
NAMES = ("none", "t", "both", "s")


@pytest.mark.parametrize(
    ("changed", "reported"),
    [({}, 21), ({"adding": 0.56}, 30), ({"adding": 1.5}, 17), ({"half": 0.35}, 24)],
)
def test_the_published_equations_keep_the_reported_time(
    changed: dict[str, float], reported: float
) -> None:
    assert settled_period(published(hours=400, **changed)) == pytest.approx(reported, abs=1)


def test_the_program_uses_the_published_rates() -> None:
    given = constants()
    for (start, end), (basal, effect) in RATES.items():
        name = f"{NAMES[start]}_to_{NAMES[end]}"
        without, full = basal * TICK * 1e6, max(basal + effect, 0) * TICK * 1e6
        if basal and full:  # it goes both with and without ATP
            assert given[f"{name}_atp"] == pytest.approx(full, abs=1)
            assert given[name] == pytest.approx(without, abs=1)
        else:
            assert given[name] == pytest.approx(without + full, abs=1)
    assert given["kaiA"] / 1000 == pytest.approx(KAIA / 2 / KAIC, abs=0.001)  # in pairs
    assert given["burn"] / given["swap"] == pytest.approx(HALF / 2 / KAIC, abs=0.001)
    assert given["swap"] == SWAP * 1e6
    opening, refill = (given[name] / 1e6 / TICK for name in ("ci_burn", "ci_refill"))  # per hour
    assert refill == pytest.approx(REFILL)
    assert 24 / (1 / opening + 1 / refill) == pytest.approx(CI, abs=0.01)


def after(enzyme: str, *others: str, certain: str = "") -> list[str] | None:
    """What an enzyme makes of these, if the named step always happens and no other does."""
    chances = dict.fromkeys(constants(), 0) | ({certain: 1_000_000} if certain else {})
    rules = parse_program(PROGRAM.with_suffix(".spc").read_text(), chances)
    place = Place(parse_particle(other, rules) for other in others)
    reaction = activate(rules, parse_particle(enzyme, rules), place, random.Random(1))
    return None if reaction is None else sorted(map(str, reaction.emitted))


def kaic(state: int, atp: int, ci: int = 1, grip: str = FREE) -> str:
    t, s = SITES[state]
    return f"kaiC(energy({t}), energy({s}), energy({atp}), energy({ci}), {grip})"


def beside(*others: str, certain: str = "", water: int = 1) -> list[str] | None:
    """What a KaiC makes of its neighbour, with ATP or ADP in the water."""
    return after(kaic(NONE, 0), *others, f"energy({water})", certain=certain)


def test_each_step_changes_only_what_it_should() -> None:
    for start, end in RATES:
        step = f"{NAMES[start]}_to_{NAMES[end]}"
        for name in {step, f"{step}_atp"} & constants().keys():
            needs_atp = name.endswith("_atp") or RATES[start, end][0] == 0
            for state, atp in itertools.product(range(4), (0, 1)):
                found = beside(kaic(state, atp), certain=name)
                if state != start or atp != needs_atp:
                    assert found is None
                    continue
                # A phosphate comes from ATP, and goes back to ADP if that is what is there.
                assert found == ["energy(1)", kaic(end, 0 if (start, end) in ADDING else 1)]


def test_atp_is_burned_and_swapped() -> None:
    for state in range(4):
        assert beside(kaic(state, 1), certain="burn") == ["energy(1)", kaic(state, 0)]
        assert beside(kaic(state, 0), certain="burn") is None
        for old, new in itertools.product((0, 1), repeat=2):
            found = after("kaiA()", kaic(state, old), f"energy({new})", certain="swap")
            assert found == (None if old == new else [f"energy({old})", kaic(state, new)])


def test_the_second_part_burns_and_refills() -> None:
    for state, atp in itertools.product(range(4), (0, 1)):
        closed, opened = kaic(state, atp, 1), kaic(state, atp, 0)
        assert beside(closed, certain="ci_burn") == ["energy(1)", opened]
        assert beside(opened, certain="ci_burn") is None
        assert beside(opened, certain="ci_refill") == ["energy(0)", closed]
        assert beside(opened, certain="ci_refill", water=0) is None
    assert beside(kaic(S, 1, 0, HELD), certain="ci_refill") is None  # KaiB keeps it open


def test_kaib_binds_an_open_kaic_and_then_kaia() -> None:
    for state in range(4):
        opened, held, trapped = (kaic(state, 1, 0, grip) for grip in (FREE, HELD, TRAPPED))
        assert after("kaiB()", opened, "kaiB()") == ([held] if state in (BOTH, S) else None)
        assert after("kaiB()", held, "kaiA()") == ([trapped] if state == S else None)
        assert after("kaiB()", kaic(state, 1, 1), "kaiB()", "kaiA()") is None
        assert after("kaiB()", trapped, "kaiB()", "kaiA()") is None
        assert after("kaiB()", opened, "kaiA()") is None  # it needs another KaiB
        # It keeps KaiA only at the last step, and KaiB only at the last two.
        let_go = {S: None, BOTH: ["energy(1)", "kaiA()", held]}.get(
            state, ["energy(1)", "kaiA()", "kaiB()", opened]
        )
        assert beside(trapped) == let_go
        assert beside(held) == (None if state in (BOTH, S) else ["energy(1)", "kaiB()", opened])


def test_it_keeps_time_and_burns_atp_as_its_rules_say() -> None:
    # They all start in step, so averages over short runs compare better than hours in a cycle.
    hours, runs = 50, 12
    light = {"light": constants()["light"]}  # unchanged; this measures from the start
    with ProcessPoolExecutor(12) as pool:
        futures = [
            [pool.submit(measure, (seed, round(hours / TICK), light)) for seed in range(runs)]
            for measure in (engine, rules_alone)
        ]
        found = [[future.result() for future in group] for group in futures]
    phosphate, burned = program(hours=hours + 1)

    def average(group: list[Run], hour: int) -> tuple[float, float]:
        here = [shares[round(hour / TICK / EVERY)] for shares, _ in group]
        return statistics.mean(here), statistics.stdev(here) / sqrt(runs)

    for hour in range(4, hours, 4):
        (clock, error), (rules, other) = (average(group, hour) for group in found)
        assert clock == pytest.approx(rules, abs=4 * sqrt(error**2 + other**2) + 0.01)
        assert error < 0.05
    for group in found:
        peak, trough, again = (average(group, hour)[0] for hour in (16, 34, 48))
        assert peak == pytest.approx(phosphate[round(16 / TICK)], abs=0.03)
        assert trough < peak - 0.2
        assert again > trough + 0.2
        cost = statistics.mean(atp for _, atp in group)
        assert cost == pytest.approx(burned[: round(hours / TICK)].mean(), rel=0.05)


def test_it_stops_if_the_second_part_cannot_burn_atp() -> None:
    changed = {"light": constants()["light"], "ci_burn": 0}
    with ProcessPoolExecutor(4) as pool:
        found = [shares for shares, _ in pool.map(engine, [(n, 2500, changed) for n in range(4)])]
    late = [share for shares in found for share in shares[round(16 / TICK / EVERY) :]]
    assert min(late) > 0.7  # it stays phosphorylated, as the real mutant does
    assert program(ci=0, hours=100)[0][-1] == pytest.approx(statistics.mean(late), abs=0.02)


def test_adp_hurts_the_period_only_if_it_speeds_up_losing_phosphate() -> None:
    for only_adding, change in ((True, 1), (False, -5)):
        fresh, short = (
            settled_period(direct(atp=atp, second=True, only_adding=only_adding, hours=400))
            for atp in (1, 0.8)
        )
        assert fresh is not None
        assert short is not None
        assert short - fresh == pytest.approx(change, abs=1.5)


def test_a_closed_tube_runs_down_as_derived() -> None:
    water, hours, runs = 10, 30, 6
    changed = {"light": 0, "atp": 1000 * water}
    with ProcessPoolExecutor(6) as pool:
        jobs = [(seed, round(hours / TICK), changed) for seed in range(runs)]
        found = [shares for shares, _ in pool.map(engine, jobs)]
    expected = program(water=water, hours=hours + 1)[0]
    for hour in (6, 18, 30):
        here = [shares[round(hour / TICK / EVERY)] for shares in found]
        error = statistics.stdev(here) / sqrt(runs)
        ideal = expected[round(hour / TICK)]
        assert statistics.mean(here) == pytest.approx(ideal, abs=4 * error + 0.03)
