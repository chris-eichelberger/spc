"""The clock of cyanobacteria, against its published rates, using `spikes/kai_clock.py`."""

import itertools
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from math import sqrt

import pytest
from kai_clock import (
    ADDING,
    EVERY,
    HALF,
    KAIA,
    KAIC,
    NONE,
    PROGRAM,
    RATES,
    SITES,
    SWAP,
    TICK,
    S,
    constants,
    engine,
    periods,
    program,
    published,
    rules_alone,
    settled_period,
    swing,
)

from spc.language import parse_particle, parse_program
from spc.reactions import Place, activate

FREE, TRAPPED = "free()", "trapped(kaiB(), kaiA())"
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


def after(enzyme: str, *others: str, certain: str = "") -> list[str] | None:
    """What an enzyme makes of these, if the named step always happens and no other does."""
    chances = dict.fromkeys(constants(), 0) | ({certain: 1_000_000} if certain else {})
    rules = parse_program(PROGRAM.with_suffix(".spc").read_text(), chances)
    place = Place(parse_particle(other, rules) for other in others)
    reaction = activate(rules, parse_particle(enzyme, rules), place, random.Random(1))
    return None if reaction is None else sorted(map(str, reaction.emitted))


def kaic(state: int, atp: int, trap: str = FREE) -> str:
    t, s = SITES[state]
    return f"kaiC(energy({t}), energy({s}), energy({atp}), {trap})"


def test_each_step_changes_only_what_it_should() -> None:
    for start, end in RATES:
        step = f"{NAMES[start]}_to_{NAMES[end]}"
        for name in {step, f"{step}_atp"} & constants().keys():
            needs_atp = name.endswith("_atp") or RATES[start, end][0] == 0
            for state, atp in itertools.product(range(4), (0, 1)):
                found = after(kaic(NONE, 0), kaic(state, atp), certain=name)
                if state != start or atp != needs_atp:
                    assert found is None
                    continue
                # A phosphate comes from ATP, and goes back to ADP if that is what is there.
                assert found == [kaic(end, 0 if (start, end) in ADDING else 1)]


def test_atp_is_burned_and_swapped() -> None:
    for state in range(4):
        assert after(kaic(NONE, 0), kaic(state, 1), certain="burn") == [kaic(state, 0)]
        assert after(kaic(NONE, 0), kaic(state, 0), certain="burn") is None
        for old, new in itertools.product((0, 1), repeat=2):
            found = after("kaiA()", kaic(state, old), f"energy({new})", certain="swap")
            assert found == (None if old == new else [f"energy({old})", kaic(state, new)])


def test_kaib_traps_kaia_only_at_the_last_step() -> None:
    for state in range(4):
        trapped = [kaic(S, 1, TRAPPED)] if state == S else None
        assert after("kaiB()", kaic(state, 1), "kaiB()", "kaiA()") == trapped
        released = None if state == S else ["kaiA()", "kaiB()", kaic(state, 1)]
        assert after(kaic(NONE, 0), kaic(state, 1, TRAPPED)) == released
    assert after("kaiB()", kaic(S, 1), "kaiA()") is None  # it needs another KaiB


def test_it_keeps_time_and_burns_atp_as_its_rules_say() -> None:
    more = {"kaiA": round(1000 * 2.6 / 2 / KAIC)}  # twice as much
    with ProcessPoolExecutor(12) as pool:
        futures = [
            [pool.submit(measure, (seed, ticks, changed)) for seed in range(runs)]
            for measure, changed, ticks, runs in (
                (engine, {}, 6000, 12),
                (rules_alone, {}, 6000, 12),
                (engine, more, 3500, 3),
            )
        ]
        found = [[future.result() for future in group] for group in futures]
    clock, rules, stopped = [[shares for shares, _ in group] for group in found]
    hours = [
        [cycle for one in series for cycle in periods(one, TICK * EVERY)]
        for series in (clock, rules)
    ]
    error = sqrt(sum(statistics.variance(cycles) / len(cycles) for cycles in hours))
    assert statistics.mean(hours[0]) == pytest.approx(statistics.mean(hours[1]), abs=4 * error)
    assert error < 1.5
    phosphate, burned = program()
    expected = swing(phosphate[-5000:])
    assert statistics.mean(map(swing, clock)) == pytest.approx(expected, rel=0.2)
    assert statistics.mean(map(swing, stopped)) < 0.1 * expected
    assert statistics.mean(map(statistics.mean, stopped)) > 0.75  # nearly all have a phosphate
    for group in found[:2]:
        cost = statistics.mean(atp for _, atp in group)
        assert cost == pytest.approx(burned[-5000:].mean(), rel=0.1)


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
