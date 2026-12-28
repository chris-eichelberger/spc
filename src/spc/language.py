"""The `.spc` language: source text to rules and particles. Defined in `docs/language.md`."""

import random
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

from spc.protein import MAX_DEPTH, MAX_INT, MIN_INT, Protein
from spc.reactions import Failed, evaluate, held_values
from spc.rules import (
    BOUND,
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

KEYWORDS = frozenset(
    {"enzyme", "consume", "one", "keep", "hold", "when", "emit", "release", "and", "or", "not"}
)
RESERVED = KEYWORDS | FUNCTIONS.keys()

_TOKEN = re.compile(
    r"""
      (?P<space>\s+|\#[^\n]*)
    | (?P<integer>\d+(?![A-Za-z0-9_]))
    | (?P<constant>\$[A-Za-z][A-Za-z0-9_]*)
    | (?P<name>[A-Za-z][A-Za-z0-9_]*|_(?![A-Za-z0-9_]))
    | (?P<symbol>\.\.\.|[=!<>]=|[-+*/&|<>():,])
    """,
    re.VERBOSE,
)


class ParseError(ValueError):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"line {line}, column {column}: {message}")
        self.line = line
        self.column = column


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    text: str
    position: int

    def __str__(self) -> str:
        return repr(self.text) if self.text else "end of text"


@dataclass(frozen=True, slots=True)
class _Use:
    """A labelled term, checked against the enzymes once they are all known."""

    label: str
    count: int
    has_rest: bool
    in_pattern: bool
    position: int
    first: str | None = None  # the label of its first child, in a pattern


