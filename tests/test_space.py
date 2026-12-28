"""Places that keep their contents, and movement between them, against theory."""

import json
import math
import random
import statistics
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spc.config import ConfigError, parse_config
from spc.engine import Compartment
from spc.language import parse_particle, parse_program
from spc.mass import Masses
from spc.protein import Protein
from spc.runner import Simulation
from spc.space import Connected, Layout, Movement
from spc.storage import ExactCounts

ROOT = Path(__file__).parent.parent
A = Protein("A")


def spread(layout: Layout, chance: float, amounts: Sequence[float]) -> list[float]:
    """The average contents of every place one tick later, if particles only move."""
    return [
        amounts[place]
        + chance * sum(amounts[other] - amounts[place] for other in layout.neighbours(place))
        for place in range(layout.places)
    ]


def contents(space: Connected, fits: Callable[[Protein], bool] = A.__eq__) -> list[int]:
    return [store.count(fits) for store in space.stores]


# --- layouts


def test_neighbours() -> None:
    line = Layout(4)
    assert [line.neighbours(p) for p in range(4)] == [(1,), (0, 2), (1, 3), (2,)]
    assert Layout(1).neighbours(0) == ()
    # 0   1   2
    #   3   4   5
    # 6   7   8
    hexagons = Layout(3, 3)
    assert hexagons.neighbours(4) == (1, 2, 3, 5, 7, 8)
    assert hexagons.neighbours(0) == (1, 3)


@pytest.mark.parametrize("z", range(1, 7))
def test_layers_are_packed_closely(z: int) -> None:
    layout = Layout(5, 5, 8)
    [place] = layout.region((2, 2), (2, 2), (z, z))
    near = [layout.position(p) for p in layout.neighbours(place)]
    here = layout.position(place)
    steps = [tuple(b - a for a, b in zip(here, there, strict=True)) for there in near]
    assert sorted(round(step[2], 3) for step in steps) == [-0.816] * 3 + [0.0] * 6 + [0.816] * 3
    # Nothing is nearer than a neighbour, and no direction is favoured.
    others = set(range(layout.places)) - {place}
    assert min(math.dist(here, layout.position(p)) for p in others) == pytest.approx(1)
    for i in range(3):
        assert sum(step[i] for step in steps) == pytest.approx(0)
        for j in range(3):
            assert sum(s[i] * s[j] for s in steps) == pytest.approx(4 * (i == j))


def test_hexagons_spread_evenly_to_a_finer_degree_than_squares() -> None:
    """The fourth power of a step's length along a direction is the same for every direction."""
    layout = Layout(5, 5)
    here = layout.position(12)
    steps = [layout.position(p) for p in layout.neighbours(12)]
    totals = [
        sum(
            ((x - here[0]) * math.cos(angle) + (y - here[1]) * math.sin(angle)) ** 4
            for x, y, _ in steps
        )
        for angle in (0, 0.2, 0.5, 1.1)
    ]
    assert totals == pytest.approx([9 / 4] * 4)


@given(st.integers(1, 6), st.integers(1, 6), st.integers(1, 6))
def test_every_connection_goes_both_ways(width: int, height: int, depth: int) -> None:
    layout = Layout(width, height, depth)
    pairs = {(a, b) for a in range(layout.places) for b in layout.neighbours(a)}
    assert pairs == {(b, a) for a, b in pairs}
    assert all(a != b for a, b in pairs)


def test_regions() -> None:
    assert Layout(5).region((1, 3)) == (1, 2, 3)
    assert Layout(3, 3).region((1, 2), (0, 1)) == (1, 2, 4, 5)
    assert Layout(3, 3).region((0, 0)) == (0, 3, 6)
    assert Layout(2, 2, 3).region(z=(1, 1)) == (4, 5, 6, 7)
    with pytest.raises(ValueError, match="does not fit"):
        Layout(5).region((3, 5))


# --- movement


