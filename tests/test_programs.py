"""The enzymes of the original experiments, checked against plain Python."""

import itertools
import random
from pathlib import Path

import pytest

from spc.language import format_program, parse_data, parse_program, substitute
from spc.matching import Window
from spc.operators import OPERATORS, activate

ROOT = Path(__file__).parent.parent
PROGRAMS = sorted((ROOT / "programs").glob("*.spc"))
PREDATION = {
    "edible_grass_level": 30, "food_value_of_grass": 30, "sheep_dmr": 1, "wolf_dmr": 1,
    "initial_sheep_energy": 4, "initial_wolf_energy": 20, "reproduction_chance_sheep": 100,
    "reproduction_chance_wolf": 100, "hunting_chance_wolf": 100, "food_value_of_sheep": 20,
}  # fmt: skip


def load(name):
    return parse_program((ROOT / "programs" / f"{name}.spc").read_text())


def react(enzyme, *particles, seed=0):
    """(emitted, denatured) as sorted text, or None."""
    reaction = activate(enzyme, Window(map(parse_data, particles)), random.Random(seed))
    if reaction is None:
        return None
    return sorted(map(str, reaction.emitted)), sorted(map(str, reaction.denatured))


def test_all_six_programs_are_present():
    assert {p.stem: len(parse_program(p.read_text())) for p in PROGRAMS} == {
        "fibonacci": 2, "nand_chain": 2, "oscillator": 1, "predation": 9, "tsp4": 2, "tsp5": 2,
    }  # fmt: skip


@pytest.mark.parametrize("path", PROGRAMS, ids=lambda p: p.stem)
def test_round_trip(path):
    enzymes = parse_program(path.read_text())
    assert parse_program(format_program(enzymes)) == enzymes


@pytest.mark.parametrize(
    ("enzyme", "source", "product"), [("nand_ab", "A", "B"), ("nand_bc", "B", "C")]
)
def test_nand(enzyme, source, product):
    nand = load("nand_chain")[enzyme]
    for a, b in itertools.product((0, 1), repeat=2):
        destroyed = set()
        for seed in range(20):
            emitted, denatured = react(nand, f"{source}({a})", f"{source}({b})", seed=seed)
            assert emitted == [f"{product}({int(not (a and b))})"]
            destroyed.add(denatured[0])
        assert destroyed == {f"{source}({a})", f"{source}({b})"}  # either input can be used up
    assert react(nand, f"{source}(1)") is None


def test_fibonacci_deconstruction():
    decon = load("fibonacci")["decon"]
    assert react(decon, "query(0)") == (["answer(0 0)"], ["query(0)"])
    assert react(decon, "query(1)") == (["answer(1 1)"], ["query(1)"])
    assert react(decon, "query(5)") == (["query(3)", "query(4)"], ["query(5)"])


def test_fibonacci_reconstruction_only_joins_consecutive_answers():
    recon = load("fibonacci")["recon"]
    fib = [0, 1, 1, 2, 3, 5]
    for i, j in itertools.permutations(range(6), 2):
        found = react(recon, f"answer({i} {fib[i]})", f"answer({j} {fib[j]})", "limit(5)")
        if abs(i - j) == 1 and max(i, j) < 5:
            n = max(i, j) + 1
            # The window order decides which is $1, so the pair may be found the wrong way round.
            assert found is None or found[0] == [f"answer({n} {fib[n]})"]
            assert (found is None) == (i > j)
        else:
            assert found is None  # the 2009 matcher let 1 pair with 3


CITIES = {1: (0, 0), 2: (1, 5), 4: (3, 3), 8: (6, 2), 16: (4, 6)}


def distance(a, b):
    (ax, ay), (bx, by) = CITIES[a], CITIES[b]
    return int(0.5 + 100 * ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5)


def tour(stops, n):
    length = sum(map(distance, stops, stops[1:], strict=False))
    fields = [len(stops), sum(stops), length, *stops, *[0] * (n - len(stops))]
    return f"tour({' '.join(map(str, fields))})"


