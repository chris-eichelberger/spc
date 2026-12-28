import pytest
from hypothesis import given
from hypothesis import strategies as st

from spc.language import (
    RESERVED,
    ParseError,
    format_program,
    parse_particle,
    parse_pattern,
    parse_program,
)
from spc.protein import MAX_INT, MIN_INT, Protein
from spc.rules import (
    COMPARISONS,
    CONSUME,
    CONSUME_ONE,
    FUNCTIONS,
    KEEP,
    PRECEDENCE,
    Anything,
    Binary,
    Bind,
    Binding,
    Call,
    Equals,
    Expr,
    Hold,
    Literal,
    Make,
    Name,
    Outcome,
    Pattern,
    Rest,
    Rule,
    Shape,
    Spread,
    Unary,
)


def test_layout_and_comments_do_not_matter() -> None:
    tidy = parse_program("enzyme a(n):\n  consume  A(x)  # comment\n  when     x<n\n  emit B(x+1)")
    dense = parse_program("enzyme a(n):consume A(x)when x<n emit B(x+1)")
    assert tidy == dense
    assert parse_program("# nothing here") == {}


def test_formatted_layout() -> None:
    source = """\
enzyme nand(from, to):
  consume one  wire(from, x)  wire(from, y)
  keep         power(_, ...)
  when         x < 2 and (y < 2 or not (x and y))
  emit         wire(to, not (x and y))
"""
    assert format_program(parse_program(source)) == source


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("consume A(1)) ", "expected a particle, found ')'"),
        ("consume A(1", "'(' after A is never closed"),
        ("consume A(1 2)", "expected ',' or ')' in A(...), found '2'"),
        ("consume A(1), A(2)", "with spaces, not commas"),
        ("consume A(1x)", "cannot start with a digit"),
        ("consume A(_x)", "cannot start with '_'"),
        ("consume A(x) when x = 1", "use '==' to compare"),
        ("consume A(x) when 1 < x < 3", "comparisons cannot be chained"),
        ("consume A(x) when y", "y has no value here; if it is a particle, write y()"),
        ("consume A", "A has no value here"),
        ("consume 5", "expected a particle, found '5'"),
        ("consume A(x + 1)", "x has no value here"),
        ("consume A(..., 1)", "'...' must come last"),
        ("consume A(x, x...)", "x already stands for one value"),
        ("consume A(r...) emit B(r)", "write r... inside a particle"),
        ("consume A(r) emit B(r...)", "r... has no value here"),
        ("consume A(chance(1, 2))", "chance is not allowed in a pattern"),
        ("consume A(when)", "expected a value, found 'when'"),
        ("consume one A(1)", "needs at least two"),
        ("keep A(1)", "never consumes or emits"),
        ("", "never consumes or emits"),
        ("emit A(_)", "'_' is only allowed in a pattern"),
        ("emit A(min(1))", "min takes 2 arguments, not 1"),
        ("emit chance(1, 2)", "'chance' is a reserved word"),
        (f"emit A({MAX_INT + 1})", "does not fit in 64 bits"),
        ("emit A($x)", "no value was given for $x"),
        ("emit A(1) emit A(2)", "'emit' without 'when' must be the only outcome"),
        ("emit A(1) when 1 emit A(2)", "'emit' without 'when' must be the only outcome"),
        ("when 1 emit A(1) emit A(2)", "start another 'when'"),
        ("emit A(1) consume A(2)", "'consume' must come before"),
        ("consumes A(1)", "never consumes or emits"),
        ("emit test(1)", "enzyme test has 0 parameters, not 1"),
        ("consume test(...) test(1, ...)", "enzyme test has 0 parameters, not 1"),
        ("consume A(r...) emit test(r...)", "write out the parameters of enzyme test"),
        ("emit A(" + "(" * 200, "nested more than 50 deep"),
        ("emit " + "A(" * 200, "nested more than 50 deep"),
        ("consume " + "A(" * 200, "nested more than 50 deep"),
        ("emit A(" + "-" * 200, "nested more than 50 deep"),
        ("emit A(1" + "+1" * 200, "too long"),
        ("emit A(1) enzyme test(): emit A(1)", "already defined"),
        ("emit @", "unexpected '@'"),
        ("hold emit A(1)", "nothing to hold"),
        ("keep A(1) hold hold", "only one 'hold'"),
        ("keep A(1) when 1 when 2 hold", "only one 'when'"),
        ("keep A(1) emit B(1) hold", "no 'emit', can come before 'hold'"),
        ("keep A(1) release", "'release' needs a 'hold' before it"),
        ("keep A(1) hold when 1 emit B(1) release", "a 'when' of its own"),
        ("keep A(1) hold release when 1 emit B(1)", "'release' without 'when' must be the only"),
        ("keep A(1) hold consume B(1)", "'consume' must come before"),
        ("emit bound(test())", "only an enzyme with 'hold' can make"),
        ("consume bound(test(), _)", "test is not an enzyme with 'hold'"),
        ("consume bound(A(), _)", "A is not an enzyme with 'hold'"),
        ("consume bound()", "starts with an enzyme"),
        ("keep A(1) bound(test(), _) hold", "test holds 2 particles, not 1"),
    ],
)
def test_errors_in_a_rule(body: str, message: str) -> None:
    with pytest.raises(ParseError) as error:
        parse_program(f"enzyme test(): {body}")
    assert message in str(error.value)


