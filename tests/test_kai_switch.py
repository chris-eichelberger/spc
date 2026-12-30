"""Rings of KaiC that switch shape, in equations."""

import numpy as np
import pytest
from kai_clock import BOTH, HALF, KAIA, NONE, RATES, S, T
from kai_rings import COUNTS, PLACE, RING, STEP
from kai_switch import LEAVES, PUBLISHED, leaving, misfit, model, period, sample


def test_rings_that_never_suit_kaib_follow_the_equations_for_single_kaic() -> None:
    found = model(np.full(4, 20.0), hours=60)
    effect = KAIA / (HALF + KAIA)
    moves = np.zeros((4, 4))
    for (start, end), (basal, added) in RATES.items():
        moves[end, start] += basal + added * effect
        moves[start, start] -= basal + added * effect
    alone = np.array([1.0, 0, 0, 0])
    for share in found:
        alone = alone + STEP * moves @ (alone + STEP / 2 * moves @ alone)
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


def test_the_clock_runs_with_the_measured_rates() -> None:
    hours = period(PUBLISHED, 1, KAIA)
    assert hours is not None
    assert 24 < hours < 30
    assert period(PUBLISHED, 1, 4) is not None  # as real clocks do
    assert period(PUBLISHED, 1, 6) is None  # where they fade


def test_measurements_of_binding_alone_give_the_same_kind_of_energies() -> None:
    sets = np.median(sample(300), axis=0)
    assert sets[T] > sets[NONE] > 0  # against KaiB
    assert sets[S] < sets[BOTH] < 0  # for it
    assert misfit(sets[None])[0] < misfit(np.zeros((1, 4)))[0]
