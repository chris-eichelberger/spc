import random
import statistics

import pytest

from spc.bands import band, t_limit


@pytest.mark.parametrize(
    ("freedom", "expected"),
    # From published tables of Student's t, two-sided 95%.
    [(1, 12.706), (2, 4.303), (3, 3.182), (4, 2.776), (9, 2.262), (19, 2.093), (100, 1.984)],
)
def test_t_limit_matches_published_tables(freedom: int, expected: float) -> None:
    assert t_limit(freedom) == pytest.approx(expected, abs=0.0006)


def test_t_limit_nears_the_normal_distribution() -> None:
    assert t_limit(5000) == pytest.approx(statistics.NormalDist().inv_cdf(0.975), abs=0.001)


def test_a_band_worked_by_hand() -> None:
    found = band([2, 4, 6])  # the spread is 2, so the reach is 4.303 * 2 / sqrt(3)
    assert (found.runs, found.mean, found.spread) == (3, 4, 2)
    assert (found.smallest, found.largest) == (2, 6)
    assert found.low == pytest.approx(4 - 4.968, abs=0.001)
    assert found.high == pytest.approx(4 + 4.968, abs=0.001)


def test_one_value_has_no_range() -> None:
    found = band([7])
    assert found.mean == 7
    assert found.low is found.high is found.spread is None


@pytest.mark.parametrize("runs", [3, 5, 20])
def test_ranges_hold_the_true_average_as_often_as_they_claim(runs: int) -> None:
    """With 1.96 instead of Student's t, only about 81% would with 3 runs, and 88% with 5."""
    rng = random.Random(runs)
    trials, held = 4000, 0
    for _ in range(trials):
        # The number of heads in 400 tosses of a coin, which should average 200.
        found = band([rng.getrandbits(400).bit_count() for _ in range(runs)])
        assert found.low is not None
        assert found.high is not None
        held += found.low <= 200 <= found.high
    assert held / trials == pytest.approx(0.95, abs=0.015)
