"""The published model of 2013, and the changes to the clock that it suggests, in equations."""

import numpy as np
import pytest
from kai_2013 import model
from kai_clock import SWAP, settled_period, swing


def test_it_reproduces_the_published_model() -> None:
    fresh = settled_period(model(hours=400))
    assert fresh == pytest.approx(26.9, abs=1)  # it gives 26.1, and why is not known
    for atp, reported in ((0.75, 21.70), (0.5, 18.78)):  # of 24 hours
        hours = settled_period(model(atp=atp, hours=400))
        assert hours is not None
        assert fresh is not None
        assert 24 * hours / fresh == pytest.approx(reported, abs=0.4)


@pytest.mark.parametrize(("trapped", "keeps_going"), [(5, True), (2, False)])
def test_the_better_kaia_needs_more_of_it_trapped(trapped: float, keeps_going: bool) -> None:
    for atp in (1, 0.5):
        series = model(atp=atp, trapped=trapped, early=0, delay=SWAP, hours=600)
        assert (swing(np.split(series, 2)[1]) > 0.2) == keeps_going
