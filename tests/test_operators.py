import random

import pytest

from spc.language import parse_data, parse_program
from spc.matching import Window
from spc.operators import OPERATORS, ProgramError, activate
from spc.protein import MAX_INT, Protein


def react(code, *particles, rng=None):
    enzyme = parse_program(f"enzyme test: {code}")["test"]
    window = Window([parse_data(p) for p in particles])
    reaction = activate(enzyme, window, rng or random.Random(0))
    return reaction, window


def value_of(expression, *particles, rng=None):
    """Evaluate by emitting inside a label; None if the reaction was abandoned."""
    reaction, _ = react(f"EMIT(out({expression}))", *particles, rng=rng)
    return str(reaction.emitted[0].children[0]) if reaction else None


CASES = {
    "ADD": [("ADD(1 2 3)", "6"), ("ADD(4)", "4"), ("ADD(1 x)", None), (f"ADD({MAX_INT} 1)", None)],
    "SUBTRACT": [("SUBTRACT(9 2 3)", "4"), ("SUBTRACT(2 5)", "0"), ("SUBTRACT(3)", "3")],
    "ABSDIFF": [("ABSDIFF(3 8)", "5"), ("ABSDIFF(8 3)", "5")],
    "MULTIPLY": [("MULTIPLY(2 3 4)", "24"), (f"MULTIPLY({MAX_INT} 2)", None)],
    "DIVIDE": [("DIVIDE(10 3)", "3"), ("DIVIDE(11 3)", "3"), ("DIVIDE(100 7 2)", "7"),
               ("DIVIDE(1 0)", None)],
    "POWER": [
        ("POWER(2 3)", "8"),
        ("POWER(0 0)", "1"),
        ("POWER(1 999999999)", "1"),
        ("POWER(2 64)", None),
        ("POWER(9 999999999)", None),
    ],
    "SQRT": [("SQRT(16)", "4"), ("SQRT(15)", "3"), (f"SQRT({MAX_INT})", "4294967295")],
    "SHIFTL": [("SHIFTL(117 1)", "234"), ("SHIFTL(1 64)", None), ("SHIFTL(0 9999999999)", "0")],
    "SHIFTR": [("SHIFTR(117 1)", "58"), ("SHIFTR(5 9999999999)", "0")],
    "LT": [("LT(1 2)", "1"), ("LT(2 2)", "0"), ("LT(x 2)", None)],
    "GT": [("GT(3 2)", "1"), ("GT(2 2)", "0")],
    "EQUAL": [("EQUAL(2 3)", "0"), ("EQUAL(p(1 q) p(1 q))", "1"), ("EQUAL(p(1) p(1 q))", "0")],
    "AND": [("AND(6 3)", "2"), ("AND(6)", "6"), ("AND(0 x)", "0"), ("AND(1 x)", None)],
    "OR": [("OR(6 3)", "7"), ("OR(1 x)", None)],
    "XOR": [("XOR(6 3)", "5"), ("XOR(1 1 1)", "1")],
    "NOT": [("NOT(0)", "1"), ("NOT(1)", "0"), ("NOT(6)", "0")],
    "IF": [("IF(1 7 8)", "7"), ("IF(0 7 8)", "8"), ("IF(0 7)", "NOOP"), ("IF(x 7 8)", "7"),
           ("IF(LT(x 1) 7 8)", None)],
    "EXISTS": [("EXISTS(5)", "1"), ("EXISTS(DIVIDE(1 0))", "0"), ("EXISTS(MATCH(zz))", "0")],
    "COMPLEX": [("COMPLEX(ADD(1 1) x)", "COMPLEX(2 x)"), ("COMPLEX(1 MATCH(zz))", None)],
    "BLOCK": [("BLOCK(ADD(1 1))", "BLOCK(ADD(1 1))")],
    "NOOP": [("NOOP", "NOOP")],
    "PRINT": [("PRINT(1 x)", "NOOP")],
    "GETCHILD": [("GETCHILD(p(5 6) 0)", "5"), ("GETCHILD(p(5 6) 2)", None),
                 ("GETCHILD(p x)", None)],
    "GETCHILDREVERSE": [("GETCHILDREVERSE(p(5 6) 0)", "6"), ("GETCHILDREVERSE(p(5 6) 2)", None)],
    "APPEND": [("APPEND(p(1) 2 q)", "p(1 2 q)"), ("APPEND(3 1)", None)],
    "CHANCE": [("CHANCE(0 5)", "0"), ("CHANCE(5 5)", "1"), ("CHANCE(1 0)", None)],
}  # fmt: skip


@pytest.mark.parametrize(("expression", "expected"), [c for cases in CASES.values() for c in cases])
def test_values(expression, expected):
    assert value_of(expression) == expected


