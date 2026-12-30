"""How big a place should be, using the derivations in `spikes/place_size.py`."""

import pytest
from place_size import (
    derived_two_cells,
    derived_wait,
    measured_two_cells,
    measured_wait,
    repeats,
    rules_alone,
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


@pytest.mark.parametrize(("narrower", "expected"), [(0.5, 1.516), (1, 2.336), (2, 2.425)])
def test_two_cells_need_places_no_wider_than_they_have(narrower: float, expected: float) -> None:
    assert derived_two_cells(narrower) == pytest.approx(expected, abs=0.001)
    average, error = summarise(
        measured_two_cells, [(narrower, seed) for seed in range(60)], WORKERS
    )
    assert average == pytest.approx(expected, abs=4 * error + 0.012 * expected)


def test_two_cells_differ_from_theory_only_because_places_vary_together() -> None:
    linked, unlinked = (
        summarise(rules_alone, [(1, seed, linked) for seed in range(12)], WORKERS)
        for linked in (True, False)
    )
    derived = derived_two_cells(1)
    assert unlinked[0] == pytest.approx(derived, abs=4 * unlinked[1])
    assert linked[0] > derived + 4 * linked[1]