class _Parser:
    def __init__(self, source: str, constants: Mapping[str, int]) -> None:
        self.source = source
        self.constants = constants
        self.tokens = list(self._tokenize())
        self.next = 0
        self.depth = 0
        self.names: set[str] = set()  # names that have a value at this point
        self.rests: set[str] = set()  # the same, for `name...`
        self.uses: list[_Use] = []
        self.in_enzyme = False

    # --- tokens

    def _tokenize(self) -> Iterator[_Token]:
        position = 0
        while position < len(self.source):
            found = _TOKEN.match(self.source, position)
            if found is None:
                raise self.error(self._explain(position), position)
            kind = found.lastgroup or ""
            if kind != "space":
                yield _Token(kind, found.group(), position)
            position = found.end()
        yield _Token("end", "", position)

    def _explain(self, position: int) -> str:
        character = self.source[position]
        if character.isdigit():
            return "a name cannot start with a digit"
        if character == "=":
            return "unexpected '='; use '==' to compare"
        if character == "_":
            return "a name cannot start with '_'"
        return f"unexpected {character!r}"

    def error(self, message: str, position: int) -> ParseError:
        before = self.source[:position]
        return ParseError(message, before.count("\n") + 1, position - before.rfind("\n"))

    def peek(self, ahead: int = 0) -> _Token:
        return self.tokens[min(self.next + ahead, len(self.tokens) - 1)]

    def take(self) -> _Token:
        token = self.peek()
        if token.kind != "end":
            self.next += 1
        return token

    def accept(self, text: str) -> bool:
        if self.peek().text == text:
            self.take()
            return True
        return False

    def expect(self, text: str, where: str) -> None:
        token = self.take()
        if token.text != text:
            raise self.error(f"expected {text!r} {where}, found {token}", token.position)

    def finish(self) -> None:
        if self.peek().kind != "end":
            raise self.error(f"unexpected {self.peek()}", self.peek().position)

    def at_call(self) -> bool:
        return self.peek().kind == "name" and self.peek(1).text == "("

    def new_name(self, what: str) -> str:
        token = self.take()
        if token.kind != "name" or token.text == "_":
            raise self.error(f"expected {what}, found {token}", token.position)
        if token.text in RESERVED:
            raise self.error(f"{token.text!r} is a reserved word", token.position)
        return token.text

    def comma_separated[T](self, parent: str, item: Callable[[], T]) -> tuple[T, ...]:
        """Items up to the closing parenthesis; the opening one is already taken."""
        opening = self.tokens[self.next - 1]
        items: list[T] = []
        if self.accept(")"):
            return ()
        while True:
            items.append(item())
            token = self.take()
            if token.text == ")":
                return tuple(items)
            if token.kind == "end":
                raise self.error(f"'(' after {parent} is never closed", opening.position)
            if token.text != ",":
                message = f"expected ',' or ')' in {parent}(...), found {token}"
                raise self.error(message, token.position)

    def nested[T](self, parse: Callable[[], T]) -> T:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise self.error(f"nested more than {MAX_DEPTH} deep", self.peek().position)
        try:
            return parse()
        finally:
            self.depth -= 1

    # --- expressions

    def expression(self, level: int = 0) -> Expr:
        return self.nested(lambda: self._expression(level))

    def _expression(self, level: int) -> Expr:
        """Everything that binds at least as tightly as `level`."""
        left: Expr
        if self.peek().text == "not" and level <= PRECEDENCE["not"]:
            self.take()
            left = Unary("not", self.expression(PRECEDENCE["not"]))
        else:
            left = self._negation()
        length = 0
        while self.peek().text != "not" and PRECEDENCE.get(self.peek().text, -1) >= level:
            operator = self.take()
            left = Binary(operator.text, left, self.expression(PRECEDENCE[operator.text] + 1))
            if operator.text in COMPARISONS and self.peek().text in COMPARISONS:
                message = "comparisons cannot be chained; join them with 'and'"
                raise self.error(message, self.peek().position)
            length += 1
            if length > MAX_DEPTH:
                raise self.error("this expression is too long", operator.position)
        return left

    def _negation(self) -> Expr:
        if self.peek().text != "-":
            return self._atom()
        minus = self.take()
        if self.peek().kind == "integer":
            return self._integer(self.take(), minus)
        return Unary("-", self.nested(self._negation))

    def _integer(self, token: _Token, minus: _Token | None = None) -> Literal:
        value = -int(token.text) if minus else int(token.text)
        if not MIN_INT <= value <= MAX_INT:
            raise self.error("this integer does not fit in 64 bits", token.position)
        return Literal(value)

    def _atom(self) -> Expr:
        if self.at_call():
            return self._function() if self.peek().text in FUNCTIONS else self.make()
        token = self.take()
        if token.kind == "integer":
            return self._integer(token)
        if token.kind == "constant":
            name = token.text[1:]
            if name not in self.constants:
                raise self.error(f"no value was given for {token.text}", token.position)
            return Literal(self.constants[name])
        if token.text == "(":
            inner = self.expression()
            self.expect(")", "to close the parenthesis")
            return inner
        if token.text == "_":
            raise self.error("'_' is only allowed in a pattern", token.position)
        if token.kind != "name" or token.text in RESERVED:
            raise self.error(f"expected a value, found {token}", token.position)
        self._check_known(token)
        return Name(token.text)

    def _check_known(self, token: _Token) -> None:
        name = token.text
        if name in self.rests:
            message = f"{name} stands for several children; write {name}... inside a particle"
            raise self.error(message, token.position)
        if name not in self.names:
            message = f"{name} has no value here; if it is a particle, write {name}()"
            raise self.error(message, token.position)

    def _function(self) -> Call:
        token = self.take()
        self.take()
        arguments = self.comma_separated(token.text, self.expression)
        expected = FUNCTIONS[token.text]
        if len(arguments) != expected:
            message = f"{token.text} takes {expected} arguments, not {len(arguments)}"
            raise self.error(message, token.position)
        return Call(token.text, arguments)

    def make(self) -> Make:
        position = self.peek().position
        label = self.new_name("a particle")
        if label == BOUND and self.in_enzyme:
            message = "only an enzyme with 'hold' can make a bound(...) particle, by binding"
            raise self.error(message, position)
        self.take()
        children = self.comma_separated(label, self._child)
        has_rest = any(isinstance(c, Spread) for c in children)
        self.uses.append(_Use(label, len(children), has_rest, False, position))
        return Make(label, children)

    def _child(self) -> Expr | Spread:
        if self.peek().kind == "name" and self.peek(1).text == "...":
            token = self.take()
            self.take()
            if token.text not in self.rests:
                raise self.error(f"{token.text}... has no value here", token.position)
            return Spread(token.text)
        return self.expression()

    # --- patterns

    def particle_pattern(self) -> Pattern:
        """A whole particle: a labelled shape, or a name that already has a value."""
        token = self.peek()
        if self.at_call():
            return self.shape()
        if token.kind != "name" or token.text in RESERVED or token.text == "_":
            raise self.error(f"expected a particle, found {token}", token.position)
        self.take()
        self._check_known(token)
        return Equals(Name(token.text))

    def shape(self) -> Shape:
        position = self.peek().position
        label = self.new_name("a particle")
        self.take()
        parts = self.nested(lambda: self.comma_separated(label, self._part))
        has_rest = bool(parts) and isinstance(parts[-1], Rest)
        first = parts[0].label if parts and isinstance(parts[0], Shape) else None
        self.uses.append(_Use(label, len(parts) - has_rest, has_rest, True, position, first))
        return Shape(label, parts)

    def _part(self) -> Pattern | Rest:
        token, after = self.peek(), self.peek(1)
        if token.text == "..." or (token.kind == "name" and after.text == "..."):
            return self._rest()
        if token.text == "_":
            self.take()
            return Anything()
        if self.at_call() and token.text not in FUNCTIONS:
            return self.shape()
        is_new = token.kind == "name" and token.text not in self.names | self.rests | RESERVED
        if is_new and after.text in (",", ")"):
            self.take()
            self.names.add(token.text)
            return Bind(token.text)
        start = self.next
        expr = self.expression()
        for used in self.tokens[start : self.next]:
            if used.text == "chance":
                raise self.error("chance is not allowed in a pattern; use 'when'", used.position)
        return Equals(expr)

    def _rest(self) -> Rest:
        token = self.take()
        name = None
        if token.text != "...":
            name = token.text
            if name in RESERVED or name == "_":
                raise self.error(f"{name!r} cannot be used as a name", token.position)
            if name in self.names:
                raise self.error(f"{name} already stands for one value", token.position)
            self.take()
            self.rests.add(name)
        if self.peek().text != ")":
            raise self.error("'...' must come last", token.position)
        return Rest(name)

    # --- enzymes

    def program(self) -> dict[str, Rule]:
        rules: dict[str, Rule] = {}
        while self.peek().kind != "end":
            token = self.take()
            if token.text != "enzyme":
                message = (
                    f"expected consume, keep, hold, when, emit, release or enzyme, found {token}"
                )
                raise self.error(
                    message if rules else f"expected 'enzyme', found {token}", token.position
                )
            position = self.peek().position
            rule = self.rule()
            if rule.name in rules:
                raise self.error(f"enzyme {rule.name} is already defined", position)
            rules[rule.name] = rule
        self.check_uses(rules)
        return rules

    def rule(self) -> Rule:
        start = self.peek().position
        name = self.new_name("a name after 'enzyme'")
        if name == BOUND:
            raise self.error("'bound' is the label of an enzyme with what it holds", start)
        self.in_enzyme = True
        self.expect("(", "after the enzyme's name")
        params = self.comma_separated(name, lambda: self.new_name("a parameter name"))
        if len(set(params)) < len(params):
            raise self.error("two parameters have the same name", start)
        self.expect(":", "after the parameters")
        self.names, self.rests = set(params), set()

        bindings: list[Binding] = []
        while self.peek().text in (CONSUME, KEEP):
            bindings.append(self.binding())
        outcomes: list[Outcome] = []
        hold = None
        while self.peek().text in ("when", "emit", "hold", "release"):
            if self.peek().text == "hold":
                hold = self.hold(bindings, outcomes, hold)
                outcomes = []
                continue
            if outcomes and outcomes[-1].when is None:
                word = "release" if outcomes[-1].release else "emit"
                message = f"{word!r} without 'when' must be the only outcome"
                raise self.error(message, self.peek().position)
            if outcomes and self.peek().text == "emit":
                message = "put everything in one 'emit', or start another 'when'"
                raise self.error(message, self.peek().position)
            if outcomes and self.peek().text == "release":
                message = "'release' puts everything back, so it needs a 'when' of its own"
                raise self.error(message, self.peek().position)
            outcomes.append(self.outcome(hold))
        if self.peek().text in (CONSUME, KEEP):
            message = f"{self.peek()} must come before 'hold', 'when' and 'emit'"
            raise self.error(message, self.peek().position)
        self.in_enzyme = False
        idle = hold is None and all(b.kind == KEEP for b in bindings)
        if idle and not any(o.emit for o in outcomes):
            raise self.error(f"enzyme {name} never consumes or emits anything", start)
        return Rule(name, params, tuple(bindings), tuple(outcomes), hold)

    def binding(self) -> Binding:
        keyword = self.take()
        kind = CONSUME_ONE if keyword.text == CONSUME and self.accept("one") else keyword.text
        patterns = self.particles(self.particle_pattern, kind)
        if kind == CONSUME_ONE and len(patterns) < 2:
            message = "'consume one' chooses between particles, so it needs at least two"
            raise self.error(message, keyword.position)
        return Binding(kind, patterns)

    def hold(self, bindings: list[Binding], before: list[Outcome], already: Hold | None) -> Hold:
        """`hold`, given what came before it: at most a `when`, the condition for binding."""
        keyword = self.take()
        if already is not None:
            raise self.error("an enzyme has only one 'hold'", keyword.position)
        if not bindings:
            message = "there is nothing to hold; put 'consume' or 'keep' first"
            raise self.error(message, keyword.position)
        if len(before) > 1 or any(outcome.emit for outcome in before):
            message = "only one 'when', and no 'emit', can come before 'hold'"
            raise self.error(message, keyword.position)
        return Hold(before[0].when if before else None)

    def outcome(self, hold: Hold | None) -> Outcome:
        when = self.expression() if self.accept("when") else None
        if self.peek().text == "release":
            if hold is None:
                raise self.error("'release' needs a 'hold' before it", self.peek().position)
            self.take()
            return Outcome(when, (), release=True)
        emit = self.particles(self.product, "emit") if self.accept("emit") else ()
        return Outcome(when, emit)

    def product(self) -> Make | Name:
        token = self.peek()
        if self.at_call():
            return self.make()
        if token.kind != "name" or token.text in RESERVED or token.text == "_":
            raise self.error(f"expected a particle, found {token}", token.position)
        self.take()
        self._check_known(token)
        return Name(token.text)

    def particles[T](self, item: Callable[[], T], keyword: str) -> tuple[T, ...]:
        """One or more particles separated by spaces, up to the next keyword."""
        items = [item()]
        while self.peek().kind != "end" and self.peek().text not in KEYWORDS:
            if self.peek().text == ",":
                message = f"separate the particles after {keyword!r} with spaces, not commas"
                raise self.error(message, self.peek().position)
            items.append(item())
        return tuple(items)

    def check_uses(self, rules: Mapping[str, Rule]) -> None:
        for use in self.uses:
            if use.label == BOUND and use.in_pattern and rules:
                self.check_bound(use, rules)
            if use.label not in rules:
                continue
            expected = len(rules[use.label].params)
            if use.has_rest and not use.in_pattern:
                message = f"write out the parameters of enzyme {use.label} instead of using '...'"
                raise self.error(message, use.position)
            if use.count > expected or (use.count < expected and not use.has_rest):
                message = f"enzyme {use.label} has {expected} parameters, not {use.count}"
                raise self.error(message, use.position)

    def check_bound(self, use: _Use, rules: Mapping[str, Rule]) -> None:
        """Whether a `bound(...)` pattern could fit anything."""
        if use.count == 0 and not use.has_rest:
            raise self.error("bound(...) starts with an enzyme", use.position)
        if use.first is None:
            return  # any enzyme
        rule = rules.get(use.first)
        if rule is None or rule.hold is None:
            message = f"{use.first} is not an enzyme with 'hold', so it is never bound"
            raise self.error(message, use.position)
        expected = len(rule.patterns)
        if use.count - 1 > expected or (use.count - 1 < expected and not use.has_rest):
            message = f"enzyme {use.first} holds {expected} particles, not {use.count - 1}"
            raise self.error(message, use.position)


