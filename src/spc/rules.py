"""The parts of an enzyme's rule. `str()` of any part is its `.spc` source."""

from dataclasses import dataclass

# How tightly each operator binds; all group to the left, except comparisons, which don't chain.
COMPARISONS = ("==", "!=", "<", "<=", ">", ">=")
LEVELS = (("or",), ("and",), ("not",), COMPARISONS, ("|",), ("&",), ("+", "-"), ("*", "/"))
PRECEDENCE = {op: level for level, ops in enumerate(LEVELS) for op in ops}
NEGATION = len(LEVELS)
ATOM = NEGATION + 1

# Built-in functions and how many arguments they take.
FUNCTIONS = {"abs": 1, "chance": 2, "max": 2, "min": 2}


# --- expressions: compute a value ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Literal:
    value: int

    def __str__(self) -> str:
        return str(self.value)


@dataclass(frozen=True, slots=True)
class Name:
    """A parameter, or a name given a value by a pattern."""

    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class Spread:
    """`rest...`: several children at once, inside a `Make`."""

    name: str

    def __str__(self) -> str:
        return f"{self.name}..."


@dataclass(frozen=True, slots=True)
class Make:
    """Builds a particle."""

    label: str
    children: tuple[Expr | Spread, ...]

    def __str__(self) -> str:
        return _call(self.label, self.children)


@dataclass(frozen=True, slots=True)
class Call:
    """A built-in function."""

    function: str
    arguments: tuple[Expr, ...]

    def __str__(self) -> str:
        return _call(self.function, self.arguments)


@dataclass(frozen=True, slots=True)
class Unary:
    """`not x` or `-x`."""

    operator: str
    operand: Expr

    def __str__(self) -> str:
        space = " " if self.operator == "not" else ""
        return f"{self.operator}{space}{_wrap(self.operand, _precedence(self))}"


@dataclass(frozen=True, slots=True)
class Binary:
    operator: str
    left: Expr
    right: Expr

    def __str__(self) -> str:
        level = PRECEDENCE[self.operator]
        left = _wrap(self.left, level + (self.operator in COMPARISONS))
        return f"{left} {self.operator} {_wrap(self.right, level + 1)}"


type Expr = Literal | Name | Make | Call | Unary | Binary


def _call(label: str, parts: tuple[object, ...]) -> str:
    return f"{label}({', '.join(map(str, parts))})"


def _precedence(expr: Expr) -> int:
    match expr:
        case Binary(op, _, _):
            return PRECEDENCE[op]
        case Unary(op, _):
            return PRECEDENCE["not"] if op == "not" else NEGATION
    return ATOM


def _wrap(expr: Expr, least: int) -> str:
    return str(expr) if _precedence(expr) >= least else f"({expr})"


# --- patterns: fit a particle, and name its parts ---------------------------------------------


@dataclass(frozen=True, slots=True)
class Anything:
    """`_`"""

    def __str__(self) -> str:
        return "_"


@dataclass(frozen=True, slots=True)
class Bind:
    """A name seen for the first time: fits anything, and gives the name that value."""

    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class Equals:
    """Fits exactly the value of an expression."""

    expr: Expr

    def __str__(self) -> str:
        return str(self.expr)


@dataclass(frozen=True, slots=True)
class Rest:
    """`...` or `name...`: fits all remaining children, including none."""

    name: str | None = None

    def __str__(self) -> str:
        return f"{self.name or ''}..."


@dataclass(frozen=True, slots=True)
class Shape:
    """Fits a labelled particle whose children fit."""

    label: str
    children: tuple[Pattern | Rest, ...]

    def __str__(self) -> str:
        return _call(self.label, self.children)


type Pattern = Anything | Bind | Equals | Shape


# --- rules ------------------------------------------------------------------------------------

CONSUME = "consume"
CONSUME_ONE = "consume one"
KEEP = "keep"

# The label of an enzyme together with what it holds: `bound(enzyme(), A(1), B(2))`.
BOUND = "bound"


@dataclass(frozen=True, slots=True)
class Binding:
    """One `consume`, `consume one` or `keep` line."""

    kind: str
    patterns: tuple[Pattern, ...]


@dataclass(frozen=True, slots=True)
class Hold:
    """The enzyme stays bound to its particles until an outcome happens."""

    when: Expr | None  # the condition for binding them at all


@dataclass(frozen=True, slots=True)
class Outcome:
    """A `when` and its `emit` or `release`; either may be missing."""

    when: Expr | None
    emit: tuple[Make | Name, ...]
    release: bool = False  # let everything go unchanged


@dataclass(frozen=True, slots=True)
class Rule:
    """What every enzyme with this name does. Each enzyme particle supplies the parameters."""

    name: str
    params: tuple[str, ...]
    bindings: tuple[Binding, ...]
    outcomes: tuple[Outcome, ...]
    hold: Hold | None = None

    @property
    def patterns(self) -> tuple[Pattern, ...]:
        return tuple(p for binding in self.bindings for p in binding.patterns)

    def __str__(self) -> str:
        lines = [(b.kind, "  ".join(map(str, b.patterns))) for b in self.bindings]
        if self.hold is not None:
            if self.hold.when is not None:
                lines.append(("when", str(self.hold.when)))
            lines.append(("hold", ""))
        for outcome in self.outcomes:
            if outcome.when is not None:
                lines.append(("when", str(outcome.when)))
            if outcome.emit:
                lines.append(("emit", "  ".join(map(str, outcome.emit))))
            if outcome.release:
                lines.append(("release", ""))
        width = max((len(keyword) for keyword, _ in lines), default=0) + 2
        body = "\n".join(f"  {keyword:<{width}}{text}".rstrip() for keyword, text in lines)
        return f"enzyme {self.name}({', '.join(self.params)}):\n{body}"
