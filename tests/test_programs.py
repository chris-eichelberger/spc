"""The example programs, checked against plain Python."""

import itertools
import math
import random
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from spc.engine import Compartment
from spc.language import RESERVED, format_program, parse_particle, parse_program
from spc.reactions import Window, activate
from spc.rules import LEVELS, Rule
from spc.storage import ExactCounts

ROOT = Path(__file__).parent.parent
PROGRAMS = sorted((ROOT / "programs").glob("*.spc"))
CONSTANTS = {
    "all_cities": 15, "w_numerator": 2, "w_denominator": 100,
    "edible_grass_level": 30, "food_value_of_grass": 30, "sheep_dmr": 1, "wolf_dmr": 1,
    "initial_sheep_energy": 4, "initial_wolf_energy": 20, "reproduction_chance_sheep": 100,
    "reproduction_chance_wolf": 100, "hunting_chance_wolf": 100, "food_value_of_sheep": 20,
}  # fmt: skip


def load(name: str, **constants: int) -> dict[str, Rule]:
    return parse_program((ROOT / f"programs/{name}.spc").read_text(), CONSTANTS | constants)


type Changes = tuple[list[str], list[str]]  # what was consumed, and what was emitted


def attempt(
    rules: Mapping[str, Rule], enzyme: str, *particles: str, seed: int = 0
) -> Changes | None:
    """Give one enzyme a turn. The results are sorted text."""
    window = Window(map(parse_particle, particles))
    reaction = activate(rules, parse_particle(enzyme, rules), window, random.Random(seed))
    if reaction is None:
        return None
    return sorted(map(str, reaction.consumed)), sorted(map(str, reaction.emitted))


def react(rules: Mapping[str, Rule], enzyme: str, *particles: str, seed: int = 0) -> Changes:
    """The same, where a reaction must happen."""
    changes = attempt(rules, enzyme, *particles, seed=seed)
    assert changes is not None
    return changes


def numbers(particle: str) -> list[int]:
    """The values inside a particle that holds only integers."""
    return [int(str(child)) for child in parse_particle(particle).children]


def test_all_programs_are_present_and_survive_a_round_trip() -> None:
    counts = {}
    for path in PROGRAMS:
        rules = load(path.stem)
        counts[path.stem] = len(rules)
        assert parse_program(format_program(rules)) == rules
    assert counts == {"fibonacci": 2, "nand_chain": 1, "oscillator": 1, "predation": 9, "tsp": 3}


@pytest.mark.parametrize("stage", [0, 1])
def test_nand(stage: int) -> None:
    rules = load("nand_chain")
    enzyme = f"nand({stage}, {stage + 1})"
    for a, b in itertools.product((0, 1), repeat=2):
        inputs = [f"wire({stage}, {a})", f"wire({stage}, {b})"]
        taken: set[str] = set()
        for seed in range(20):
            consumed, emitted = react(rules, enzyme, *inputs, seed=seed)
            assert emitted == [f"wire({stage + 1}, {int(not (a and b))})"]
            taken.update(consumed)
        assert taken == set(inputs)  # either input can be used up
    assert attempt(rules, enzyme, f"wire({stage}, 1)", f"wire({stage + 1}, 1)") is None


def test_fibonacci_deconstruction() -> None:
    rules = load("fibonacci")
    assert react(rules, "decon()", "query(0)") == (["query(0)"], ["answer(0, 0)"])
    assert react(rules, "decon()", "query(1)") == (["query(1)"], ["answer(1, 1)"])
    assert react(rules, "decon()", "query(5)") == (["query(5)"], ["query(3)", "query(4)"])


def test_fibonacci_reconstruction_only_joins_consecutive_answers() -> None:
    rules = load("fibonacci")
    fib = [0, 1, 1, 2, 3, 5]
    for i, j in itertools.permutations(range(6), 2):
        found = attempt(
            rules, "recon()", f"answer({i}, {fib[i]})", f"answer({j}, {fib[j]})", "limit(5)"
        )
        # The first particle in the window decides n, so only ascending pairs are found.
        if j == i + 1 and j < 5:
            assert found is not None
            assert found[1] == [f"answer({j + 1}, {fib[j + 1]})"]
        else:
            assert found is None  # the 2009 matcher let 1 pair with 3


CITIES = {1: (0, 0), 2: (1, 5), 4: (3, 3), 8: (6, 2), 16: (4, 6)}


def distance(a: int, b: int) -> int:
    (ax, ay), (bx, by) = CITIES[a], CITIES[b]
    return int(0.5 + 100 * ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5)


def path(stops: Sequence[int]) -> str:
    length = sum(itertools.starmap(distance, itertools.pairwise(stops)))
    fields = (sum(stops), stops[0], length, *reversed(stops))
    return f"path({', '.join(map(str, fields))})"


def tour(stops: Sequence[int]) -> str:
    length = sum(itertools.starmap(distance, itertools.pairwise([*stops, stops[0]])))
    return f"tour({', '.join(map(str, (length, *reversed(stops))))})"


def road(a: int, b: int) -> str:
    return f"distance({a}, {b}, {distance(a, b)})"


