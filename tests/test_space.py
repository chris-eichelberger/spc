"""Places that keep their contents, and movement between them, against theory."""

import itertools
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
from spc.runner import Simulation, load
from spc.space import Chances, Channel, Connected, Layout, Membrane
from spc.storage import ExactCounts

ROOT = Path(__file__).parent.parent
A = Protein("A")


def spread(
    layout: Layout,
    chance: float,
    amounts: Sequence[float],
    membranes: Sequence[tuple[frozenset[int], float]] = (),
) -> list[float]:
    """The average contents of every place one tick later, if particles only move.

    A membrane is the places inside it, and the chance that a particle can pass.
    """

    def passes(here: int, there: int) -> float:
        return math.prod(p for inside, p in membranes if (here in inside) != (there in inside))

    return [
        amounts[place]
        + chance
        * sum(
            passes(place, other) * (amounts[other] - amounts[place])
            for other in layout.neighbours(place)
        )
        for place in range(layout.places)
    ]


def fits_expectation(found: Sequence[int], expected: Sequence[float]) -> bool:
    """The usual test of counts against expectations. Rare places are left out."""
    terms = [(n - e) ** 2 / e for n, e in zip(found, expected, strict=True) if e >= 5]
    degrees = len(terms) - 1
    return abs(sum(terms) - degrees) < 4 * math.sqrt(2 * degrees)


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


def test_the_edges_of_a_region() -> None:
    #  0   1   2   3
    #    4   5   6   7
    #  8   9  10  11
    layout = Layout(4, 3)
    region = (5, 6, 9, 10)
    assert layout.just_outside(region) == (1, 2, 3, 4, 7, 8, 11)
    assert layout.just_inside(region) == region
    assert layout.just_inside((0, 1, 2, 3, 4, 5, 6, 7)) == (4, 5, 6, 7)
    assert layout.just_inside(range(12)) == layout.just_outside(range(12)) == ()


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
    space = Connected(layout, Chances(chance), ExactCounts)
    space.add(A, copies, [start], rng)
    expected = [0.0] * layout.places
    expected[start] = copies
    for _ in range(ticks):
        space.move(rng)
        expected = spread(layout, chance / 1000, expected)
    found = contents(space)
    assert sum(found) == space.total == copies
    assert fits_expectation(found, expected)
    assert all(n == 0 for n, e in zip(found, expected, strict=True) if e == 0)


def test_each_label_moves_at_its_own_speed() -> None:
    rng = random.Random(1)
    space = Connected(Layout(9), Chances(500, {"gene": 0, "slow": 50}), ExactCounts)
    for name in ("gene", "slow", "fast"):
        space.add(Protein(name), 1000, [4], rng)
    space.move(rng)
    stayed = {name: space.stores[4].count(Protein(name).__eq__) for name in ("gene", "slow")}
    assert stayed["gene"] == 1000
    assert stayed["slow"] == pytest.approx(900, abs=40)
    assert space.stores[4].count(Protein("fast").__eq__) == 0


def test_a_bound_enzyme_is_as_slow_as_its_slowest_part() -> None:
    moves = Chances(400, {"gene": 0, "e": 90})
    enzyme, gene = Protein("e"), Protein("gene", 5)
    assert moves.of(Protein("bound", enzyme, A)) == 90
    assert moves.of(Protein("bound", A, Protein("bound", enzyme, gene))) == 0


def test_reactions_need_a_shared_place_and_leave_their_products_there() -> None:
    rules = parse_program("enzyme join(): consume A() emit B()")
    space = Connected(Layout(3), Chances(0), ExactCounts)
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
    space = Connected(layout, Chances(chance, {"join": 0}), ExactCounts)
    made = Compartment(rules, space, random.Random(seed), masses=masses)
    for text in ("split()", "join()", "hold_one()", "A(1)", "spare()"):
        made.add(parse_particle(text, rules), 20)
    mass = made.store.sum(masses.of)
    for _ in range(10):
        made.tick()
        assert made.store.sum(masses.of) == mass
        assert made.store.total == space.total


# --- membranes


@pytest.mark.parametrize("start", [0, 14])  # outside, and in the innermost region
def test_crossing_membranes_follows_from_their_chances(start: int) -> None:
    """One membrane inside another, and an edge of the first where both must be passed."""
    layout = Layout(6, 6)
    cell = frozenset(layout.region((1, 4), (1, 4)))
    nucleus = frozenset(layout.region((2, 4), (2, 3)))  # it touches the cell's right side
    assert start == 0 or start in nucleus
    rng = random.Random(2)
    membranes = [Membrane(cell, Chances(300)), Membrane(nucleus, Chances(0, {"A": 500}))]
    space = Connected(layout, Chances(150), ExactCounts, membranes)
    copies = 20_000
    space.add(A, copies, [start], rng)
    expected = [0.0] * layout.places
    expected[start] = copies
    for _ in range(25):
        space.move(rng)
        expected = spread(layout, 0.15, expected, [(cell, 0.3), (nucleus, 0.5)])
    assert space.total == copies
    assert fits_expectation(contents(space), expected)


