"""The equations for rings of KaiC, against clocks measured in test tubes."""

import numpy as np
import pytest
from kai_periods import (
    AIDED,
    AS_PRINTED,
    FIRST,
    LIN,
    RANGE,
    THEIR_HOURS,
    THEIR_TUBE,
    THEIRS,
    settled,
)
from kai_switch import sample


def test_measured_rates_let_the_clock_go_on_to_more_kaia_than_our_first_rules() -> None:
    assert np.isnan(settled(THEIRS, 3, FIRST)[0])
    hours, least, _ = settled(np.median(sample(300), axis=0), 3)
    assert hours == pytest.approx(LIN[3], abs=5)
    assert least < RANGE[3][0]  # a known fault: the waves go too deep


def test_gaining_the_second_phosphate_without_kaia_lets_the_clock_go_on_to_4() -> None:
    likely = np.median(sample(300), axis=0)
    assert np.isnan(settled(likely, 4, AIDED)[0])
    assert settled(likely, 4)[0] == pytest.approx(LIN[4], abs=5)
    assert np.isnan(settled(likely, 6)[0])  # real clocks fade too


def test_the_clock_runs_with_too_little_kaia() -> None:
    """A known fault. Real clocks fade with 0.5 uM."""
    assert np.isfinite(settled(np.median(sample(300), axis=0), 0.5)[0])


@pytest.mark.parametrize(("kaia", "hours"), THEIR_HOURS.items())
def test_the_published_model_gives_the_published_periods(kaia: float, hours: float) -> None:
    assert settled(THEIRS, kaia, AS_PRINTED, THEIR_TUBE)[0] == pytest.approx(hours, abs=0.3)


def test_the_published_model_stops_where_it_should() -> None:
    assert np.isnan(settled(THEIRS, 0.5, AS_PRINTED, THEIR_TUBE)[0])
    assert np.isnan(settled(THEIRS, 4.5, AS_PRINTED, THEIR_TUBE)[0])
