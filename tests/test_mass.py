import random

import pytest

from spc.engine import Compartment
from spc.language import parse_particle, parse_program
from spc.mass import SPARE, Masses, instructions, labels
from spc.space import Mixed
from spc.storage import ExactCounts

RULES = parse_program("""
enzyme grow(n): consume A(x) when x < n emit A(x + 1) B(x, C())
enzyme shrink(): consume B(...)
enzyme slow(): consume A(x) hold when chance(1, 4) emit B(x, C()) when chance(1, 4) release
enzyme copy(): keep copy() A(_) emit copy()
""")


def compartment(start: dict[str, int], places: int = 1, seed: int = 0) -> Compartment:
    made = Compartment(
        RULES, Mixed(ExactCounts(), places), random.Random(seed), masses=Masses(RULES, {"B": 4})
    )
    for text, copies in start.items():
        made.add(parse_particle(text, RULES), copies)
    return made


def count(made: Compartment, head: str) -> int:
    return made.store.count(lambda particle: particle.head == head)


@pytest.mark.parametrize(
    ("text", "mass"),
    [
        ("spare()", 1),
        ("A()", 1),
        ("A(0)", 2),
        ("A(1000000)", 2),  # an integer weighs the same whatever its value
        ("A(-1)", 2),
        ("B(1, C())", 6),
        # enzyme, consume, A(x), hold; when, chance(1, 4), emit, B(x, C()); when, chance, release
        ("slow()", 1 + 1 + 2 + 1 + (1 + 3 + 1 + 3) + (1 + 3 + 1)),
        # enzyme, keep, copy(), A(_), emit, copy()
        ("copy()", 1 + 1 + 1 + 2 + 1 + 1),
        # enzyme, consume, A(x), when, x < n, emit, A(x + 1), B(x, C()), and its parameter
        ("grow(7)", 1 + 1 + 2 + 1 + 3 + 1 + 4 + 3 + 1),
        ("bound(slow(), A(3))", 18 + 2),
    ],
)
def test_masses(text: str, mass: int) -> None:
    assert Masses(RULES, {"B": 4}).of(parse_particle(text, RULES)) == mass


def test_every_instruction_and_label_is_found() -> None:
    assert instructions(RULES["slow"]) == 18
    assert set(labels(RULES["grow"])) == {"A", "B", "C"}


@pytest.mark.parametrize("name", ["grow", "spare", "bound"])
def test_some_masses_are_fixed(name: str) -> None:
    with pytest.raises(ValueError, match="is fixed"):
        Masses(RULES, {name: 2})


def test_an_enzyme_cannot_be_called_spare() -> None:
    with pytest.raises(ValueError, match="building block"):
        Masses(parse_program("enzyme spare(): emit A()"))


@pytest.mark.parametrize(("spares", "reacts"), [(5, False), (6, True), (9, True)])
def test_a_reaction_takes_exactly_what_it_needs(spares: int, reacts: bool) -> None:
    made = compartment({"grow(9)": 1, "A(1)": 1, "spare()": spares})
    assert bool(made.tick()) == reacts
    assert count(made, "spare") == spares - 6 * reacts
    assert count(made, "B") == reacts


def test_a_reaction_gives_off_what_is_left_over() -> None:
    made = compartment({"shrink()": 1, "B(1, C())": 1})
    made.tick()
    assert made.store.count(SPARE.__eq__) == 6


def test_spares_must_be_in_the_same_place() -> None:
    """One is needed each time, so they meet as a simple enzyme and its substrate do."""
    rules = parse_program("enzyme make(): emit A()")
    total = 0
    for seed in range(200):
        made = Compartment(
            rules, Mixed(ExactCounts(), 100), random.Random(seed), masses=Masses(rules)
        )
        made.add(parse_particle("make()", rules), 1)
        made.add(SPARE, 50)
        total += sum(len(made.tick()) for _ in range(10))
    # Each tick uses one up, if any of the 50 or so left is there.
    left, expected = 50.0, 0.0
    for _ in range(10):
        chance = 1 - 0.99**left
        left, expected = left - chance, expected + chance
    assert total / 200 == pytest.approx(expected, abs=4 * (expected / 200) ** 0.5)


def test_a_bound_enzyme_waits_for_spares() -> None:
    made = compartment({"bound(slow(), A(1))": 1})
    for _ in range(30):
        made.tick()
    # It can let go and bind again, but never react.
    assert count(made, "B") == 0
    made.add(SPARE, 4)
    for _ in range(60):
        made.tick()
    assert count(made, "B") == 1
    assert count(made, "spare") == 0


def test_copying_enzymes_stop_when_the_supply_runs_out() -> None:
    made = compartment({"copy()": 2, "A(0)": 500, "spare()": 100})
    for _ in range(30):
        made.tick()
    assert count(made, "copy") == 2 + 100 // 7
    assert count(made, "spare") == 100 % 7
