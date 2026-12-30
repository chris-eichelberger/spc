"""Rings of KaiC that switch shape, in equations."""

import numpy as np
import pytest
from kai_clock import BOTH, HALF, KAIA, NONE, RATES, S, T
from kai_rings import COUNTS, PLACE, RING, STEP
from kai_switch import LEAVES, SECOND, leaving, misfit, model, moves, period, sample


@pytest.mark.parametrize("second", [0, SECOND])
def test_rings_that_never_suit_kaib_follow_the_equations_for_single_kaic(second: float) -> None:
    found = model(np.full(4, 20.0), hours=60, second=second)
    rates = RATES | {(T, BOTH): (second, sum(RATES[T, BOTH]) - second)}
    effect = KAIA / (HALF + KAIA)
    steps = np.zeros((4, 4))
    for (start, end), (basal, added) in rates.items():
        steps[end, start] += basal + added * effect
        steps[start, start] -= basal + added * effect
    alone = np.array([1.0, 0, 0, 0])
    for share in found:
        alone = alone + STEP * steps @ (alone + STEP / 2 * steps @ alone)
        assert share == pytest.approx(1 - alone[NONE], abs=1e-9)


def test_kaib_leaves_at_the_two_rates_that_were_measured() -> None:
    likely = np.median(sample(300), axis=0)
    ready = np.exp(-(COUNTS @ likely))
    rates = leaving(ready, 0, LEAVES, reaches=True)
    bare, full = PLACE[RING, 0, 0, 0], PLACE[0, 0, RING, 0]
    # Simon 2022, Fig. 4, with its errors
    assert rates[bare] == pytest.approx(0.086, abs=0.014)
    assert rates[full] == pytest.approx(0.0056, abs=0.0003)
    assert (rates <= LEAVES[0]).all()
    assert (rates >= LEAVES[1]).all()


def test_kaia_makes_kaib_leave_sooner_only_if_it_reaches_the_ring() -> None:
    even = np.ones(len(COUNTS))  # rings that spend as long in each shape
    alone, helped = (leaving(even, free, LEAVES, reaches=True) for free in (0.0, 4.0))
    assert (helped > alone).all()
    assert leaving(even, 4, LEAVES, reaches=False) == pytest.approx(alone)


def test_the_second_phosphate_comes_slowly_without_kaia_and_adp_slows_it() -> None:
    firsts, next_one = PLACE[0, RING, 0, 0], PLACE[0, RING - 1, 1, 0]
    without, added = moves()
    assert without[next_one, firsts] == pytest.approx(RING * SECOND)
    # KaiA's full effect is still that of 2007
    total = without[next_one, firsts] + added[next_one, firsts]
    assert total == pytest.approx(RING * sum(RATES[T, BOTH]))
    assert moves(atp=0.5)[0][next_one, firsts] == pytest.approx(RING * SECOND / 2)
    # Every ring that is lost turns into another
    assert without.sum(axis=0) == pytest.approx(np.zeros(len(COUNTS)))


def test_the_clock_runs_with_the_measured_rates() -> None:
    likely = np.median(sample(300), axis=0)
    hours = period(likely, 1, KAIA)
    assert hours is not None
    assert 20 < hours < 33


def test_the_second_phosphate_keeps_the_clock_going_when_atp_is_short() -> None:
    likely = np.median(sample(300), axis=0)
    assert period(likely, 0.5, KAIA, second=0) is None
    assert period(likely, 0.5, KAIA) is not None
    assert period(likely, 0.25, KAIA) is None  # a known fault: the real clock goes on


def test_measurements_of_binding_alone_give_the_same_kind_of_energies() -> None:
    sets = np.median(sample(300), axis=0)
    assert sets[T] > sets[NONE] > 0  # against KaiB
    assert sets[S] < sets[BOTH] < 0  # for it
    assert misfit(sets[None])[0] < misfit(np.zeros((1, 4)))[0]
