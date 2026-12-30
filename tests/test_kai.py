"""The clock of cyanobacteria, against its published rates, using `spikes/kai_clock.py`."""

import itertools
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from math import sqrt

import pytest
from kai_clock import (
    EVERY,
    HALF,
    KAIA,
    KAIC,
    NONE,
    PROGRAM,
    RATES,
    SITES,
    TICK,
    S,
    constants,
    engine,
    periods,
    phosphorylated,
    rules_alone,
    settled_period,
    swing,
)

from spc.language import parse_particle, parse_program
from spc.reactions import Place, activate

FREE, TRAPPED = "free()", "trapped(kaiB(), kaiA())"


@pytest.mark.parametrize(
    ("changed", "reported"),
    [({}, 21), ({"adding": 0.56}, 30), ({"adding": 1.5}, 17), ({"half": 0.35}, 24)],
)
def test_the_published_equations_keep_the_reported_time(
    changed: dict[str, float], reported: float
) -> None:
    period = settled_period(phosphorylated(own_atp=False, hours=400, **changed))
    assert period == pytest.approx(reported, abs=1)


def test_the_program_uses_the_published_rates() -> None:
    names = ("none", "t", "both", "s")
    given = constants()
    for (start, end), (basal, effect) in RATES.items():
        name = f"{names[start]}_to_{names[end]}"
        without, full = basal * TICK * 1e6, max(basal + effect, 0) * TICK * 1e6
        if basal and full:  # it goes both with and without fresh ATP
            assert given[f"{name}_atp"] == pytest.approx(full, abs=1)
            assert given[name] == pytest.approx(without, abs=1)
        else:
            assert given[name] == pytest.approx(without + full, abs=1)
    assert given["kaiA"] / 1000 == pytest.approx(KAIA / 2 / KAIC, abs=0.001)  # in pairs
    assert given["spend"] / given["swap"] == pytest.approx(HALF / 2 / KAIC, abs=0.001)


def after(enzyme: str, *others: str, certain: str = "") -> list[str] | None:
    """What an enzyme makes of these, if the named step always happens and no other does."""
    chances = dict.fromkeys(constants(), 0) | ({certain: 1_000_000} if certain else {})
    rules = parse_program(PROGRAM.with_suffix(".spc").read_text(), chances)
    place = Place(parse_particle(other, rules) for other in others)
    reaction = activate(rules, parse_particle(enzyme, rules), place, random.Random(1))
    return None if reaction is None else sorted(map(str, reaction.emitted))


def kaic(state: int, atp: int, trap: str = FREE) -> str:
    t, s = SITES[state]
    return f"kaiC({t}, {s}, {atp}, {trap})"


def test_each_step_changes_only_what_it_should() -> None:
    names = ("none", "t", "both", "s")
    for start, end in RATES:
        step = f"{names[start]}_to_{names[end]}"
        for name in {step, f"{step}_atp"} & constants().keys():
            needs_atp = name.endswith("_atp") or RATES[start, end][0] == 0
            for state, own, other in itertools.product(range(4), (0, 1), (0, 1)):
                happens = state == start and own == needs_atp
                found = after(kaic(NONE, own), kaic(state, other), certain=name)
                assert found == ([kaic(end, other)] if happens else None)


def test_atp_is_spent_and_swapped() -> None:
    for state in range(4):
        assert after(kaic(NONE, 0), kaic(state, 1), certain="spend") == [kaic(state, 0)]
        assert after(kaic(NONE, 0), kaic(state, 0), certain="spend") is None
        assert after("kaiA()", kaic(state, 0), certain="swap") == [kaic(state, 1)]
        assert after("kaiA()", kaic(state, 1), certain="swap") is None


def test_kaib_traps_kaia_only_at_the_last_step() -> None:
    for state in range(4):
        trapped = [kaic(S, 1, TRAPPED)] if state == S else None
        assert after("kaiB()", kaic(state, 1), "kaiB()", "kaiA()") == trapped
        released = None if state == S else ["kaiA()", "kaiB()", kaic(state, 1)]
        assert after(kaic(NONE, 0), kaic(state, 1, TRAPPED)) == released
    assert after("kaiB()", kaic(S, 1), "kaiA()") is None  # it needs another KaiB


def test_it_keeps_time_as_its_rules_say_and_stops_with_too_much_kaia() -> None:
    ticks, runs = 5000, 8
    more = {"kaiA": round(1000 * 2.6 / 2 / KAIC)}  # twice as much
    with ProcessPoolExecutor(12) as pool:
        futures = [
            [pool.submit(measure, (seed, ticks, changed)) for seed in range(runs)]
            for measure, changed in ((engine, {}), (rules_alone, {}), (engine, more))
        ]
        clock, rules, stopped = [[future.result() for future in group] for group in futures]
    hours = [
        [cycle for one in series for cycle in periods(one, TICK * EVERY)]
        for series in (clock, rules)
    ]
    error = sqrt(sum(statistics.variance(cycles) / len(cycles) for cycles in hours))
    assert statistics.mean(hours[0]) == pytest.approx(statistics.mean(hours[1]), abs=4 * error)
    assert error < 1.5
    expected = swing(phosphorylated(own_atp=True)[-5000:])
    assert statistics.mean(map(swing, clock)) == pytest.approx(expected, rel=0.15)
    assert statistics.mean(map(swing, stopped)) < 0.1 * expected
    assert statistics.mean(map(statistics.mean, stopped)) > 0.75  # nearly all have a phosphate
