import itertools
import random
from collections import Counter

import pytest

from spc.language import parse_particle, parse_pattern, parse_program
from spc.protein import MAX_INT, MIN_INT, Protein
from spc.reactions import Window, activate, match_pattern

type Changes = tuple[list[str], list[str]]  # what was consumed, and what was emitted


def react(
    body: str,
    *particles: str,
    rng: random.Random | None = None,
    enzyme: str = "test()",
    params: str = "",
) -> tuple[Changes | None, Window]:
    """Run one enzyme. Returns (consumed, emitted) as text, or None, and the window."""
    rules = parse_program(f"enzyme test({params}): {body}")
    window = Window(map(parse_particle, particles))
    reaction = activate(rules, parse_particle(enzyme, rules), window, rng or random.Random(0))
    if reaction is None:
        assert len(window.free()) == len(particles)  # everything was released
        return None, window
    return ([*map(str, reaction.consumed)], [*map(str, reaction.emitted)]), window


def value_of(expression: str, rng: random.Random | None = None) -> str | None:
    """An expression's value, or None if it makes the reaction fail."""
    result, _ = react(f"keep pair(p, q) emit out({expression})", "pair(key(1), 7)", rng=rng)
    if result is None:
        return None
    return result[1][0].removeprefix("out(").removesuffix(")")


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 3 * 4", "14"),
        ("(2 + 3) * 4", "20"),
        ("9 - 2 - 3", "4"),
        ("2 - 5", "-3"),
        ("-q", "-7"),
        ("q - -1", "8"),
        ("11 / 3", "3"),
        ("-11 / 3", "-3"),
        ("11 / -3", "-3"),
        ("-11 / -3", "3"),
        ("100 / 7 / 2", "7"),
        ("1 / 0", None),
        (f"{MAX_INT} + 1", None),
        (f"{MIN_INT} - 1", None),
        (f"-({MIN_INT})", None),
        (f"{MIN_INT} / -1", None),
        ("p + 1", None),
        ("6 & 3", "2"),
        ("6 | 3", "7"),
        ("1 | 2 & 2 == 3", "1"),
        ("1 < 2", "1"),
        ("2 < 2", "0"),
        ("2 <= 2", "1"),
        ("3 > 2", "1"),
        ("2 >= 3", "0"),
        ("p < 2", None),
        ("q == 7", "1"),
        ("q != 7", "0"),
        ("p == key(1)", "1"),
        ("p == key(2)", "0"),
        ("p != 1", "1"),
        ("1 and 2", "1"),
        ("1 and 0", "0"),
        ("0 and p", "0"),
        ("1 and p", None),
        ("0 or 2", "1"),
        ("1 or p", "1"),
        ("0 or p", None),
        ("not 0", "1"),
        ("not 6", "0"),
        ("not 1 == 2", "1"),
        ("not 0 and 0", "0"),
        ("abs(-4)", "4"),
        ("min(3, -2)", "-2"),
        ("max(3, -2)", "3"),
        ("max(3, p)", None),
        ("chance(0, 5)", "0"),
        ("chance(5, 5)", "1"),
        ("chance(1, 0)", None),
        ("p, box(q + 1, p)", "key(1), box(8, key(1))"),
    ],
)
def test_expressions(expression: str, expected: str | None) -> None:
    assert value_of(expression) == expected


def test_chance_follows_its_odds_and_seed() -> None:
    rng = random.Random(3)
    hits = sum(value_of("chance(5, 100)", rng) == "1" for _ in range(3000))
    assert abs(hits / 3000 - 0.05) < 0.02
    draws = [[value_of("chance(1, 2)", r) for _ in range(20)] for r in map(random.Random, (9, 9))]
    assert draws[0] == draws[1]


# --- patterns


def fits(pattern: str, particle: str) -> dict[str, str | list[str]] | None:
    values = match_pattern(parse_pattern(pattern), parse_particle(particle), {}, random.Random(0))
    if values is None:
        return None
    return {k: [*map(str, v)] if isinstance(v, tuple) else str(v) for k, v in values.items()}


@pytest.mark.parametrize("wanted", range(33))
def test_an_integer_binds_only_itself(wanted: int) -> None:
    # The Java version matched integers by bit prefix, so 2 also bound 3.
    assert [n for n in range(33) if fits(f"A({wanted})", f"A({n})") is not None] == [wanted]