@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("rule a(): emit A()", "line 1, column 1: expected 'enzyme'"),
        ("enzyme a: emit A()", "expected '(' after the enzyme's name"),
        ("enzyme a() emit A()", "expected ':' after the parameters"),
        ("enzyme a(x, x): emit A()", "two parameters have the same name"),
        ("enzyme a(5): emit A()", "expected a parameter name, found '5'"),
        ("enzyme emit(): emit A()", "'emit' is a reserved word"),
        ("enzyme bound(): emit A()", "'bound' is the label of an enzyme with what it holds"),
        ("enzyme a():\n  emit B()\n\nenzym b():\n emit A()", "line 4, column 1"),
        ("enzyme a():\n  emit b(1)\nenzyme b(x, y): emit A()", "line 2, column 8: enzyme b has 2"),
    ],
)
def test_errors_between_rules(source: str, message: str) -> None:
    with pytest.raises(ParseError) as error:
        parse_program(source)
    assert message in str(error.value)


def test_formatted_hold() -> None:
    source = """\
enzyme convert(n):
  consume  A(x)
  when     x < n
  hold
  when     chance(1, 10)
  emit     B(x)
  when     chance(2, 10)
  release
"""
    assert format_program(parse_program(source)) == source


def test_bound_particles_must_be_something_an_enzyme_could_hold() -> None:
    rules = parse_program("enzyme grip(n): keep A(x) B(x, n) hold  enzyme bump(): consume A(x)")
    good = "bound(grip(2), A(1), B(1, 2))"
    assert str(parse_particle(good, rules)) == good
    for pattern in ("bound(grip(_), _, _)", "bound(grip(2), ...)", "bound(...)", "bound(_, A(1))"):
        parse_pattern(pattern, rules)
    for bad in (
        "bound()",
        "bound(1)",
        "bound(grip(2))",
        "bound(grip(2), A(1), B(3, 2))",
        "bound(bump(), A(1))",
        "C(bound(A(1), A(1)))",
    ):
        with pytest.raises(ParseError, match="could make bound"):
            parse_particle(bad, rules)


def test_constants() -> None:
    rules = parse_program("enzyme a(): emit A($start + 1, $low)", {"start": 20, "low": -3})
    assert str(rules["a"].outcomes[0].emit[0]) == "A(20 + 1, -3)"


def test_particles() -> None:
    rules = parse_program("enzyme nand(from, to): emit wire(from, to)")
    assert parse_particle("nand(0, 1)", rules) == Protein("nand", 0, 1)
    assert parse_particle("wolf($e / 2, -1)", constants={"e": 9}) == Protein("wolf", 4, -1)
    for bad in ("nand(0)", "wire(x)", "wire(_)", "5", "wire", "wire() wire()", "", "a(1 / 0)"):
        with pytest.raises(ParseError):
            parse_particle(bad, rules)
    for bad in ("a(chance(1, 2))", "chance(1, 2)"):
        with pytest.raises(ParseError):
            parse_particle(bad)


def test_patterns_are_checked_against_enzymes() -> None:
    rules = parse_program("enzyme nand(from, to): emit wire(from, to)")
    assert str(parse_pattern("nand(_, ...)", rules)) == "nand(_, ...)"
    with pytest.raises(ParseError):
        parse_pattern("nand(_)", rules)


# --- round trips on generated rules -------------------------------------------------------------

labels = st.sampled_from(["A", "tour", "free_belief"])
integers = st.one_of(st.integers(-9, 9), st.integers(MIN_INT, MAX_INT))


