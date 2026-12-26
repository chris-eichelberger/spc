"""The `.spc` language: source text to proteins and back. Defined in `docs/language.md`."""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import Enum

from spc.matching import REST, WILDCARDS
from spc.operators import OPERATORS, ProgramError
from spc.protein import MAX_INT, Protein

MAX_NESTING = 200

_TOKEN = re.compile(
    r"""
      (?P<space>\s+|\#[^\n]*)
    | (?P<integer>\d+(?![A-Za-z0-9_]))
    | (?P<ref>\$\d+(?![A-Za-z0-9_]))
    | (?P<param>\$[A-Za-z][A-Za-z0-9_-]*)
    | (?P<name>[A-Za-z][A-Za-z0-9_-]*|_(?![A-Za-z0-9_])|\.\.\.)
    | (?P<punct>[():])
    """,
    re.VERBOSE,
)

_REPLACED = {
    "VALUE": "write the integer itself, or 'int' in a pattern",
    "NOTYET": "write the pattern directly inside MATCH",
    "DUMMY": "use NOOP",
}


class ParseError(ValueError):
    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(f"line {line}, column {column}: {message}")
        self.line = line
        self.column = column


class _Mode(Enum):
    DATA = "a data particle"
    PATTERN = "a pattern"
    CODE = "enzyme code"


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    text: str
    position: int


class _Parser:
    def __init__(self, source: str) -> None:
        self.source = source
        self.tokens = list(self._tokenize())
        self.next = 0

    def _tokenize(self) -> Iterator[_Token]:
        position = 0
        while position < len(self.source):
            found = _TOKEN.match(self.source, position)
            if found is None:
                raise self.error(self._explain(position), position)
            if found.lastgroup != "space":
                yield _Token(found.lastgroup, found.group(), position)
            position = found.end()
        yield _Token("end", "", position)

    def _explain(self, position: int) -> str:
        character = self.source[position]
        if character == ",":
            return "unexpected ','; separate arguments with spaces"
        if character == "-":
            return "unexpected '-'; negative numbers are not supported"
        if character.isdigit():
            return "a name cannot start with a digit"
        return f"unexpected {character!r}"

    def error(self, message: str, position: int) -> ParseError:
        before = self.source[:position]
        return ParseError(message, before.count("\n") + 1, position - before.rfind("\n"))

    def peek(self) -> _Token:
        return self.tokens[self.next]

    def take(self) -> _Token:
        token = self.tokens[self.next]
        if token.kind != "end":
            self.next += 1
        return token

    def expect(self, text: str, after: str) -> None:
        token = self.take()
        if token.text != text:
            found = repr(token.text) if token.text else "end of text"
            raise self.error(f"expected {text!r} after {after}, found {found}", token.position)

    def at_end(self) -> bool:
        return self.peek().kind == "end"

    def term(self, mode: _Mode, depth: int = 0) -> Protein:
        token = self.take()
        if depth > MAX_NESTING:
            raise self.error(f"nested more than {MAX_NESTING} deep", token.position)
        match token.kind:
            case "integer":
                self._forbid_children(token)
                if int(token.text) > MAX_INT:
                    raise self.error(f"integers can be at most {MAX_INT}", token.position)
                return Protein(int(token.text))
            case "param":
                self._forbid_children(token)
                return Protein(token.text)
            case "ref":
                if mode is _Mode.DATA:
                    raise self.error(f"{token.text} is not allowed in {mode.value}", token.position)
                index = int(token.text[1:])
                if index < 1:
                    raise self.error("bound particles are numbered from $1", token.position)
                self._forbid_children(token)
                return Protein("DEREF", index)
            case "name":
                return self._named(token, mode, depth)
        found = repr(token.text) if token.text else "end of text"
        raise self.error(f"expected {mode.value}, found {found}", token.position)

    def _named(self, token: _Token, mode: _Mode, depth: int) -> Protein:
        name = token.text
        if name == "enzyme":
            raise self.error("expected a term, found the keyword 'enzyme'", token.position)
        if name in WILDCARDS:
            if mode is not _Mode.PATTERN:
                raise self.error(f"{name!r} is only allowed inside a pattern", token.position)
            if name == REST and (depth == 0 or self.peek().text != ")"):
                raise self.error("'...' must be the last child of a label", token.position)
            self._forbid_children(token)
            return Protein(name)
        if name in OPERATORS:
            return self._operator(token, mode, depth)
        if name.isupper() and sum(c.isalpha() for c in name) > 1:
            hint = _REPLACED.get(name, "names in capitals are reserved for operators")
            raise self.error(f"unknown operator {name}: {hint}", token.position)
        return Protein(name, *self._children(token, mode, depth))

    def _operator(self, token: _Token, mode: _Mode, depth: int) -> Protein:
        name = token.text
        if mode is _Mode.DATA:
            raise self.error(f"{name} is not allowed in {mode.value}", token.position)
        inner = _Mode.PATTERN if name == "MATCH" else _Mode.CODE
        children = self._children(token, inner, depth)
        try:
            OPERATORS[name].check_arity(len(children))
        except ProgramError as problem:
            raise self.error(str(problem), token.position) from None
        if name == "MATCH" and children[0].head == REST:
            raise self.error("'...' must be the last child of a label", token.position)
        if name == "EMIT" and children[0].head in ("COMPLEX", "NOOP", "BLOCK"):
            message = f"cannot EMIT a {children[0].head}; give the particle a label"
            raise self.error(message, token.position)
        return Protein(name, *children)

    def _children(self, parent: _Token, mode: _Mode, depth: int) -> list[Protein]:
        if self.peek().text != "(":
            return []
        self.take()
        children = []
        while self.peek().text != ")":
            if self.at_end():
                raise self.error(f"'(' after {parent.text} is never closed", parent.position)
            children.append(self.term(mode, depth + 1))
        self.take()
        return children

    def _forbid_children(self, token: _Token) -> None:
        if self.peek().text == "(":
            raise self.error(f"{token.text!r} cannot have children", self.peek().position)

    def only(self, mode: _Mode) -> Protein:
        term = self.term(mode)
        if not self.at_end():
            extra = self.peek()
            raise self.error(f"unexpected {extra.text!r} after {mode.value}", extra.position)
        return term

    def program(self) -> dict[str, Protein]:
        enzymes: dict[str, Protein] = {}
        while not self.at_end():
            keyword = self.take()
            if keyword.text != "enzyme":
                raise self.error(f"expected 'enzyme', found {keyword.text!r}", keyword.position)
            name = self.take()
            if name.kind != "name" or name.text in WILDCARDS or name.text == "enzyme":
                raise self.error("expected a name after 'enzyme'", name.position)
            if name.text in OPERATORS:
                raise self.error(f"{name.text} is an operator", name.position)
            if name.text in enzymes:
                raise self.error(f"enzyme {name.text} is already defined", name.position)
            self.expect(":", "the enzyme's name")
            start = self.peek()
            body = self.term(_Mode.CODE)
            if body.head not in OPERATORS:
                raise self.error("an enzyme must start with an operator", start.position)
            enzymes[name.text] = body
        return enzymes