@pytest.mark.parametrize(
    ("pattern", "particle", "expected"),
    [
        ("A()", "A()", {}),
        ("A()", "A(1)", None),
        ("A(x)", "A(1)", {"x": "1"}),
        ("A(x)", "A(b(2))", {"x": "b(2)"}),
        ("A(x)", "A()", None),
        ("A(x)", "A(1, 2)", None),
        ("A(x)", "B(1)", None),
        ("A(_, _)", "A(1, 2)", {}),
        ("A(x, x)", "A(2, 2)", {"x": "2"}),
        ("A(x, x)", "A(2, 3)", None),
        ("A(x, x + 1)", "A(2, 3)", {"x": "2"}),
        ("A(x, x + 1)", "A(b(), 3)", None),
        ("A(b(x), x)", "A(b(4), 4)", {"x": "4"}),
        ("A(-1)", "A(-1)", {}),
        ("A(...)", "A()", {}),
        ("A(1, ...)", "A(1, 2, 3)", {}),
        ("A(1, ...)", "A()", None),
        ("A(x, more...)", "A(1, 2, 3)", {"x": "1", "more": ["2", "3"]}),
        ("A(more...)", "A()", {"more": []}),
        ("A(b(more...), more...)", "A(b(1, 2), 1, 2)", {"more": ["1", "2"]}),
        ("A(b(more...), more...)", "A(b(1, 2), 1)", None),
    ],
)
def test_patterns(pattern: str, particle: str, expected: dict[str, str | list[str]] | None) -> None:
    assert fits(pattern, particle) == expected


# --- reactions


def test_consume_keep_and_emit() -> None:
    result, window = react("consume A(n) keep helper() emit B(n + 1)", "x()", "helper()", "A(1)")
    assert result == (["A(1)"], ["B(2)"])
    assert [*map(str, window.free())] == ["x()"]  # the helper is used up for this tick


def test_consume_one_takes_either_and_only_one() -> None:
    rng = random.Random(1)
    runs = [
        react("consume one A(1) A(2) A(3)", "A(1)", "A(2)", "A(3)", rng=rng) for _ in range(300)
    ]
    taken = [result[0] for result, _ in runs if result is not None]
    assert len(taken) == 300
    assert {len(t) for t in taken} == {1}
    assert all(70 < taken.count([f"A({n})"]) < 130 for n in (1, 2, 3))


@pytest.mark.parametrize(
    "body",
    [
        "consume A(_) B(_)",  # half-bound
        "consume A(x) emit B(x / 0)",
        "consume A(x) when x == 2 emit B(x)",
        "consume A(x) when 1 / 0",
        "consume A(x) emit x",  # an integer is not a particle
        "keep A(x) when x == 2 emit B() when x == 1",  # chosen outcome changes nothing
    ],
)
def test_all_or_nothing(body: str) -> None:
    assert react(body, "A(1)")[0] is None


def test_first_true_outcome_wins() -> None:
    body = "consume A(x) when x < 5 emit low() when x < 9 emit mid() when x == 20"
    assert react(body, "A(1)")[0] == (["A(1)"], ["low()"])
    assert react(body, "A(7)")[0] == (["A(7)"], ["mid()"])
    assert react(body, "A(20)")[0] == (["A(20)"], [])
    assert react(body, "A(10)")[0] is None


def test_equal_particles_are_bound_separately() -> None:
    assert react("consume A(x) A(x)", "A(1)")[0] is None
    assert react("consume A(x) A(x)", "A(1)", "A(1)")[0] == (["A(1)", "A(1)"], [])


def test_later_patterns_use_earlier_names() -> None:
    result, _ = react("keep A(n) consume A(n + 1)", "A(1)", "A(5)", "A(2)")
    assert result == (["A(2)"], [])


def test_other_combinations_are_tried_before_giving_up() -> None:
    result, _ = react("consume A(n) keep B(n)", "A(1)", "A(2)", "B(2)", "A(3)")
    assert result == (["A(2)"], [])


def test_particles_are_chosen_fairly() -> None:
    """Each particle is as likely as any other, so a kind with three copies gets three shares."""
    rng, chosen = random.Random(1), Counter[str]()
    for _ in range(4000):
        result, _ = react("consume A(_)", "A(1)", "B(0)", "A(1)", "A(2)", "A(1)", rng=rng)
        assert result is not None
        chosen.update(result[0])
    # A(1) also gets the turns that start at B(0), as it comes next.
    assert chosen["A(2)"] / 4000 == pytest.approx(1 / 5, abs=0.03)


