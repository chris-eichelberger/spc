"""How big a place should be, using the derivations in `spikes/place_size.py`."""

import pytest
from place_size import (
    derived_two_cells,
    derived_wait,
    measured_two_cells,
    measured_wait,
    repeats,
    summarise,
)

from spc.space import Layout

COARSE, FINE = Layout(6, 6), Layout(12, 12)  # the same sheet, with places half as wide
WORKERS = 12


def test_repeat_meetings_give_the_wait() -> None:
    for layout, chance in ((COARSE, 1000), (FINE, 300), (Layout(4, 4, 4), 50)):
        moves = 80 if layout.depth > 1 else 160
        wait = layout.places * (1000 / chance + repeats(layout, moves))
        assert derived_wait(layout, moves, chance) == pytest.approx(wait)


@pytest.mark.parametrize(
    ("layout", "chance", "expected"),
    [
        (COARSE, 1000, 50.7),
        (FINE, 1000, 61.1),  # smaller places slow a reaction that always succeeds
        (COARSE, 500, 86.7),
        (FINE, 585, 86.7),  # unless its chance is raised to make up for it
    ],
)
def test_the_wait_depends_on_the_size_of_a_place(
    layout: Layout, chance: int, expected: float
) -> None:
    narrower = layout.width / COARSE.width
    assert derived_wait(layout, 160, chance) / narrower**2 == pytest.approx(expected, abs=0.1)
    average, error = summarise(
        measured_wait, [(layout, 160, chance, seed) for seed in range(240)], WORKERS
    )
    assert error < 0.07 * average
    assert average / narrower**2 == pytest.approx(expected, abs=4 * error / narrower**2)


@pytest.mark.parametrize(("narrower", "expected"), [(0.5, 1.44), (2, 2.40)])
def test_two_cells_need_places_no_wider_than_they_have(narrower: float, expected: float) -> None:
    assert derived_two_cells(narrower) == pytest.approx(expected, abs=0.01)
    average, error = summarise(
        measured_two_cells, [(narrower, seed) for seed in range(12)], WORKERS
    )
    assert average == pytest.approx(expected, abs=4 * error + 0.05 * expected)