BOUND_CASES = {
    "MATCH": [("MATCH(A(int))", "A(4)"), ("MATCH(C)", None)],
    "DEREF": [("COMPLEX(MATCH(B) MATCH(A(_)) $1 $2)", "COMPLEX(B A(4) B A(4))"), ("$1", None)],
    "LASTBOUND": [("COMPLEX(MATCH(B) MATCH(A(_)) LASTBOUND)", "COMPLEX(B A(4) A(4))"),
                  ("LASTBOUND", None)],
    "REBIND": [("COMPLEX(MATCH(B) REBIND(1 z) $1)", "COMPLEX(B z z)"), ("REBIND(1 z)", None)],
}  # fmt: skip


@pytest.mark.parametrize(
    ("expression", "expected"), [c for cases in BOUND_CASES.values() for c in cases]
)
def test_values_with_binding(expression, expected):
    assert value_of(expression, "A(4)", "B") == expected


def test_every_operator_is_tested():
    assert OPERATORS.keys() - CASES.keys() - BOUND_CASES.keys() == {"EMIT", "DENATURE", "RANDOM"}


def test_emit_and_denature_report_the_change():
    reaction, window = react(
        "IF(MATCH(A(int)) COMPLEX(EMIT(B(ADD(GETCHILD($1 0) 1))) DENATURE($1)))", "x", "A(1)"
    )
    assert [str(p) for p in reaction.bound] == ["A(1)"]
    assert [str(p) for p in reaction.emitted] == ["B(2)"]
    assert [str(p) for p in reaction.denatured] == ["A(1)"]
    assert [str(p) for p in window.free()] == ["x"]


def test_cofactor_stays_bound_but_is_not_denatured():
    reaction, window = react("IF(AND(MATCH(A) MATCH(helper)) DENATURE($1))", "A", "helper")
    assert [str(p) for p in reaction.bound] == ["A", "helper"]
    assert [str(p) for p in reaction.denatured] == ["A"]
    assert window.free() == []


@pytest.mark.parametrize(
    "code",
    [
        "IF(AND(MATCH(A) MATCH(missing)) DENATURE($1))",  # half-bound
        "COMPLEX(MATCH(A) DENATURE($1) EMIT(B) DIVIDE(1 0))",  # fails after making changes
        "MATCH(A)",  # binds, but changes nothing
        "COMPLEX(MATCH(A) DENATURE($1 $1))",  # one copy, denatured twice
        "DENATURE(A)",  # present, but never bound
        "COMPLEX(MATCH(A) EMIT(IF(0 1)))",  # nothing to emit
    ],
)
def test_all_or_nothing(code):
    reaction, window = react(code, "A")
    assert reaction is None
    assert len(window.free()) == 1


def test_two_equal_particles_can_both_be_denatured():
    reaction, _ = react("IF(AND(MATCH(A) MATCH(A)) DENATURE($1 $2))", "A", "A")
    assert len(reaction.denatured) == 2


def test_binding_zero_counts_as_bound():
    for condition in ("MATCH(int)", "AND(MATCH(int))", "OR(MATCH(int))", "NOT(NOT(MATCH(int)))"):
        reaction, _ = react(f"IF({condition} DENATURE($1))", "0")
        assert reaction is not None, condition


def test_failed_exists_undoes_its_own_effects_only():
    reaction, window = react(
        "COMPLEX(MATCH(A) EMIT(kept) EXISTS(COMPLEX(MATCH(B) EMIT(lost) DIVIDE(1 0))))", "A", "B"
    )
    assert [str(p) for p in reaction.emitted] == ["kept"]
    assert [str(p) for p in window.free()] == ["B"]


def test_patterns_can_use_what_is_already_bound():
    code = "IF(AND(MATCH(answer(int int)) MATCH(answer(ADD(GETCHILD($1 0) 1) int))) DENATURE($2))"
    reaction, _ = react(code, "answer(1 1)", "answer(3 2)", "answer(2 1)")
    assert [str(p) for p in reaction.denatured] == ["answer(2 1)"]


def test_random_and_chance_follow_their_odds_and_seed():
    rng = random.Random(3)
    n = 4000
    heads = sum(value_of("RANDOM", rng=rng) == "1" for _ in range(n))
    hits = sum(value_of("CHANCE(5 100)", rng=rng) == "1" for _ in range(n))
    assert abs(heads / n - 0.5) < 0.04
    assert abs(hits / n - 0.05) < 0.02
    draws = [[value_of("RANDOM", rng=r) for _ in range(20)] for r in map(random.Random, (9, 9))]
    assert draws[0] == draws[1]


def test_print_is_logged(caplog):
    caplog.set_level("INFO")
    react("PRINT(ADD(1 1) done)")
    assert "PRINT 2 done" in caplog.text


@pytest.mark.parametrize(
    "enzyme",
    [
        Protein("ADD"),
        Protein("EMIT", Protein("_")),
        Protein("EMIT", Protein("$scale")),
        Protein("MATCH", Protein("A", Protein("$scale"))),
        Protein("IF", Protein("MATCH"), 1),
    ],
)
def test_malformed_enzymes_are_reported_not_ignored(enzyme):
    with pytest.raises(ProgramError):
        activate(enzyme, Window([]), random.Random(0))