@pytest.mark.parametrize(
    ("layout", "chance", "start"),
    [
        (Layout(15), 300, 7),
        (Layout(15), 500, 0),
        (Layout(5, 5), 160, 12),
        (Layout(5, 5), 40, 0),
        (Layout(4, 4, 4), 83, 21),
    ],
)
def test_diffusion_follows_from_the_connections(layout: Layout, chance: int, start: int) -> None:
    copies, ticks = 20_000, 12
    rng = random.Random(1)
    space = Connected(layout, Movement(chance), ExactCounts)
    space.add(A, copies, [start], rng)
    expected = [0.0] * layout.places
    expected[start] = copies
    for _ in range(ticks):
        space.move(rng)
        expected = spread(layout, chance / 1000, expected)
    found = contents(space)
    assert sum(found) == space.total == copies
    # The usual test of counts against expectations. Rare places are left out.
    terms = [(n - e) ** 2 / e for n, e in zip(found, expected, strict=True) if e >= 5]
    degrees = len(terms) - 1
    assert abs(sum(terms) - degrees) < 4 * math.sqrt(2 * degrees)
    assert all(n == 0 for n, e in zip(found, expected, strict=True) if e == 0)


def test_each_label_moves_at_its_own_speed() -> None:
    rng = random.Random(1)
    space = Connected(Layout(9), Movement(500, {"gene": 0, "slow": 50}), ExactCounts)
    for name in ("gene", "slow", "fast"):
        space.add(Protein(name), 1000, [4], rng)
    space.move(rng)
    stayed = {name: space.stores[4].count(Protein(name).__eq__) for name in ("gene", "slow")}
    assert stayed["gene"] == 1000
    assert stayed["slow"] == pytest.approx(900, abs=40)
    assert space.stores[4].count(Protein("fast").__eq__) == 0


def test_a_bound_enzyme_is_as_slow_as_its_slowest_part() -> None:
    movement = Movement(400, {"gene": 0, "e": 90})
    enzyme, gene = Protein("e"), Protein("gene", 5)
    assert movement.of(Protein("bound", enzyme, A)) == 90
    assert movement.of(Protein("bound", A, Protein("bound", enzyme, gene))) == 0


def test_reactions_need_a_shared_place_and_leave_their_products_there() -> None:
    rules = parse_program("enzyme join(): consume A() emit B()")
    space = Connected(Layout(3), Movement(0), ExactCounts)
    made = Compartment(rules, space, random.Random(0))
    made.add(parse_particle("join()", rules), 1, [0])
    made.add(A, 5, [2])
    assert not made.tick()
    made.add(A, 1, [0])
    assert len(made.tick()) == 1
    assert contents(space, Protein("B").__eq__) == [1, 0, 0]
    assert contents(space) == [0, 0, 5]


@given(st.integers(0, 2**32), st.builds(Layout, *[st.integers(1, 4)] * 3), st.integers(0, 83))
def test_moving_and_reacting_conserve_mass(seed: int, layout: Layout, chance: int) -> None:
    rules = parse_program("""
        enzyme split(): consume A(n) emit A(n) A(n)
        enzyme join(): consume A(n) A(n) emit A(n + 1)
        enzyme hold_one(): consume A(_) hold when chance(1, 3) release when chance(1, 3) emit C()
    """)
    masses = Masses(rules)
    space = Connected(layout, Movement(chance, {"join": 0}), ExactCounts)
    made = Compartment(rules, space, random.Random(seed), masses=masses)
    for text in ("split()", "join()", "hold_one()", "A(1)", "spare()"):
        made.add(parse_particle(text, rules), 20)
    mass = made.store.sum(masses.of)
    for _ in range(10):
        made.tick()
        assert made.store.sum(masses.of) == mass
        assert made.store.total == space.total


# --- movement and reactions together