def parse_program(source: str, constants: Mapping[str, int] | None = None) -> dict[str, Rule]:
    """Parse a whole `.spc` file into rules by name, giving each `$name` its value."""
    return _Parser(source, constants or {}).program()


def parse_particle(
    source: str,
    rules: Mapping[str, Rule] | None = None,
    constants: Mapping[str, int] | None = None,
) -> Protein:
    """Parse one particle, such as `wolf($energy)`, checking any enzymes against `rules`."""
    parser = _Parser(source, constants or {})
    if not parser.at_call() or parser.peek().text in RESERVED:
        token = parser.peek()
        raise parser.error(f"expected a particle such as key(1), found {token}", token.position)
    made = parser.make()
    parser.finish()
    parser.check_uses(rules or {})
    for token in parser.tokens:
        if token.text == "chance":
            raise parser.error("chance is only allowed in an enzyme", token.position)
    rng = random.Random(0)  # unused, as `chance` is not allowed
    try:
        particle = evaluate(made, {}, rng)
    except Failed as problem:
        raise parser.error(str(problem), 0) from None
    for part in particle.walk():
        if rules is not None and part.head == BOUND and held_values(rules, part, rng) is None:
            raise parser.error(f"no enzyme with 'hold' could make {part}", 0)
    return particle


def parse_pattern(
    source: str,
    rules: Mapping[str, Rule] | None = None,
    constants: Mapping[str, int] | None = None,
) -> Pattern:
    """Parse one pattern, such as `tour(_, length, ...)`."""
    parser = _Parser(source, constants or {})
    pattern = parser.particle_pattern()
    parser.finish()
    parser.check_uses(rules or {})
    return pattern


def format_program(rules: Mapping[str, Rule]) -> str:
    """Write rules as `.spc` source. Comments and `$names` are not kept."""
    return "\n\n".join(map(str, rules.values())) + ("\n" if rules else "")
