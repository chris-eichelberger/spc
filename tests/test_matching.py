import pytest

from spc.language import parse_data, parse_pattern
from spc.matching import Window, build_pattern, matches
from spc.protein import Protein


def fits(pattern, data):
    built = build_pattern(parse_pattern(pattern), lambda node: None)
    return matches(built, parse_data(data))


@pytest.mark.parametrize("wanted", range(33))
def test_an_integer_binds_only_itself(wanted):
    # The Java version matched integers by bit prefix, so 2 also bound 3.
    assert [n for n in range(33) if fits(str(wanted), str(n))] == [wanted]
    assert [n for n in range(33) if fits(f"A({wanted})", f"A({n})")] == [wanted]


@pytest.mark.parametrize(
    ("pattern", "data", "expected"),
    [
        ("A(int)", "A(0)", True),
        ("A(int)", "A(x)", False),
        ("A(int)", "B(0)", False),
        ("A(int)", "A(1 2)", False),
        ("A(int)", "A", False),
        ("A", "A", True),
        ("A", "A(1)", False),
        ("_", "7", True),
        ("_", "A(b(1) 2)", True),
        ("A(_)", "A(b(1 2))", True),
        ("A(_)", "A", False),
        ("A(...)", "A", True),
        ("A(...)", "A(1 2 3)", True),
        ("A(1 ...)", "A(1 b)", True),
        ("A(1 ...)", "A(2 b)", False),
        ("A(1 ...)", "A", False),
        ("rule(_ implies _)", "rule(p implies q)", True),
        ("A(b(int) 2)", "A(b(9) 2)", True),
        ("A(b(int) 2)", "A(b(9) 3)", False),
    ],
)
def test_wildcards(pattern, data, expected):
    assert fits(pattern, data) is expected


def test_resolved_values_match_exactly_even_if_they_contain_wildcards():
    enzyme = Protein("MATCH", Protein("_"))
    built = build_pattern(Protein("DEREF", 1), lambda node: enzyme)
    assert matches(built, enzyme)
    assert not matches(built, Protein("MATCH", 5))


def test_window_holds_each_particle_once():
    one = Protein("A", 1)
    window = Window([one, Protein("B"), one])
    pattern = build_pattern(one, lambda node: None)
    assert [window.bind(pattern) for _ in range(3)] == [0, 2, None]
    assert window.free() == [Protein("B")]
    window.release(0)
    assert window.bind(pattern) == 0


def test_window_rejects_double_hold_and_release():
    window = Window([Protein("A")])
    window.hold(0)
    with pytest.raises(ValueError):
        window.hold(0)
    window.release(0)
    with pytest.raises(ValueError):
        window.release(0)
