"""The equations for rings of KaiC, against clocks measured in test tubes."""

import numpy as np
import pytest
from kai_periods import (
    AS_PRINTED,
    FIRST,
    LIN,
    PULLED,
    RANGE,
    THEIR_HOURS,
    THEIR_TUBE,
    THEIRS,
    Rules,
    settled,
)
from kai_switch import sample


def test_measured_rates_let_the_clock_go_on_to_more_kaia_than_our_first_rules() -> None:
    assert np.isnan(settled(THEIRS, 3, FIRST)[0])
    hours, least, _ = settled(THEIRS, 3)
    assert hours == pytest.approx(LIN[3], abs=5)
    assert least < RANGE[3][0]  # a known fault: the waves go too deep


def test_how_soon_kaib_joins_decides_whether_the_clock_goes_on_to_4() -> None:
    assert settled(THEIRS, 4)[0] == pytest.approx(LIN[4], abs=5)
    assert np.isnan(settled(THEIRS, 4, PULLED)[0])
    assert np.isnan(settled(THEIRS, 6)[0])  # real clocks fade too


def test_the_likeliest_energies_still_stop_at_4() -> None:
    """A known fault. Real clocks go on, and so does this one if a ring could trap more KaiA."""
    likely = np.median(sample(300), axis=0)
    assert np.isfinite(settled(likely, 2)[0])
    assert np.isnan(settled(likely, 4)[0])
    assert np.isfinite(settled(likely, 4, Rules(room=24))[0])


@pytest.mark.parametrize(("kaia", "hours"), THEIR_HOURS.items())
def test_the_published_model_gives_the_published_periods(kaia: float, hours: float) -> None:
    assert settled(THEIRS, kaia, AS_PRINTED, THEIR_TUBE)[0] == pytest.approx(hours, abs=0.3)


def test_the_published_model_stops_where_it_should() -> None:
    assert np.isnan(settled(THEIRS, 0.5, AS_PRINTED, THEIR_TUBE)[0])
    assert np.isnan(settled(THEIRS, 4.5, AS_PRINTED, THEIR_TUBE)[0])