@pytest.mark.parametrize("n", [4, 5])
def test_tsp_extends_and_closes_every_path_correctly(n: int) -> None:
    rules = load("tsp", all_cities=2**n - 1)
    cities = list(CITIES)[:n]
    for size in range(1, n + 1):
        for stops in itertools.permutations(cities, size):
            for a, b in itertools.permutations(cities, 2):
                extended = closed = None
                if a == stops[-1] and b not in stops:
                    extended = ([path(stops)], [path((*stops, b))])
                if a == stops[-1] and b == stops[0] and size == n:
                    closed = ([path(stops)], [tour(stops)])
                assert attempt(rules, "extend()", path(stops), road(a, b)) == extended
                assert attempt(rules, "close()", path(stops), road(a, b)) == closed


def test_tsp_refine_destroys_the_longer_tour() -> None:
    rules = load("tsp")
    tours = [tour(s) for s in itertools.permutations(list(CITIES))]
    for a, b in itertools.product(tours[:12], tours[::7]):
        expected: Changes | None = ([b], []) if numbers(a)[0] < numbers(b)[0] else None
        assert attempt(rules, "refine()", a, b) == expected


def test_tsp_finds_the_best_round_trip() -> None:
    """The enzymes together, in a real compartment, against trying every order."""
    rules = load("tsp", all_cities=31)
    made = Compartment(rules, ExactCounts(), 100, random.Random(1))
    for text in ("extend()", "close()", "refine()"):
        made.add(parse_particle(text, rules), 200)
    for city in CITIES:
        made.add(parse_particle(path([city])), 100)
    for a, b in itertools.permutations(CITIES, 2):
        made.add(parse_particle(road(a, b)), 50)
    for _ in range(1500):
        made.tick()
    found = [numbers(str(p))[0] for p, _ in made.store.largest(10**6) if p.head == "tour"]
    assert min(found) == min(numbers(tour(s))[0] for s in itertools.permutations(CITIES))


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
        ("wolf_live", ["wolf(0)"], None),
    ],
)
def test_predation(enzyme: str, particles: list[str], emitted: list[str] | None) -> None:
    expected = None if emitted is None else (particles, emitted)
    assert attempt(load("predation"), f"{enzyme}()", *particles) == expected


def test_oscillator_is_harmonic() -> None:
    """Constant amplitude, the right period, and the shape of a cosine."""
    rules = load("oscillator")
    amplitude, w = 5000, 0.02
    state = [0, amplitude, 0]
    positions = []
    for _ in range(3000):
        _, [after] = react(rules, "step()", f"oscillator({', '.join(map(str, state))})")
        state = numbers(after)
        positions.append(state[1])
    for t, x in enumerate(positions[:314], start=1):
        assert x == pytest.approx(amplitude * math.cos(w * t), abs=0.03 * amplitude)
    for start in range(0, 2700, 300):
        assert max(map(abs, positions[start : start + 315])) == pytest.approx(amplitude, rel=0.01)
    crossings = [t for t, (a, b) in enumerate(itertools.pairwise(positions)) if (a < 0) != (b < 0)]
    period = 2 * (crossings[-1] - crossings[0]) / (len(crossings) - 1)
    assert period == pytest.approx(2 * math.pi / w, rel=0.01)


# --- the language guide -------------------------------------------------------------------------

GUIDE = (ROOT / "docs/language.md").read_text()


def guide_rules() -> dict[str, Rule]:
    blocks = re.findall(r"```text\n(.*?)```", GUIDE, re.DOTALL)
    return parse_program("\n".join(b for b in blocks if b.startswith(("enzyme", "#"))))


def test_guide_examples_work() -> None:
    rules = guide_rules()
    assert react(rules, "bump()", "A(1)") == (["A(1)"], ["B(2)"])
    assert react(rules, "react(key(1), lock(1), open(1))", "lock(1)", "key(1)") == (
        ["key(1)", "lock(1)"],
        ["open(1)"],
    )
    assert react(rules, "shut_down()", "stop(1)", "nand(0, 1)", "nand(1, 2)")[0] == ["nand(1, 2)"]


def test_built_enzymes_compute() -> None:
    """A blueprint grows a NAND chain, and the chain it built then carries a signal."""
    rules = guide_rules()
    blueprint, chain = "blueprint(0, 3)", []
    while found := attempt(rules, "builder()", blueprint):
        blueprint, enzyme = found[1]
        chain.append(enzyme)
    assert chain == ["nand(0, 1)", "nand(1, 2)", "nand(2, 3)"]
    signal = 1
    for stage, enzyme in enumerate(chain):
        wire = f"wire({stage}, {signal})"
        _, [out] = react(rules, enzyme, wire, wire)
        signal = 1 - signal
        assert out == f"wire({stage + 1}, {signal})"


def test_guide_mentions_every_word_and_operator() -> None:
    code = " ".join(re.findall(r"`([^`]+)`", GUIDE.replace("```", "")))
    symbols = {op for level in LEVELS for op in level}
    assert {w for w in RESERVED | symbols if w not in code} == set()