def test_membranes_do_not_disturb_an_even_spread() -> None:
    """Nothing is pumped in or out, as the chance of passing is the same both ways."""
    layout = Layout(6, 6)
    cell = frozenset(layout.region((1, 3), (1, 3)))
    space = Connected(layout, Chances(150), ExactCounts, [Membrane(cell, Chances(200))])
    rng = random.Random(4)
    for place in range(layout.places):
        space.add(A, 500, [place], rng)
    for _ in range(60):
        space.move(rng)
    assert fits_expectation(contents(space), [500] * layout.places)


def test_what_cannot_pass_stays_on_its_side() -> None:
    cell = frozenset(range(3))
    passes = Chances(0, {"key": 1000, "door": 1000})
    space = Connected(Layout(6), Chances(400), ExactCounts, [Membrane(cell, passes)])
    rng = random.Random(1)
    held = Protein("bound", Protein("key"), A)  # one part can pass, but not the other
    free = Protein("bound", Protein("key"), Protein("door"))
    for particle in (A, held, free):
        space.add(particle, 200, [2], rng)
    for _ in range(100):
        space.move(rng)
    outside = space.within([3, 4, 5])
    assert outside.count(A.__eq__) == outside.count(held.__eq__) == 0
    assert outside.count(free.__eq__) == pytest.approx(100, abs=30)


# --- channels


GATE, SHUT = Protein("gate"), Protein("shut")


def with_gates(gates: dict[int, int], leak: int, passes: int) -> tuple[Layout, Connected]:
    """A cell whose membrane has gates in some places. A place inside 14 touches only the cell."""
    layout = Layout(6, 6)
    cell = frozenset(layout.region((1, 4), (1, 4)))
    channel = Channel(GATE.__eq__, Chances(passes))
    membrane = Membrane(cell, Chances(leak), [channel])
    space = Connected(layout, Chances(150, {"gate": 0, "shut": 0}), ExactCounts, [membrane])
    for place, number in gates.items():
        space.add(GATE, number, [place], random.Random(0))
        space.add(SHUT, 5, [place], random.Random(0))
    return layout, space


def test_passing_channels_follows_from_their_chances() -> None:
    """Gates outside, inside, and on both sides of a connection, in a membrane that leaks a bit."""
    gates = {1: 1, 7: 2, 24: 3, 28: 1}
    layout, space = with_gates(gates, leak=50, passes=250)
    cell = set(layout.region((1, 4), (1, 4)))

    def passes(here: int, there: int) -> float:
        if (here in cell) == (there in cell):
            return 1
        return 1 - 0.95 * 0.75 ** (gates.get(here, 0) + gates.get(there, 0))

    rng = random.Random(3)
    copies = 40_000
    space.add(A, copies, [1], rng)
    expected = [0.0] * layout.places
    expected[1] = copies
    for _ in range(25):
        space.move(rng)
        expected = [
            n + 0.15 * sum(passes(p, q) * (expected[q] - expected[p]) for q in layout.neighbours(p))
            for p, n in enumerate(expected)
        ]
    assert fits_expectation(contents(space), expected)


def test_channels_do_not_disturb_an_even_spread() -> None:
    layout, space = with_gates({1: 1, 7: 2, 24: 3}, leak=0, passes=400)
    rng = random.Random(4)
    for place in range(layout.places):
        space.add(A, 500, [place], rng)
    for _ in range(60):
        space.move(rng)
    assert fits_expectation(contents(space), [500] * layout.places)


def test_a_channel_works_only_beside_its_membrane() -> None:
    _, space = with_gates({14: 50}, leak=0, passes=1000)  # in the middle of the cell
    rng = random.Random(5)
    space.add(A, 500, [14], rng)
    for _ in range(50):
        space.move(rng)
    cell = space.within(space.layout.region((1, 4), (1, 4)))
    assert cell.count(A.__eq__) == 500


CHANNEL_CONSTANTS = {"bind": 300, "release": 100, "break_down": 0}


