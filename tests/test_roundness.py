"""Patches grow as round as derived, and the arrangements measured are the ones that SPC uses."""

import numpy as np
import pytest
from roundness import ARRANGEMENTS, derived, found

from spc.space import Layout

NAMED = {arrangement.name: arrangement for arrangement in ARRANGEMENTS}


@pytest.mark.parametrize(
    ("name", "layout", "middle"),
    [("hexagons", Layout(5, 5), (2, 2, 0)), ("layers", Layout(5, 5, 5), (2, 2, 2))],
)
def test_measured_arrangements_are_the_ones_in_use(
    name: str, layout: Layout, middle: tuple[int, int, int]
) -> None:
    x, y, z = middle
    here = layout.region((x, x), (y, y), (z, z))[0]
    ours = np.array([layout.position(p) for p in layout.neighbours(here)]) - layout.position(here)
    steps, _ = NAMED[name].moves(0.01)
    steps = steps / np.linalg.norm(steps, axis=1)[:, None]
    # Turning an arrangement round changes no angle between neighbours.
    assert np.sort((ours @ ours.T).ravel()) == pytest.approx(np.sort((steps @ steps.T).ravel()))


def test_hexagons_and_layers_are_rounder_than_squares_and_cubes() -> None:
    out = {name: derived(arrangement, 0.01) - 1 for name, arrangement in NAMED.items()}
    assert out["hexagons"] < out["squares"] / 20
    assert out["layers"] < out["cubes"] / 3


@pytest.mark.parametrize("name", ["squares", "hexagons"])
def test_a_patch_grows_as_derived(name: str) -> None:
    assert found(NAMED[name], 0.01, 30) == pytest.approx(derived(NAMED[name], 0.01), abs=0.005)
