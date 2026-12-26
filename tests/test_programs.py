"""The enzymes of the original experiments, checked against plain Python."""

import itertools
import random
import re
from pathlib import Path

import pytest

from spc.language import RESERVED, format_program, parse_particle, parse_program
from spc.reactions import Window, activate
from spc.rules import LEVELS

ROOT = Path(__file__).parent.parent
PROGRAMS = sorted((ROOT / "programs").glob("*.spc"))
CONSTANTS = {
    "all_cities": 15, "omega_numerator": 2, "omega_denominator": 100,
    "edible_grass_level": 30, "food_value_of_grass": 30, "sheep_dmr": 1, "wolf_dmr": 1,
    "initial_sheep_energy": 4, "initial_wolf_energy": 20, "reproduction_chance_sheep": 100,
    "reproduction_chance_wolf": 100, "hunting_chance_wolf": 100, "food_value_of_sheep": 20,
}  # fmt: skip


def load(name, **constants):
    return parse_program((ROOT / f"programs/{name}.spc").read_text(), CONSTANTS | constants)


def react(rules, enzyme, *particles, seed=0):
    """(consumed, emitted) as sorted text, or None."""
    window = Window(map(parse_particle, particles))
    reaction = activate(rules, parse_particle(enzyme, rules), window, random.Random(seed))
    return reaction and (sorted(map(str, reaction.consumed)), sorted(map(str, reaction.emitted)))


def test_all_programs_are_present_and_survive_a_round_trip():
    counts = {}
    for path in PROGRAMS:
        rules = load(path.stem)
        counts[path.stem] = len(rules)
        assert parse_program(format_program(rules)) == rules
    assert counts == {"fibonacci": 2, "nand_chain": 1, "oscillator": 1, "predation": 9, "tsp": 2}


@pytest.mark.parametrize("stage", [0, 1])
def test_nand(stage):
    rules = load("nand_chain")
    enzyme = f"nand({stage}, {stage + 1})"
    for a, b in itertools.product((0, 1), repeat=2):
        inputs = [f"wire({stage}, {a})", f"wire({stage}, {b})"]
        taken = set()
        for seed in range(20):
            consumed, emitted = react(rules, enzyme, *inputs, seed=seed)
            assert emitted == [f"wire({stage + 1}, {int(not (a and b))})"]
            taken.update(consumed)
        assert taken == set(inputs)  # either input can be used up
    assert react(rules, enzyme, f"wire({stage}, 1)", f"wire({stage + 1}, 1)") is None


def test_fibonacci_deconstruction():
    rules = load("fibonacci")
    assert react(rules, "decon()", "query(0)") == (["query(0)"], ["answer(0, 0)"])
    assert react(rules, "decon()", "query(1)") == (["query(1)"], ["answer(1, 1)"])
    assert react(rules, "decon()", "query(5)") == (["query(5)"], ["query(3)", "query(4)"])


def test_fibonacci_reconstruction_only_joins_consecutive_answers():
    rules = load("fibonacci")
    fib = [0, 1, 1, 2, 3, 5]
    for i, j in itertools.permutations(range(6), 2):
        found = react(
            rules, "recon()", f"answer({i}, {fib[i]})", f"answer({j}, {fib[j]})", "limit(5)"
        )
        # The first particle in the window decides n, so only ascending pairs are found.
        if j == i + 1 and j < 5:
            assert found[1] == [f"answer({j + 1}, {fib[j + 1]})"]
        else:
            assert found is None  # the 2009 matcher let 1 pair with 3


CITIES = {1: (0, 0), 2: (1, 5), 4: (3, 3), 8: (6, 2), 16: (4, 6)}


def distance(a, b):
    (ax, ay), (bx, by) = CITIES[a], CITIES[b]
    return int(0.5 + 100 * ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5)


def tour(stops):
    length = sum(itertools.starmap(distance, itertools.pairwise(stops)))
    return f"tour({', '.join(map(str, (sum(stops), length, *reversed(stops))))})"


@pytest.mark.parametrize("n", [4, 5])
def test_tsp_build_extends_every_partial_tour_correctly(n):
    rules = load("tsp")
    cities = list(CITIES)[:n]
    for size in range(1, n + 1):
        for stops in itertools.permutations(cities, size):
            for a, b in itertools.permutations(cities, 2):
                found = react(
                    rules, "build()", tour(stops), f"distance({a}, {b}, {distance(a, b)})"
                )
                if a == stops[-1] and b not in stops:
                    assert found == ([tour(stops)], [tour((*stops, b))])
                else:
                    assert found is None