def sodium(job: tuple[int, int]) -> list[tuple[int, int]]:
    """Open channels, and sodium in the cell, every 50 ticks."""
    signals, seed = job
    layout = Layout(12, 12)
    cell = layout.region(y=(6, 11))
    rules = parse_program((ROOT / "programs/channel.spc").read_text(), CHANNEL_CONSTANTS)
    is_open = Protein("bound", Protein("receptor"), Protein("acetylcholine")).__eq__
    membrane = Membrane(
        frozenset(cell), Chances(0), [Channel(is_open, Chances(0, {"sodium": 250}))]
    )
    space = Connected(layout, Chances(100, {"receptor": 0}), ExactCounts, [membrane])
    made = Compartment(rules, space, random.Random(seed))
    for place in layout.just_outside(cell):
        made.add(Protein("receptor"), 2, [place])
    outside = layout.region(y=(0, 5))
    made.add(Protein("acetylcholine"), signals, outside)
    made.add(Protein("sodium"), 500, outside)
    found = []
    for tick in range(1, 401):
        made.tick()
        if tick % 50 == 0:
            inside = space.within(cell).count(Protein("sodium").__eq__)
            found.append((space.contents.count(is_open), inside))
    return found


def expected_sodium(signals: int) -> list[tuple[float, float]]:
    """The same, worked out from the rules with nothing fitted.

    It uses the average number of open channels. As they really open and close at random, slightly
    less sodium gets in at first, by up to 4%.
    """
    layout = Layout(12, 12)
    cell = frozenset(layout.region(y=(6, 11)))
    surface = layout.just_outside(tuple(cell))
    signal = [0 if place in cell else signals / 72 for place in range(144)]
    ions = [0 if place in cell else 500 / 72 for place in range(144)]
    is_open = dict.fromkeys(surface, 0.0)  # the share of receptors
    rows = []
    for tick in range(1, 401):
        new = list(ions)
        for here in surface:
            passes = 1 - (1 - 0.25 * is_open[here]) ** 2
            for there in cell.intersection(layout.neighbours(here)):
                flow = 0.1 * passes * (ions[here] - ions[there])
                new[here] -= flow
                new[there] += flow
        within_sides = spread(layout, 0.1, ions, [(cell, 0)])
        ions = [a + b - c for a, b, c in zip(new, within_sides, ions, strict=True)]
        signal = spread(layout, 0.1, signal, [(cell, 0)])
        for place in surface:
            # The scarcer of the receptors ready to bind and the signals there sets how many do.
            p = 0.3 * (1 - is_open[place])
            ready = [2 * p * (1 - p) + p * p, p * p]
            none = math.exp(-signal[place])
            bound = ready[0] * (1 - none) + ready[1] * (1 - none - signal[place] * none)
            change = bound - 0.1 * 2 * is_open[place]
            signal[place] -= change
            is_open[place] += change / 2
        if tick % 50 == 0:
            rows.append((2 * sum(is_open.values()), sum(ions[place] for place in cell)))
    return rows


def test_a_signal_opens_channels_as_theory_predicts() -> None:
    doses, runs = (0, 20, 60, 200), 12
    with ProcessPoolExecutor(12) as pool:
        found = list(pool.map(sodium, itertools.product(doses, range(runs))))
    for i, dose in enumerate(doses):
        mine = found[i * runs : (i + 1) * runs]
        for step, expected in enumerate(expected_sodium(dose)):
            for which in (0, 1):
                values = [run[step][which] for run in mine]
                error = statistics.stdev(values) / math.sqrt(runs)
                assert statistics.mean(values) == pytest.approx(
                    expected[which], abs=4 * error + 0.04 * expected[which]
                )


def test_breaking_down_the_signal_closes_the_channels() -> None:
    path = ROOT / "programs/channel.json"
    rows = list(load(path, parse_config(path.read_text())).rows())
    signals = [(row["acetylcholine"] or 0) + (row["open channels"] or 0) for row in rows]
    gone = signals.index(0)
    assert max(row["open channels"] or 0 for row in rows) > 3
    assert gone < len(rows) - 100
    trapped = {row["sodium in the cell"] for row in rows[gone + 1 :]}
    assert len(trapped) == 1  # none leaves, though it is not spread evenly
    assert 50 < (trapped.pop() or 0) < 200


# --- a cell that traps sugar


def sugar(seed: int) -> list[tuple[int, int, int]]:
    path = ROOT / "programs/cell.json"
    config = parse_config(path.read_text()).model_copy(update={"seed": seed, "observe_every": 100})
    names = ("glucose", "glucose in the cell", "trapped in the cell")
    rows = load(path, config).rows()
    return [(row[names[0]] or 0, row[names[1]] or 0, row[names[2]] or 0) for row in rows]