def test_a_false_condition_is_not_retried() -> None:
    """Otherwise an enzyme could keep rolling `chance` until it won."""
    rng = random.Random(1)
    won = sum(
        react("consume A(n) when n == 2", "A(1)", "A(2)", rng=rng)[0] is not None
        for _ in range(2000)
    )
    assert won / 2000 == pytest.approx(1 / 2, abs=0.05)


def test_one_false_condition_does_not_stop_every_equal_enzyme() -> None:
    rules = parse_program("enzyme test(): consume A(n) when n == 2")
    enzyme, rng = parse_particle("test()", rules), random.Random(1)
    window = Window([Protein("A", 1), Protein("A", 2)])
    reactions = [activate(rules, enzyme, window, rng) for _ in range(30)]
    assert sum(r is not None for r in reactions) == 1
    assert window.free() == [Protein("A", 1)]


def test_reacts_exactly_when_some_combination_fits() -> None:
    rules = parse_program("""
    enzyme test(): consume A(x) A(x + 1) B(x, y) consume one C(y) C(_) emit D(y)
    """)
    enzyme = parse_particle("test()", rules)
    outcomes = []
    for seed in range(1500):
        rng = random.Random(seed)
        data = [Protein("A", rng.randrange(4)) for _ in range(4)]
        data += [Protein("B", rng.randrange(4), rng.randrange(2)) for _ in range(2)]
        data += [Protein("C", rng.randrange(3)) for _ in range(2)]
        rng.shuffle(data)
        possible = {
            b.children[1]
            for a1, a2, b, c1, _ in itertools.permutations(data, 5)
            if (a1.head, a2.head, b.head, c1.head, _.head) == ("A", "A", "B", "C", "C")
            and int(str(a2.children[0])) == int(str(a1.children[0])) + 1
            and b.children == (a1.children[0], c1.children[0])
        }
        window = Window(data)
        reaction = activate(rules, enzyme, window, rng)
        outcomes.append(reaction is not None)
        if reaction is None:
            assert not possible
            assert len(window.free()) == len(data)
        else:
            assert reaction.emitted[0].children[0] in possible
            assert Counter(window.free()) == Counter(data) - Counter(reaction.bound)
    assert 100 < sum(outcomes) < 1400


def test_searching_stops_at_the_limit() -> None:
    rules = parse_program("enzyme add(): consume n(x) n(y) n(x + y + 1)")
    enzyme = parse_particle("add()", rules)
    window = Window([Protein("n", 2 * i) for i in range(100)], tries=500)  # no match exists
    for _ in range(3):
        assert activate(rules, enzyme, window, random.Random(0)) is None
    assert window.cut_short == {"add": 1}  # equal enzymes don't repeat the search
    assert len(window.free()) == 100
    small = Window([Protein("n", 2 * i) for i in range(5)], tries=500)
    assert activate(rules, enzyme, small, random.Random(0)) is None
    assert not small.cut_short


def test_equal_particles_count_as_one_try() -> None:
    rules = parse_program("enzyme add(): consume n(x) n(x + 1)")
    window = Window([Protein("n", 5)] * 1000, tries=2)
    assert activate(rules, parse_particle("add()", rules), window, random.Random(0)) is None
    assert not window.cut_short


def test_rest_is_emitted_in_place() -> None:
    result, _ = react("consume A(x, r...) emit A(r..., x)", "A(1, 2, 3)")
    assert result == (["A(1, 2, 3)"], ["A(2, 3, 1)"])


def test_parameters_can_be_particles() -> None:
    enzyme = "test(key(1), lock(1), open(1))"
    body = "consume a b emit c"
    result, _ = react(body, "lock(1)", "key(2)", "key(1)", enzyme=enzyme, params="a, b, c")
    assert result == (["key(1)", "lock(1)"], ["open(1)"])


def test_captured_particles_can_be_bound_and_emitted() -> None:
    result, _ = react("consume box(p) p emit p", "box(key(1))", "key(2)", "key(1)")
    assert result == (["box(key(1))", "key(1)"], ["key(1)"])


def test_windows_reject_double_hold_and_release() -> None:
    window = Window([parse_particle("A()")])
    window.hold(0)
    with pytest.raises(ValueError, match="already held"):
        window.hold(0)
    window.release(0)
    with pytest.raises(ValueError, match="not held"):
        window.release(0)


def test_activating_a_non_enzyme_is_an_error() -> None:
    rules = parse_program("enzyme go(n): emit A(n)")
    for particle in ("A(1)", "go()"):
        with pytest.raises(ValueError, match=r"not an enzyme|should have 1"):
            activate(rules, parse_particle(particle), Window([]), random.Random(0))
