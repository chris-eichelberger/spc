"""Trials of why real KaiC keeps more phosphate at its lowest than the equations say."""

import numpy as np
import pytest
from kai_depth import memory, speeds, with_stuck
from kai_periods import RANGE, THEIRS, Rules, settled
from kai_rings import COUNTS, RINGS
from kai_switch import mixture, swapping


def test_speeds_have_the_spread_asked_for() -> None:
    logs = np.log(speeds(0.3))
    assert logs.std() == pytest.approx(0.3)
    assert logs.mean() == pytest.approx(0)


def test_rings_of_one_speed_are_the_same_however_they_are_divided() -> None:
    assert settled(THEIRS, 1, Rules(speeds=(1, 1, 1))) == pytest.approx(settled(THEIRS, 1))


def test_exchange_leaves_rings_made_at_random_as_they_are() -> None:
    shares = (0.4, 0.3, 0.2, 0.1)
    rings = mixture(shares)
    table = np.tensordot(np.array(shares), swapping(), 1)
    assert table @ rings == pytest.approx(np.zeros(len(RINGS)), abs=1e-12)
    # and it never changes how much KaiC there is in all
    assert table.sum(axis=0) == pytest.approx(np.zeros(len(RINGS)))
    assert (COUNTS.sum(axis=1) == 6).all()


def test_a_ring_soon_falls_back_into_step() -> None:
    assert memory(THEIRS, 1, settled(THEIRS, 1)[0]) < 0.25


def test_neither_spread_nor_exchange_makes_the_waves_as_shallow_as_real_ones() -> None:
    plain, varied, mixed = (
        settled(THEIRS, 1, rules)[1]
        for rules in (Rules(), Rules(speeds=speeds(0.2)), Rules(exchange=0.2))
    )
    assert plain < varied < RANGE[1][0]
    assert mixed < plain + 0.5


def test_stuck_kaic_adds_a_floor() -> None:
    assert with_stuck(THEIRS, 1, 0, 0) == pytest.approx(settled(THEIRS, 1))
    assert with_stuck(THEIRS, 1, 0.1, 0)[1] > 10
