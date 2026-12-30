"""Rings of KaiC that switch shape, in equations."""

import numpy as np
import pytest
from kai_clock import BOTH, HALF, KAIA, NONE, RATES, S, T
from kai_rings import STEP
from kai_switch import PUBLISHED, misfit, model, period, sample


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


def test_the_published_energies_give_the_published_range() -> None:
    for kaia in (0.5, KAIA, 2.5):
        hours = period(PUBLISHED, 1, kaia, None)
        assert hours is not None
        assert 22 < hours < 29  # what they were chosen to give
    assert period(PUBLISHED, 1, 3.5, None) is None


def test_measurements_of_binding_alone_give_the_same_kind_of_energies() -> None:
    sets = np.median(sample(300), axis=0)
    assert sets[T] > sets[NONE] > 0  # against KaiB
    assert sets[S] < sets[BOTH] < 0  # for it
    assert misfit(sets[None])[0] < misfit(np.zeros((1, 4)))[0]