def test_a_lasting_gradient() -> None:
    """Made at one end and decaying everywhere, A thins out along the line.

    If each decays with chance q and takes each connection with chance p, the average falls by the
    same factor r from place to place, where r + 1/r = 2 + q / (p * (1 - q)).
    """
    places, source, decay, move = 25, 40, 10, 100  # chances out of 1,000
    rules = parse_program(f"""
        enzyme make(): when chance({source}, 1000) emit A()
        enzyme decay(): consume A() when chance({decay}, 1000)
    """)
    layout = Layout(places)
    space = Connected(layout, Movement(move, {"make": 0, "decay": 0}), ExactCounts)
    made = Compartment(rules, space, random.Random(3))
    made.add(Protein("make"), 1, [0])
    for place in range(places):
        made.add(Protein("decay"), 1, [place])

    # One decay() can only try one A in a tick, which matters where several share a place.
    # Particles that move independently are spread as chance alone would spread them (Poisson).
    expected = [0.0] * places
    for _ in range(5000):
        expected = spread(layout, move / 1000, expected)
        expected = [n - decay / 1000 * (1 - math.exp(-n)) for n in expected]
        expected[0] += source / 1000

    blocks, each = 25, 2000
    sums = [[0] * places for _ in range(blocks)]
    for _ in range(1000):
        made.tick()
    for block in sums:
        for _ in range(each):
            made.tick()
            for place, n in enumerate(contents(space)):
                block[place] += n
    for place in range(12):
        averages = [block[place] / each for block in sums]
        mean = sum(averages) / blocks
        error = math.sqrt(sum((a - mean) ** 2 for a in averages) / (blocks - 1) / blocks)
        assert mean == pytest.approx(expected[place], abs=4 * error)
    # Far out, where A is rare, the expected curve is the exponential one.
    ratio = decay / 1000 / (move / 1000 * (1 - decay / 1000))
    r = 1 + ratio / 2 - math.sqrt(ratio + ratio**2 / 4)
    assert expected[13] / expected[12] == pytest.approx(r, rel=0.02)


# --- configuration


def hexagons(**changes: object) -> dict[str, object]:
    space = {
        "layout": "hexagons",
        "width": 4,
        "moves_per_1000": {"others": "$drift", "swap": 0},
        "regions": {"corner": {"x": [0, 0], "y": [2, 2]}, "top": {"x": [0, 3], "y": [0, 0]}},
    }
    return {
        "enzymes": "swap.spc",
        "seed": 1,
        "ticks": 5,
        "places": 12,
        "constants": {"drift": 0},
        "space": space | changes,
        "infuse": [
            {"copies": 7, "particles": ["A()"], "region": "corner"},
            {"copies": 30, "particles": ["A()"]},
            {"copies": 9, "particles": ["swap()"], "region": "top"},
        ],
        "observe": [
            {"name": "corner", "count": "A()", "region": "corner"},
            {"name": "swaps on top", "count": "swap()", "region": "top"},
            {"name": "all", "count": "A()"},
        ],
    }


def simulation(config: dict[str, object]) -> Simulation:
    return Simulation(parse_config(json.dumps(config)), "enzyme swap(): consume C() emit C()")


def test_regions_say_where_to_start_and_where_to_look() -> None:
    first, *_, last = simulation(hexagons()).rows()
    assert (first["corner"] or 0) >= 7
    assert first["swaps on top"] == 9
    assert first["all"] == 37
    assert {k: v for k, v in first.items() if k != "tick"} == {
        k: v for k, v in last.items() if k != "tick"
    }


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"width": None}, "the layout 'hexagons' needs width;"),
        ({"width": 5}, "12 places can't be arranged"),
        ({"layout": "line"}, "the layout 'line' needs no sizes;"),
        ({"layout": "layers"}, "the layout 'layers' needs width and height;"),
        ({"layout": "layers", "height": 5}, "12 places can't be arranged"),
        ({"moves_per_1000": {"A": 5}}, "needs a chance for 'others'"),
        ({"moves_per_1000": {"others": 167}}, "with 6 connections, a chance can be at most 166"),
        ({"moves_per_1000": {"others": 1, "Z": 5}}, "no particle in this run is labelled Z"),
        ({"moves_per_1000": {"others": "$no"}}, "no value was given for $no"),
        ({"regions": {}}, "infuse[0].region: there is no region 'corner'"),
        (
            {"regions": {"corner": {"x": [0, 4]}, "top": {"x": [0, 0]}}},
            "space.regions.corner: does not fit in 4 columns, 3 rows and 1 layers",
        ),
    ],
)
def test_mistakes_about_space(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ConfigError) as error:
        simulation(hexagons(**changes))
    assert message in str(error.value)


def test_layers_from_a_configuration() -> None:
    config = hexagons(layout="layers", height=1, regions={"corner": {"z": [2, 2]}, "top": {}})
    made = simulation(config)
    assert made.regions["corner"] == (8, 9, 10, 11)
    assert len(made.regions["top"]) == 12