@st.composite
def expressions(draw: st.DrawFn, names: set[str], depth: int = 3) -> Expr:
    kinds = ["literal"] + ["name"] * bool(names)
    if depth:
        kinds += ["make", "call", "not", "minus", "binary", "binary", "binary"]
    kind = draw(st.sampled_from(kinds))
    inner = expressions(names, depth - 1)
    match kind:
        case "literal":
            return Literal(draw(integers))
        case "name":
            return Name(draw(st.sampled_from(sorted(names))))
        case "make":
            return Make(draw(labels), tuple(draw(st.lists(inner, max_size=3))))
        case "call":
            function = draw(st.sampled_from(sorted(FUNCTIONS)))
            return Call(function, tuple(draw(inner) for _ in range(FUNCTIONS[function])))
        case "not":
            return Unary("not", draw(inner))
        case "minus":
            operand = draw(inner)
            # The parser reads "-5" as a literal, so it never builds this one.
            if isinstance(operand, Literal) and operand.value >= 0:
                return Literal(-operand.value)
            return Unary("-", operand)
    operator = draw(st.sampled_from(sorted(PRECEDENCE.keys() - {"not"})))
    return Binary(operator, draw(inner), draw(inner))


@st.composite
def shapes(draw: st.DrawFn, names: set[str], rests: set[str], depth: int = 2) -> Shape:
    """A pattern; names it introduces are added to `names` and `rests`."""
    parts: list[Pattern | Rest] = []
    for _ in range(draw(st.integers(0, 3))):
        kind = draw(st.sampled_from(["any", "bind", "literal", "known", "shape"]))
        fresh = f"v{len(names) + len(rests)}"
        if kind == "any":
            parts.append(Anything())
        elif kind == "bind":
            names.add(fresh)
            parts.append(Bind(fresh))
        elif kind == "known" and names:
            known: Expr = Name(draw(st.sampled_from(sorted(names))))
            if draw(st.booleans()):
                known = Binary("+", known, Literal(draw(integers)))
            parts.append(Equals(known))
        elif kind == "shape" and depth:
            parts.append(draw(shapes(names, rests, depth - 1)))
        else:
            parts.append(Equals(Literal(draw(integers))))
    if draw(st.booleans()):
        name = draw(st.sampled_from([None, f"v{len(names) + len(rests)}"]))
        if name:
            rests.add(name)
        parts.append(Rest(name))
    return Shape(draw(labels), tuple(parts))


@st.composite
def rules(draw: st.DrawFn, name: str = "rule") -> Rule:
    params = draw(st.sampled_from(["", "p", "pq"]).map(tuple))
    names: set[str] = set(params)
    rests: set[str] = set()
    bindings = []
    for kind in draw(st.lists(st.sampled_from([CONSUME, CONSUME_ONE, KEEP]), max_size=3)):
        count = draw(st.integers(1 + (kind == CONSUME_ONE), 3))
        bindings.append(Binding(kind, tuple(draw(shapes(names, rests)) for _ in range(count))))

    def product() -> Make:
        children: list[Expr | Spread] = [*draw(st.lists(expressions(names, 2), max_size=3))]
        spreads = st.sampled_from([None, *map(Spread, sorted(rests))])
        if (spread := draw(spreads)) is not None:
            children.append(spread)
        return Make(draw(labels), tuple(children))

    if draw(st.booleans()):
        outcomes = [Outcome(None, (product(),))]
    else:
        outcomes = [
            Outcome(draw(expressions(names)), tuple(product() for _ in range(count)))
            for count in draw(st.lists(st.integers(0, 2), min_size=1, max_size=3))
        ]
        outcomes.append(Outcome(Literal(1), (product(),)))
    hold = None
    if draw(st.booleans()) and bindings:
        hold = Hold(draw(st.one_of(st.none(), expressions(names))))
        if draw(st.booleans()):
            outcomes.insert(0, Outcome(draw(expressions(names)), (), release=True))
            outcomes = [o for o in outcomes if o.when is not None]
        elif draw(st.booleans()):
            outcomes = [Outcome(None, (), release=True)] * draw(st.integers(0, 1))
    return Rule(name, params, tuple(bindings), tuple(outcomes), hold)


@given(expressions(set(), 4))
def test_expression_round_trip(expr: Expr) -> None:
    parsed = parse_program(f"enzyme a(): emit out({expr})")["a"]
    assert parsed.outcomes[0].emit == (Make("out", (expr,)),)


@given(rules("first"), rules("second"))
def test_program_round_trip(first: Rule, second: Rule) -> None:
    program = {"first": first, "second": second}
    assert parse_program(format_program(program)) == program


@given(
    st.recursive(integers, lambda c: st.builds(lambda k: Protein("p", *k), st.lists(c, max_size=3)))
)
def test_particle_round_trip(value: int | Protein) -> None:
    particle = Protein("p", value)
    assert parse_particle(str(particle)) == particle


def test_reserved_words_cover_the_grammar() -> None:
    assert (
        set(FUNCTIONS)
        | {"and", "or", "not", "enzyme", "consume", "one", "keep", "when", "emit"}
        | {"hold", "release"}
        == RESERVED
    )
    assert not RESERVED & set(COMPARISONS)
