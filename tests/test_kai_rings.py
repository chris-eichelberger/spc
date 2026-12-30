"""Rings of six KaiC, in equations."""

import numpy as np
import pytest
from kai_clock import HALF, KAIA, NONE, RATES
from kai_rings import EITHER, STEP, model, shown


@pytest.mark.parametrize("exchange", [0, 1])
def test_without_kaib_rings_make_no_difference(exchange: float) -> None:
    found, held = model(binding=0, exchange=exchange, hours=60)
    assert not held.any()
    effect = KAIA / (HALF + KAIA)
    moves = np.zeros((4, 4))
    for (start, end), (basal, added) in RATES.items():
        moves[end, start] += basal + added * effect
        moves[start, start] -= basal + added * effect
    alone = np.array([1.0, 0, 0, 0])
    for share in found:
        alone = alone + STEP * moves @ (alone + STEP / 2 * moves @ alone)
        assert share == pytest.approx(1 - alone[NONE], abs=1e-9)


def test_rings_run_with_the_measured_kaib_rate_and_room_for_two_kaia_each() -> None:
    assert shown({"counts": EITHER, "binds": 3, "traps": 2}).startswith("26.")
    assert shown({"binds": 3}) == "stops"  # if only those with s alone can bind KaiB
