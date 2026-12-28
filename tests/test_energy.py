import random

import pytest

from spc.energy import SLACK, WOUND, energy_of
from spc.engine import Compartment
from spc.language import parse_particle, parse_program
from spc.mass import Masses
from spc.space import Mixed
from spc.storage import ExactCounts

RULES = parse_program("""
enzyme pass(): consume A(energy(a)) B(energy(b)) emit A(energy(a - 1)) B(energy(b + 1))
enzyme make(): consume C(n) emit C(energy(n))
enzyme spend(cost): consume A(energy(a)) emit A(energy(a - cost))
enzyme burn(): consume A(_)
enzyme odd(): consume C(n) emit C(energy(n, n))
enzyme slow(): consume A(energy(a)) hold when chance(1, 4) emit A(energy(a + 1))
""")


def compartment(start: dict[str, int], light: int = 0, places: int = 1) -> Compartment:
    made = Compartment(
        RULES, Mixed(ExactCounts(), places), random.Random(0), conserve_energy=True, light=light
    )
    for text, copies in start.items():
        made.add(parse_particle(text, RULES), copies)
    return made


def contents(made: Compartment) -> dict[str, int]:
    return {str(p): n for p, n in made.store.largest(100)}


@pytest.mark.parametrize(
    ("text", "energy"),
    [
        ("A()", 0),
        ("A(30)", 0),  # a plain integer is only a record
        ("energy(0)", 0),
        ("sheep(energy(30))", 30),
        ("A(energy(2), B(energy(3), 9))", 5),
        ("spend(energy(4))", 4),  # what an enzyme is told to do holds none, but its parameters may
        ("bound(slow(), A(energy(5)))", 5),
    ],
)
def test_energy_of(text: str, energy: int) -> None:
    assert energy_of(parse_particle(text, RULES)) == energy


@pytest.mark.parametrize("text", ["energy()", "energy(-1)", "energy(1, 2)", "A(energy(B()))"])
def test_energy_that_makes_no_sense(text: str) -> None:
    with pytest.raises(ValueError, match="should hold one integer"):
        energy_of(parse_particle(text))


def test_a_spring_weighs_the_same_however_far_it_is_wound() -> None:
    masses = Masses(RULES)
    assert masses.of(SLACK) == masses.of(WOUND) == masses.of(parse_particle("energy(999)")) == 2


def test_energy_can_be_passed_on_for_free() -> None:
    made = compartment({"pass()": 1, "A(energy(1))": 1, "B(energy(5))": 1})
    assert len(made.tick()) == 1
    assert contents(made) == {"pass()": 1, "A(energy(0))": 1, "B(energy(6))": 1}
    assert made.heat == 0
    # Now A has none left to give.
    assert not made.tick()


@pytest.mark.parametrize(
    ("start", "why"),
    [
        ({"make()": 1, "C(1)": 1}, "energy from nothing"),
        ({"spend(3)": 1, "A(energy(2))": 1}, "less than none left"),
        ({"spend(-1)": 1, "A(energy(2))": 1}, "a negative cost"),
        ({"odd()": 1, "C(0)": 1}, "energy that makes no sense"),
    ],
)
def test_reactions_that_fail(start: dict[str, int], why: str) -> None:
    made = compartment(start)
    assert not made.tick(), why
    assert contents(made) == start
    assert made.heat == 0


def test_a_record_of_no_energy_can_become_a_slack_spring() -> None:
    made = compartment({"make()": 1, "C(0)": 1})
    assert len(made.tick()) == 1
    assert "C(energy(0))" in contents(made)


def test_what_is_lost_becomes_heat() -> None:
    made = compartment({"spend(3)": 1, "A(energy(10))": 1})
    made.tick()
    assert "A(energy(7))" in contents(made)
    assert made.heat == 3
    made.add(parse_particle("burn()", RULES), 9)
    for _ in range(30):
        made.tick()
    assert made.heat == 10


def test_a_bound_enzyme_cannot_create_energy_either() -> None:
    made = compartment({"slow()": 1, "A(energy(2))": 1})
    for _ in range(50):
        made.tick()
    assert contents(made) == {"bound(slow(), A(energy(2)))": 1}


def test_light_winds_only_free_slack_springs() -> None:
    made = compartment({"energy(0)": 5, "energy(3)": 1, "A(energy(0))": 4}, light=3)
    kinds = [reaction.kind for _, reaction in made.tick()]
    assert kinds == ["light"] * 3
    assert contents(made) == {"energy(0)": 2, "energy(1)": 3, "energy(3)": 1, "A(energy(0))": 4}
    made.tick()  # one of the three packets is wasted
    made.tick()
    assert "energy(0)" not in contents(made)
    assert made.absorbed == 5


def test_light_cannot_wind_what_a_reaction_has_used() -> None:
    rules = parse_program("enzyme take(): consume energy(0) emit A()")
    made = Compartment(
        rules, Mixed(ExactCounts(), 1), random.Random(0), conserve_energy=True, light=9
    )
    made.add(parse_particle("take()", rules), 1)
    made.add(SLACK, 1)
    assert [reaction.kind for _, reaction in made.tick()] == ["react"]