def parse_program(source: str) -> dict[str, Protein]:
    """Parse a whole `.spc` file into enzymes by name, in file order."""
    return _Parser(source).program()


def parse_data(source: str) -> Protein:
    """Parse one data particle, such as `tour(1 1 0 1 0 0 0)`."""
    return _Parser(source).only(_Mode.DATA)


def parse_pattern(source: str) -> Protein:
    """Parse one pattern, such as `tour(int ...)`."""
    return _Parser(source).only(_Mode.PATTERN)


def substitute(protein: Protein, params: Mapping[str, int]) -> Protein:
    """Replace every `$name` with its value. Unknown names are an error."""
    if isinstance(protein.head, str) and protein.head.startswith("$"):
        name = protein.head[1:]
        if name not in params:
            raise ValueError(f"no value given for parameter ${name}")
        return Protein(params[name])
    if not protein.children:
        return protein
    return Protein(protein.head, *(substitute(c, params) for c in protein.children))


def format_program(enzymes: Mapping[str, Protein], width: int = 80) -> str:
    """Write enzymes as `.spc` source. Comments are not part of a protein, so they are lost."""
    return "\n\n".join(
        f"enzyme {name}:\n{_layout(body, 2, width)}" for name, body in enzymes.items()
    ) + ("\n" if enzymes else "")


def _layout(protein: Protein, indent: int, width: int) -> str:
    line = " " * indent + str(protein)
    if len(line) <= width or not protein.children or str(protein).startswith("$"):
        return line
    inner = "\n".join(_layout(c, indent + 2, width) for c in protein.children)
    return f"{' ' * indent}{protein.head}(\n{inner}\n{' ' * indent})"