@pytest.mark.parametrize("n", [4, 5])
def test_tsp_refine_destroys_the_longer_complete_tour(n):
    rules = load("tsp", all_cities=2**n - 1)
    tours = [tour(s) for s in itertools.permutations(list(CITIES)[:n])]
    lengths = {t: parse_particle(t).children[1].head for t in tours}
    for a, b in itertools.product(tours[:12], tours[::7]):
        expected = ([b], []) if lengths[a] < lengths[b] else None
        assert react(rules, "refine()", a, b) == expected
    assert react(rules, "refine()", tour((1, 2)), tours[0]) is None


@pytest.mark.parametrize(
    ("enzyme", "particles", "emitted"),
    [
        ("grass_grows", ["grass(29)"], ["grass(30)"]),
        ("grass_grows", ["grass(30)"], None),
        ("sheep_graze", ["grass(30)", "sheep(4)"], ["grass(0)", "sheep(33)"]),
        ("sheep_graze", ["grass(29)", "sheep(4)"], None),
        ("sheep_reproduce", ["sheep(4)", "sheep(9)"], ["sheep(1)", "sheep(4)", "sheep(6)"]),
        ("sheep_reproduce", ["sheep(2)", "sheep(9)"], None),
        ("sheep_die", ["sheep(0)"], []),
        ("sheep_die", ["sheep(1)"], None),
        ("sheep_live", ["sheep(4)"], ["sheep(3)"]),
        ("wolf_prey", ["sheep(4)", "wolf(20)"], ["wolf(39)"]),
        ("wolf_reproduce", ["wolf(20)", "wolf(20)"], ["wolf(20)", "wolf(9)", "wolf(9)"]),
        ("wolf_die", ["wolf(0)"], []),
        ("wolf_live", ["wolf(20)"], ["wolf(19)"]),
        ("wolf_live", ["wolf(0)"], ["wolf(0)"]),
    ],
)
def test_predation(enzyme, particles, emitted):
    expected = None if emitted is None else (particles, emitted)
    assert react(load("predation"), f"{enzyme}()", *particles) == expected


def test_oscillator_follows_its_equations_and_is_symmetric():
    rules = load("oscillator")
    x, v = -50, 0
    crossings = 0
    for t in range(300):
        _, [after] = react(rules, "update()", f"oscillator({t}, {x}, {v})")
        _, [mirrored] = react(rules, "update()", f"oscillator({t}, {-x}, {-v})")
        new_t, new_x, new_v = (c.head for c in parse_particle(after).children)
        assert new_t == t + 1
        assert abs(new_x - (x + 0.02 * (v / 2 - x * abs(x) / 50))) < 1
        assert abs(new_v - (v - x * abs(x) / 25)) < 1
        assert mirrored == f"oscillator({new_t}, {-new_x}, {-new_v})"
        crossings += (x < 0) != (new_x < 0)
        x, v = new_x, new_v
        assert abs(x) <= 60
    assert crossings >= 4


# --- the language guide -------------------------------------------------------------------------

GUIDE = (ROOT / "docs/language.md").read_text()


def guide_rules():
    blocks = re.findall(r"```text\n(.*?)```", GUIDE, re.DOTALL)
    return parse_program("\n".join(b for b in blocks if b.startswith(("enzyme", "#"))))


def test_guide_examples_work():
    rules = guide_rules()
    assert react(rules, "bump()", "A(1)") == (["A(1)"], ["B(2)"])
    assert react(rules, "react(key(1), lock(1), open(1))", "lock(1)", "key(1)") == (
        ["key(1)", "lock(1)"],
        ["open(1)"],
    )
    assert react(rules, "shut_down()", "stop(1)", "nand(0, 1)", "nand(1, 2)")[0] == ["nand(1, 2)"]


def test_built_enzymes_compute():
    """A blueprint grows a NAND chain, and the chain it built then carries a signal."""
    rules = guide_rules()
    blueprint, chain = "blueprint(0, 3)", []
    while found := react(rules, "builder()", blueprint):
        blueprint, enzyme = found[1]
        chain.append(enzyme)
    assert chain == ["nand(0, 1)", "nand(1, 2)", "nand(2, 3)"]
    signal = 1
    for stage, enzyme in enumerate(chain):
        wire = f"wire({stage}, {signal})"
        _, [out] = react(rules, enzyme, wire, wire)
        signal = 1 - signal
        assert out == f"wire({stage + 1}, {signal})"


def test_guide_mentions_every_word_and_operator():
    code = " ".join(re.findall(r"`([^`]+)`", GUIDE.replace("```", "")))
    symbols = {op for level in LEVELS for op in level}
    assert {w for w in RESERVED | symbols if w not in code} == set()
