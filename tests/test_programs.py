"""The example programs, checked against plain Python."""

import itertools
import math
import random
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from spc.engine import Compartment
from spc.language import RESERVED, format_program, parse_particle, parse_program
from spc.reactions import Place, activate
from spc.rules import LEVELS, Rule
from spc.storage import ExactCounts

ROOT = Path(__file__).parent.parent
PROGRAMS = sorted((ROOT / "programs").glob("*.spc"))
CONSTANTS = {
    "all_cities": 15, "w_numerator": 2, "w_denominator": 100,
    "edible_grass_level": 30, "food_value_of_grass": 30, "sheep_dmr": 1, "wolf_dmr": 1,
    "initial_sheep_energy": 4, "initial_wolf_energy": 20, "reproduction_chance_sheep": 100,
    "reproduction_chance_wolf": 100, "hunting_chance_wolf": 100,
    "bind": 500, "react": 20, "release": 30,
}  # fmt: skip


def load(name: str, **constants: int) -> dict[str, Rule]:
    return parse_program((ROOT / f"programs/{name}.spc").read_text(), CONSTANTS | constants)


type Changes = tuple[list[str], list[str]]  # what was consumed, and what was emitted


def attempt(
    rules: Mapping[str, Rule], enzyme: str, *particles: str, seed: int = 0
) -> Changes | None:
    """Give one enzyme a turn. The results are sorted text."""
    place = Place(map(parse_particle, particles))
    reaction = activate(rules, parse_particle(enzyme, rules), place, random.Random(seed))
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
    assert counts == {
        "fibonacci": 2, "kinetics": 1, "michaelis_menten": 1, "nand_chain": 1,
        "nand_cofactor": 1, "oscillator": 1, "predation": 9, "tsp": 3,
    }  # fmt: skip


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


def test_nand_with_a_cofactor() -> None:
    rules = load("nand_cofactor")
    for a, b in itertools.product((0, 1), repeat=2):
        wires = [f"wire({a})", f"wire({b})"]
        consumed, emitted = react(rules, "nand()", *wires, "cofactor()")
        assert consumed[0] in wires
        assert emitted == [f"wire({int(not (a and b))})"]
        assert attempt(rules, "nand()", *wires) is None


FIB = [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55]


def test_fibonacci_steps() -> None:
    rules = load("fibonacci")
    assert react(rules, "split()", "query(0)") == (["query(0)"], ["answer(0, 0)"])
    assert react(rules, "split()", "query(1)") == (["query(1)"], ["answer(1, 1)"])
    assert react(rules, "split()", "query(5)")[1] == ["query(3)", "query(4)", "sum(5)"]
    for a, b in itertools.product(range(8), repeat=2):
        answers = sorted([f"answer({a}, {FIB[a]})", f"answer({b}, {FIB[b]})"])
        expected = ([*answers, "sum(5)"], ["answer(5, 5)"]) if {a, b} == {3, 4} else None
        assert attempt(rules, "join()", "sum(5)", *answers) == expected


@pytest.mark.parametrize("queries", [{0: 3, 1: 2}, {2: 1}, {5: 7}, {5: 3, 7: 2, 1: 4}, {10: 1}])
def test_fibonacci_always_ends_with_one_answer_for_each_query(queries: dict[int, int]) -> None:
    """Nothing can be stranded, because every answer has exactly one use.

    At each n below the top, there are as many particles about n as sums waiting for one, plus the
    queries first asked. That holds after every tick, so the last sum always finds its answers.
    """
    rules = load("fibonacci")
    for seed in range(3):
        made = Compartment(rules, ExactCounts(), 3, random.Random(seed))
        for text in ("split()", "join()"):
            made.add(parse_particle(text, rules), 20)
        for n, copies in queries.items():
            made.add(parse_particle(f"query({n})"), copies)
        final = {f"answer({n}, {FIB[n]})": copies for n, copies in queries.items()}
        contents: dict[str, int] = {}
        for _ in range(3000):
            made.tick()
            contents = {str(p): c for p, c in made.store.largest(1000) if p.head not in rules}
            about: Counter[int] = Counter()
            waiting: Counter[int] = Counter()
            for text, copies in contents.items():
                n = numbers(text)[0]
                about[n] += copies
                if text.startswith("sum"):
                    waiting.update({n - 1: copies, n - 2: copies})
                if text.startswith("answer"):
                    assert numbers(text)[1] == FIB[n]
            waiting.update(queries)
            assert about == waiting
            if contents == final:
                break
        assert contents == final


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
    """Or does nothing, if it meets the longer one first."""
    rules = load("tsp")
    tours = [tour(s) for s in itertools.permutations(list(CITIES))]
    for a, b in itertools.product(tours[:12], tours[::7]):
        found = [attempt(rules, "refine()", a, b, seed=seed) for seed in range(20)]
        length_a, length_b = numbers(a)[0], numbers(b)[0]
        if length_a == length_b:
            assert found == [None] * 20
        else:
            longer = a if length_a > length_b else b
            assert ([longer], []) in found
            assert all(changes in (None, ([longer], [])) for changes in found)


def test_tsp_run_uses_the_right_distances() -> None:
    text = (ROOT / "programs/tsp.json").read_text()
    found = re.findall(r"distance\([^)]*\)", text)
    assert sorted(found) == sorted(road(a, b) for a, b in itertools.permutations(CITIES, 2))


@pytest.mark.parametrize(
    ("enzyme", "particles", "emitted"),
    [
        (
            "grass_grows",
            ["energy(1)", "grass(energy(29))"],
            ["energy(0)", "grass(energy(30))"],
        ),
        ("grass_grows", ["energy(0)", "grass(energy(29))"], None),
        ("grass_grows", ["energy(1)", "grass(energy(30))"], None),
        (
            "sheep_graze",
            ["grass(energy(30))", "sheep(energy(4))"],
            ["grass(energy(0))", "sheep(energy(33))"],
        ),
        ("sheep_graze", ["grass(energy(29))", "sheep(energy(4))"], None),
        (
            "sheep_reproduce",
            ["sheep(energy(4))", "sheep(energy(9))"],
            ["sheep(energy(1))", "sheep(energy(4))", "sheep(energy(6))"],
        ),
        ("sheep_reproduce", ["sheep(energy(2))", "sheep(energy(9))"], None),
        ("sheep_die", ["sheep(energy(0))"], []),
        ("sheep_die", ["sheep(energy(1))"], None),
        ("sheep_live", ["sheep(energy(4))"], ["sheep(energy(3))"]),
        ("wolf_prey", ["sheep(energy(4))", "wolf(energy(20))"], ["wolf(energy(23))"]),
        (
            "wolf_reproduce",
            ["wolf(energy(20))", "wolf(energy(20))"],
            ["wolf(energy(20))", "wolf(energy(9))", "wolf(energy(9))"],
        ),
        ("wolf_die", ["wolf(energy(0))"], []),
        ("wolf_live", ["wolf(energy(20))"], ["wolf(energy(19))"]),
        ("wolf_live", ["wolf(energy(0))"], None),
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
    tries = [attempt(rules, "convert()", "substrate()", seed=seed) for seed in range(20)]
    assert None in tries  # it doesn't always bind
    assert (["convert()", "substrate()"], ["bound(convert(), substrate())"]) in tries
    assert react(rules, "block()", "convert()")[1] == ["bound(block(), convert())"]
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