def test_regions_need_a_space() -> None:
    config = hexagons()
    del config["space"]
    with pytest.raises(ConfigError, match="there is no region 'corner'"):
        simulation(config)


# --- the two cells


def at_least(chances: Sequence[float]) -> list[float]:
    """From the chances of exactly 0, 1, 2..., those of at least 1, 2, 3..."""
    return [1 - sum(chances[: k + 1]) for k in range(20)]


def expected_two_cells() -> float:
    """How much A the left cell should hold, with 20 enzymes in each place and nothing fitted.

    Each enzyme acts on one particle in a tick with chance 0.05. In each place, the scarcer of those
    ready to act and the particles there sets how many react.
    """
    ready = at_least([math.comb(20, k) * 0.05**k * 0.95 ** (20 - k) for k in range(21)])

    def changed(average: float) -> float:
        present = at_least([math.exp(-average) * average**k / math.factorial(k) for k in range(21)])
        return sum(x * y for x, y in zip(ready, present, strict=True))

    a, b = [5.0] * 20, [5.0] * 20
    for _ in range(3000):
        a, b = spread(Layout(20), 0.2, a), spread(Layout(20), 0.2, b)
        lost = [changed(n) for n in a[:10]] + [-changed(n) for n in b[10:]]
        a = [n - change for n, change in zip(a, lost, strict=True)]
        b = [n + change for n, change in zip(b, lost, strict=True)]
    return sum(a[:10])


def a_on_the_left(seed: int) -> float:
    """The average over time. B on the right is its mirror image, so both are used."""
    rules = parse_program((ROOT / "programs/two_cells.spc").read_text(), {"speed": 50})
    movement = Movement(200, {"a_to_b": 0, "b_to_a": 0})
    space = Connected(Layout(20), movement, ExactCounts)
    made = Compartment(rules, space, random.Random(seed))
    for place in range(20):
        made.add(Protein("a_to_b" if place < 10 else "b_to_a"), 20, [place])
    b = Protein("B")
    made.add(A, 100)
    made.add(b, 100)
    left, right = space.within(range(10)), space.within(range(10, 20))
    total = 0
    for tick in range(1200):
        made.tick()
        if tick >= 200:
            total += left.count(A.__eq__) + right.count(b.__eq__)
    return total / 2000


def test_two_cells_keep_the_difference_that_theory_predicts() -> None:
    with ProcessPoolExecutor(8) as pool:
        found = statistics.mean(pool.map(a_on_the_left, range(8)))
    assert found == pytest.approx(expected_two_cells(), rel=0.1)
    assert found < 3  # of 100


# --- movement and speed


def joins(job: tuple[int | None, int, int]) -> float:
    """Reactions in a tick, with A used up on meeting B and coming back later."""
    moves, chance, seed = job
    source = f"""
        enzyme join(): consume A() keep B() when chance({chance}, 100) emit D()
        enzyme reset(): consume D() when chance(1, 20) emit A()
    """
    config: dict[str, object] = {
        "enzymes": "join.spc",
        "seed": seed,
        "ticks": 1000,
        "places": 400,
        "infuse": [
            {"copies": 100, "particles": ["A()", "B()"]},
            {"copies": 400, "particles": ["join()", "reset()"]},
        ],
    }
    if moves is not None:
        config["space"] = {"layout": "hexagons", "width": 20, "moves_per_1000": {"others": moves}}
    rows = list(Simulation(parse_config(json.dumps(config)), source).rows())[400:]
    return statistics.mean(row["join reactions"] or 0 for row in rows)


def test_reactions_are_limited_by_movement() -> None:
    """Fast movement approaches well mixed if reactions are slower still. Slow movement does not."""
    cases = [(6, 100), (29, 100), (145, 100), (None, 100), (145, 10), (None, 10)]
    jobs = [(moves, chance, seed) for moves, chance in cases for seed in range(4)]
    with ProcessPoolExecutor(12) as pool:
        found = list(pool.map(joins, jobs))
    slow, medium, fast, mixed, fast_but_picky, mixed_but_picky = (
        statistics.mean(found[i : i + 4]) for i in range(0, len(found), 4)
    )
    assert 2 * slow < 1.5 * medium < 1.5 * fast < 1.5 * mixed
    assert fast_but_picky == pytest.approx(mixed_but_picky, rel=0.08)