def expected_sugar(ticks: int) -> list[tuple[float, float]]:
    """All the glucose, and that in the cell, worked out from the rules with nothing fitted."""
    layout = Layout(12, 12)
    cell = frozenset(layout.region((4, 7), (4, 7)))

    def poisson(average: float) -> list[float]:
        return at_least([math.exp(-average) * average**k / math.factorial(k) for k in range(21)])

    ready = poisson(32 / 16 * 0.2)  # of the 2 hexokinase in each place, those that will act
    glucose = [300 / 144] * 144
    rows = [(300.0, 300 / 9)]
    for _ in range(ticks):
        glucose = spread(layout, 0.1, glucose, [(cell, 0.2)])
        for place in cell:
            present = poisson(glucose[place])
            glucose[place] -= sum(x * y for x, y in zip(ready, present, strict=True))
        rows.append((sum(glucose), sum(glucose[place] for place in cell)))
    return rows


def test_a_cell_traps_sugar_as_fast_as_theory_predicts() -> None:
    with ProcessPoolExecutor(12) as pool:
        runs = list(pool.map(sugar, range(24)))
    for total, _, trapped in itertools.chain.from_iterable(runs):
        assert total + trapped == 300  # none of it gets out
    expected = expected_sugar(1500)
    for step in range(1, 16):
        found = [run[step][0] for run in runs]
        error = statistics.stdev(found) / math.sqrt(len(found))
        assert statistics.mean(found) == pytest.approx(expected[step * 100][0], abs=4 * error + 2)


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
    space = Connected(layout, Chances(move, {"make": 0, "decay": 0}), ExactCounts)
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
        ({"moves_per_1000": {"A": 5}}, "space.moves_per_1000: needs a chance for 'others'"),
        ({"moves_per_1000": {"others": 167}}, "with 6 connections, a chance can be at most 166"),
        ({"moves_per_1000": {"others": 1, "Z": 5}}, "no particle in this run is labelled Z"),
        ({"moves_per_1000": {"others": "$no"}}, "no value was given for $no"),
        ({"regions": {}}, "infuse[0].region: there is no region 'corner'"),
        (
            {"regions": {"corner": {"x": [0, 4]}, "top": {"x": [0, 0]}}},
            "space.regions.corner: does not fit in 4 columns, 3 rows and 1 layers",
        ),
        (
            {"membranes": [{"around": "cell", "passes_per_1000": {"others": 0}}]},
            "space: membranes[0].around: there is no region 'cell'",
        ),
        (
            {"membranes": [{"around": "top", "passes_per_1000": {"A": 0}}]},
            "space.membranes[0].passes_per_1000: needs a chance for 'others'",
        ),
        (
            {"membranes": [{"around": "top", "passes_per_1000": {"others": 1001}}]},
            "space.membranes[0].others: a chance out of 1,000 cannot be 1001",
        ),
        (
            {"membranes": [{"around": "top", "passes_per_1000": {"others": 0, "Z": 1}}]},
            "space.membranes[0]: no particle in this run is labelled Z",
        ),
        (
            {
                "membranes": [
                    {
                        "around": "top",
                        "passes_per_1000": {"others": 0},
                        "channels": [{"open": "gate()", "passes_per_1000": {"others": 5}}],
                    }
                ]
            },
            "space.membranes[0].channels[0].open: no particle in this run is labelled gate",
        ),
        (
            {
                "membranes": [
                    {
                        "around": "top",
                        "passes_per_1000": {"others": 0},
                        "channels": [{"open": "A(", "passes_per_1000": {"others": 5}}],
                    }
                ]
            },
            "space.membranes[0].channels[0].open: line 1",
        ),
        (
            {
                "membranes": [
                    {
                        "around": "top",
                        "passes_per_1000": {"others": 0},
                        "channels": [{"open": "A()", "passes_per_1000": {"others": 5, "Z": 5}}],
                    }
                ]
            },
            "space.membranes[0].channels[0]: no particle in this run is labelled Z",
        ),
        (
            {"regions": {"corner": {"just_inside": "top"}, "top": {}}},
            "space: regions.corner: there is no region 'top' listed before it",
        ),
        (
            {"regions": {"top": {}, "corner": {"just_outside": "top"}}},
            "space.regions.corner: has no places",
        ),
        (
            {"regions": {"top": {}, "corner": {"x": [0, 0], "just_outside": "top"}}},
            "give 'just_inside' or 'just_outside' alone",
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
    moves = Chances(200, {"a_to_b": 0, "b_to_a": 0})
    space = Connected(Layout(20), moves, ExactCounts)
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