@pytest.mark.parametrize("n", [4, 5])
def test_tsp_build_extends_every_partial_tour_correctly(n):
    build = load(f"tsp{n}")["build"]
    cities = list(CITIES)[:n]
    for size in range(1, n + 1):
        for stops in itertools.permutations(cities, size):
            for a, b in itertools.permutations(cities, 2):
                found = react(build, tour(stops, n), f"distance({a} {b} {distance(a, b)})")
                if a == stops[-1] and b not in stops:
                    assert found == ([tour((*stops, b), n)], [tour(stops, n)])
                else:
                    assert found is None


@pytest.mark.parametrize("n", [4, 5])
def test_tsp_refine_destroys_the_longer_complete_tour(n):
    refine = load(f"tsp{n}")["refine"]
    tours = [tour(s, n) for s in itertools.permutations(list(CITIES)[:n])]
    lengths = {t: parse_data(t).children[2].head for t in tours}
    for a, b in itertools.product(tours[:12], tours[::7]):
        expected = ([], [b]) if lengths[a] < lengths[b] else None
        assert react(refine, a, b) == expected
    assert react(refine, tour((1, 2), n), tours[0]) is None


@pytest.mark.parametrize(
    ("enzyme", "particles", "expected"),
    [
        ("grass_grows", ["grass(29)"], (["grass(30)"], ["grass(29)"])),
        ("grass_grows", ["grass(30)"], None),
        ("sheep_graze", ["sheep(4)", "grass(30)"],
         (["grass(0)", "sheep(33)"], ["grass(30)", "sheep(4)"])),
        ("sheep_graze", ["sheep(4)", "grass(29)"], None),
        ("sheep_reproduce", ["sheep(4)", "sheep(9)"],
         (["sheep(1)", "sheep(4)", "sheep(6)"], ["sheep(4)", "sheep(9)"])),
        ("sheep_reproduce", ["sheep(2)", "sheep(9)"], None),
        ("sheep_die", ["sheep(0)"], ([], ["sheep(0)"])),
        ("sheep_die", ["sheep(1)"], None),
        ("sheep_live", ["sheep(4)"], (["sheep(3)"], ["sheep(4)"])),
        ("wolf_prey", ["wolf(20)", "sheep(4)"], (["wolf(39)"], ["sheep(4)", "wolf(20)"])),
        ("wolf_reproduce", ["wolf(20)", "wolf(20)"],
         (["wolf(20)", "wolf(9)", "wolf(9)"], ["wolf(20)", "wolf(20)"])),
        ("wolf_die", ["wolf(0)"], ([], ["wolf(0)"])),
        ("wolf_live", ["wolf(20)"], (["wolf(19)"], ["wolf(20)"])),
    ],
)  # fmt: skip
def test_predation(enzyme, particles, expected):
    assert react(substitute(load("predation")[enzyme], PREDATION), *particles) == expected


def test_oscillator_step():
    update = substitute(
        load("oscillator")["update"], {"omega_numerator": 2, "omega_denominator": 100}
    )

    def step(t, x, v):
        drift, pull = v // 2 + abs(x - 50), x * 2 * abs(x - 50) // 50 // 100
        change = 2 * abs(drift - 500) // 100
        new_x = max(0, x - pull - change) if drift < 500 else max(0, x - pull) + change
        slope = abs(x - 50) * abs(2 - x // 25)
        return t + 1, new_x, v + slope if x // 25 < 2 else max(0, v - slope)

    state = (0, 0, 1000)
    for _ in range(100):
        (emitted,), _ = react(update, f"oscillator({' '.join(map(str, state))})")
        state = step(*state)
        assert emitted == f"oscillator({' '.join(map(str, state))})"


def test_language_document_defines_every_operator_with_its_arity():
    rows = {}
    for line in (ROOT / "docs/language.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) == 3 and cells[0].strip("`") in OPERATORS:
            rows[cells[0].strip("`")] = cells[1]
    assert rows == {name: op.arity for name, op in OPERATORS.items()}
