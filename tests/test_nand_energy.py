"""What NAND does when only setting a 1 costs energy, using `spikes/nand_energy_cost.py`."""

import statistics
from concurrent.futures import ProcessPoolExecutor
from math import sqrt

import pytest
from nand_energy_cost import derived, measure, turns


def test_an_enzyme_that_fails_leaves_the_wires_to_another() -> None:
    # One wire of each kind: an enzyme sets only if it picks the zero first.
    assert turns(1, 0, 1, 1, 1) == pytest.approx((1 / 2, 0))
    assert turns(2, 0, 1, 1, 1) == pytest.approx((3 / 4, 0))


@pytest.mark.parametrize("light", [150, 600])
def test_a_one_sided_cost_shifts_the_answer_as_derived(light: int) -> None:
    seeds = range(24)
    with ProcessPoolExecutor(8) as pool:
        futures = [pool.submit(measure, "set", light, seed) for seed in seeds]
        runs = [future.result() for future in futures]
    for values, expected in zip(zip(*runs, strict=True), derived("set", light), strict=True):
        error = statistics.stdev(values) / sqrt(len(values))
        assert error < 0.003 * expected
        assert statistics.mean(values) == pytest.approx(expected, abs=4 * error)
