import pytest
from hypothesis import given
from hypothesis import strategies as st

from spc.language import (
    ParseError,
    format_program,
    parse_data,
    parse_pattern,
    parse_program,
    substitute,
)
from spc.operators import OPERATORS
from spc.protein import MAX_INT, Protein


def test_program_with_comments_and_layout():
    enzymes = parse_program(
        """
        # leading comment
        enzyme first:
          IF ( MATCH(A(int))   # trailing comment
               DENATURE( $1 ) )
        enzyme second: NOOP
        """
    )
    assert list(enzymes) == ["first", "second"]
    assert str(enzymes["first"]) == "IF(MATCH(A(int)) DENATURE($1))"
    assert enzymes["first"].children[1].children[0] == Protein("DEREF", 1)
    assert parse_program("# nothing here") == {}


@pytest.mark.parametrize("label", ["A", "A1", "x", "free-belief", "stop_1", "Tour"])
def test_labels(label):
    assert parse_data(label) == Protein(label)


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("enzyme a: EMITT(1)", "line 1, column 11: unknown operator EMITT"),
        ("enzyme a:\n  MATCH(\n    VALUE)", "line 3, column 5: unknown operator VALUE: write"),
        ("enzyme a: MATCH(NOTYET(x))", "directly inside MATCH"),
        ("enzyme a: ADD(1, 2)", "separate arguments with spaces"),
        ("enzyme a: ADD(-1 2)", "negative numbers"),
        ("enzyme a: ADD(1x 2)", "cannot start with a digit"),
        ("enzyme a: LT(1)", "LT takes 2 arguments, not 1"),
        ("enzyme a: IF(1)", "IF takes 2 or 3 arguments, not 1"),
        ("enzyme a: ADD()", "ADD takes 1 or more arguments, not 0"),
        ("enzyme a: ADD(1 2", "'(' after ADD is never closed"),
        ("enzyme a: ADD(1 2))", "expected 'enzyme', found ')'"),
        ("enzyme a: EMIT(_)", "only allowed inside a pattern"),
        ("enzyme a: MATCH(A(ADD(int 1)))", "only allowed inside a pattern"),
        ("enzyme a: MATCH(A(... 1))", "must be the last child"),
        ("enzyme a: MATCH(...)", "must be the last child"),
        ("enzyme a: MATCH(int(1))", "'int' cannot have children"),
        ("enzyme a: EMIT(5(1))", "'5' cannot have children"),
        ("enzyme a: EMIT($0)", "numbered from $1"),
        ("enzyme a: EMIT($1(2))", "'$1' cannot have children"),
        ("enzyme a: EMIT(COMPLEX(x 1))", "give the particle a label"),
        (f"enzyme a: EMIT({MAX_INT + 1})", "integers can be at most"),
        ("enzyme a: tour(1)", "must start with an operator"),
        ("enzyme a NOOP", "expected ':' after the enzyme's name"),
        ("enzyme a:", "expected enzyme code, found end of text"),
        ("enzyme IF: NOOP", "IF is an operator"),
        ("enzyme 5: NOOP", "expected a name after 'enzyme'"),
        ("enzyme a: NOOP enzyme a: NOOP", "already defined"),
        ("enzyme a: ADD(1 enzyme b: NOOP", "found the keyword 'enzyme'"),
        ("enzyme a: " + "NOT(" * 300, "nested more than 200 deep"),
        ("enzyme a: @", "unexpected '@'"),
    ],
)
def test_errors_say_where_and_why(source, message):
    with pytest.raises(ParseError) as error:
        parse_program(source)
    assert message in str(error.value)


@pytest.mark.parametrize("source", ["ADD(1 2)", "$1", "_", "A(int)", "A B", "", ")"])
def test_data_cannot_contain_code(source):
    with pytest.raises(ParseError):
        parse_data(source)


def test_substitute():
    enzyme = parse_program("enzyme a: EMIT(wolf(ADD($start $1 2)))")["a"]
    assert str(substitute(enzyme, {"start": 20, "unused": 1})) == "EMIT(wolf(ADD(20 $1 2)))"
    with pytest.raises(ValueError, match=r"\$start"):
        substitute(enzyme, {})


# --- round trips on generated programs -------------------------------------------------------

labels = st.sampled_from(["A", "B1", "tour", "free-belief", "Mixed_case"])
integers = st.one_of(st.integers(0, 9), st.integers(0, MAX_INT)).map(Protein)
params = st.sampled_from(["$scale", "$wolf_dmr"]).map(Protein)


def node(heads, children, least=0):
    return st.builds(
        lambda h, c: Protein(h, *c), heads, st.lists(children, min_size=least, max_size=4)
    )


data = st.recursive(integers | labels.map(Protein), lambda kids: node(labels, kids), max_leaves=12)


@st.composite
def code(draw, depth=3):
    kinds = ["leaf"] if depth == 0 else ["leaf", "label", "operator", "operator"]
    kind = draw(st.sampled_from(kinds))
    if kind == "leaf":
        refs = st.integers(1, 5).map(lambda n: Protein("DEREF", n))
        return draw(st.one_of(integers, params, refs, labels.map(Protein)))
    if kind == "label":
        return draw(node(labels, code(depth - 1)))
    return draw(operator_call(depth))


@st.composite
def operator_call(draw, depth=3):
    op = OPERATORS[draw(st.sampled_from(sorted(OPERATORS)))]
    if op.name == "EMIT":
        return Protein("EMIT", draw(node(labels, code(max(0, depth - 1)))))
    if op.name == "MATCH":
        return Protein("MATCH", draw(pattern(max(0, depth - 1))))
    count = draw(st.integers(op.least, op.least + 2 if op.most is None else op.most))
    return Protein(op.name, *(draw(code(max(0, depth - 1))) for _ in range(count)))


@st.composite
def pattern(draw, depth=3):
    if depth == 0 or draw(st.booleans()):
        return draw(
            st.one_of(integers, labels.map(Protein), st.sampled_from(["_", "int"]).map(Protein))
        )
    kids = draw(st.lists(st.one_of(pattern(depth - 1), operator_call(depth - 1)), max_size=3))
    if draw(st.booleans()):
        kids.append(Protein("..."))
    return Protein(draw(labels), *kids)


@given(data)
def test_data_round_trip(protein):
    assert parse_data(str(protein)) == protein


@given(pattern())
def test_pattern_round_trip(protein):
    assert parse_pattern(str(protein)) == protein


@given(
    st.dictionaries(st.sampled_from(["a", "b2", "nand_ab"]), operator_call()), st.integers(1, 100)
)
def test_program_round_trip_at_any_width(enzymes, width):
    assert parse_program(format_program(enzymes, width)) == enzymes
