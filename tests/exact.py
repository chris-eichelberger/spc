"""The exact chance of everything that could happen in one place in one tick.

This follows `docs/language.md` and shares no code with either engine for matching, expressions,
choosing or balancing. So when the engines differ, it can say which is wrong. It lists every order
of turns and every choice, which is only possible for a few particles.
"""

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace

from spc.mass import SPARE, Masses
from spc.protein import MAX_INT, MIN_INT, Protein
from spc.rules import (
    BOUND,
    CONSUME,
    CONSUME_ONE,
    Anything,
    Binary,
    Bind,
    Call,
    Equals,
    Expr,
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

type Bag = tuple[tuple[Protein, int], ...]  # how many of each, in a fixed order
type Values = Mapping[str, Protein | tuple[Protein, ...]]
type Odds[T] = list[tuple[float, T]]  # what might happen, and the chance of each


@dataclass(frozen=True)
class Result:
    """A place after a tick."""

    contents: Bag
    reactions: tuple[tuple[str, int], ...]
    heat: int
    absorbed: int


@dataclass(frozen=True)
class State:
    """A place during a tick."""

    waiting: Bag  # enzymes that are free, and have not had a turn
    free: Bag  # everything else that is free
    after: Bag  # what will be there next, from what has been bound so far
    reactions: tuple[tuple[str, int], ...] = ()
    heat: int = 0


@dataclass(frozen=True)
class World:
    rules: Mapping[str, Rule]
    masses: Masses | None = None
    conserve_energy: bool = False


def bag(particles: Iterable[Protein] | Counter[Protein]) -> Bag:
    return tuple(sorted(((p, n) for p, n in Counter(particles).items() if n), key=str))


def plus(old: Bag, *particles: Protein) -> Bag:
    return bag(Counter(dict(old)) + Counter(particles))


def minus(old: Bag, *particles: Protein) -> Bag:
    left = Counter(dict(old))
    left.subtract(particles)
    assert min(left.values(), default=0) >= 0
    return bag(left)


# --- expressions: None means that it makes no sense -----------------------------------------------


def combine(parts: Sequence[Odds[Protein | None]]) -> Odds[list[Protein] | None]:
    """Every combination of independent values. Nothing after a failure matters."""
    found: Odds[list[Protein] | None] = [(1.0, [])]
    for part in parts:
        found = [
            (p * q, None if so_far is None or value is None else [*so_far, value])
            for p, so_far in found
            for q, value in part
        ]
    return found


def value_of(expr: Expr, values: Values) -> Odds[Protein | None]:
    match expr:
        case Literal(number):
            return [(1.0, Protein(number))]
        case Name(name):
            value = values[name]
            assert isinstance(value, Protein)
            return [(1.0, value)]
        case Make(label, children):
            parts: list[Odds[Protein | None]] = []
            for child in children:
                if isinstance(child, Spread):
                    several = values[child.name]
                    assert isinstance(several, tuple)
                    parts += [[(1.0, one)] for one in several]
                else:
                    parts.append(value_of(child, values))
            return [(p, None if c is None else Protein(label, *c)) for p, c in combine(parts)]
        case Binary("and" | "or" as operator, left, right):
            found: Odds[Protein | None] = []
            for p, first in value_of(left, values):
                if first is None or not isinstance(first.head, int):
                    found.append((p, None))
                elif (first.head != 0) == (operator == "or"):
                    found.append((p, Protein(int(operator == "or"))))
                else:
                    found += [(p * q, truth(second)) for q, second in value_of(right, values)]
            return found
        case Unary(operator, operand):
            return [(p, calculate(operator, [v])) for p, v in value_of(operand, values)]
        case Binary(operator, left, right):
            both = combine([value_of(left, values), value_of(right, values)])
            return [(p, None if v is None else calculate(operator, v)) for p, v in both]
        case Call("chance", arguments):
            found = []
            for p, given in combine([value_of(a, values) for a in arguments]):
                numbers = None if given is None else integers(given)
                if numbers is None or numbers[1] <= 0:
                    found.append((p, None))
                    continue
                wins = min(max(numbers[0] / numbers[1], 0.0), 1.0)
                found += [(p * wins, Protein(1)), (p * (1 - wins), Protein(0))]
            return found
        case Call(function, arguments):
            every = combine([value_of(a, values) for a in arguments])
            return [(p, None if v is None else calculate(function, v)) for p, v in every]
    raise TypeError(expr)


def truth(value: Protein | None) -> Protein | None:
    if value is None or not isinstance(value.head, int):
        return None
    return Protein(int(value.head != 0))


def integers(values: Sequence[Protein | None]) -> list[int] | None:
    found = [v.head for v in values if v is not None and isinstance(v.head, int)]
    return found if len(found) == len(values) else None


def calculate(operator: str, values: Sequence[Protein | None]) -> Protein | None:
    if operator in ("==", "!=") and None not in values:
        return Protein(int((values[0] == values[1]) == (operator == "==")))
    numbers = integers(values)
    if numbers is None:
        return None
    if len(numbers) == 1:
        [a] = numbers
        result: int | None = {"-": -a, "not": int(a == 0), "abs": abs(a)}[operator]
    else:
        result = arithmetic(operator, *numbers)
        if result is None:
            return None
    assert result is not None
    return Protein(result) if MIN_INT <= result <= MAX_INT else None


def arithmetic(operator: str, a: int, b: int) -> int | None:
    if operator == "/":
        # Without the remainder, which has the sign of a, the division is exact.
        return None if b == 0 else (a - (abs(a) % abs(b)) * (1 if a > 0 else -1)) // b
    return {
        "+": a + b,
        "-": a - b,
        "*": a * b,
        "&": a & b,
        "|": a | b,
        "<": int(a < b),
        "<=": int(a <= b),
        ">": int(a > b),
        ">=": int(a >= b),
        "min": b if b < a else a,
        "max": b if b > a else a,
    }[operator]


# --- binding -----------------------------------------------------------------------------------


def fit(pattern: Pattern, particle: Protein, values: Values) -> Values | None:
    match pattern:
        case Anything():
            return values
        case Bind(name):
            return {**values, name: particle}
        case Equals(expr):
            [(_, wanted)] = value_of(expr, values)
            return values if wanted == particle else None
        case Shape(label, parts):
            if particle.head != label:
                return None
            left = list(particle.children)
            for part in parts:
                if isinstance(part, Rest):
                    if part.name is None:
                        return values
                    known = values.get(part.name, tuple(left))
                    return {**values, part.name: known} if known == tuple(left) else None
                if not left:
                    return None
                deeper = fit(part, left.pop(0), values)
                if deeper is None:
                    return None
                values = deeper
            return None if left else values
    raise TypeError(pattern)


def bindings(
    patterns: Sequence[Pattern], free: Counter[Protein], values: Values
) -> Odds[tuple[list[Protein], Values]]:
    """Every way to bind, or nothing if there is none.

    Each pattern in turn takes a particle at random, among those that leave a way to finish.
    """
    if not patterns:
        return [(1.0, ([], values))]
    ways = []
    for particle, copies in free.items():
        if copies and (found := fit(patterns[0], particle, values)) is not None:
            rest = bindings(patterns[1:], free - Counter([particle]), found)
            if rest:
                ways.append((copies, particle, rest))
    total = sum(copies for copies, _, _ in ways)
    return [
        (copies / total * p, ([particle, *others], final))
        for copies, particle, rest in ways
        for p, (others, final) in rest
    ]


# --- turns -------------------------------------------------------------------------------------


def decide(outcomes: Sequence[Outcome], values: Values) -> Odds[Outcome | None]:
    """The first outcome that is true. None if there is none, or one makes no sense."""
    found: Odds[Outcome | None] = []
    left = 1.0
    for outcome in outcomes:
        if outcome.when is None:
            return [*found, (left, outcome)]
        true = false = 0.0
        for p, value in value_of(outcome.when, values):
            if value is not None and isinstance(value.head, int):
                true += p * (value.head != 0)
                false += p * (value.head == 0)
        found += [(left * true, outcome), (left * (1 - true - false), None)]
        left *= false
    return [*found, (left, None)]


def divide(rule: Rule, bound: Sequence[Protein]) -> Odds[tuple[list[Protein], list[Protein]]]:
    """What is consumed and what is left, for each choice that `consume one` could make."""
    found: Odds[tuple[list[Protein], list[Protein]]] = [(1.0, ([], []))]
    rest = list(bound)
    for binding in rule.bindings:
        group, rest = rest[: len(binding.patterns)], rest[len(binding.patterns) :]
        if binding.kind == CONSUME:
            found = [(p, (used + group, left)) for p, (used, left) in found]
        elif binding.kind == CONSUME_ONE:
            found = [
                (p / len(group), ([*used, one], left + group[:i] + group[i + 1 :]))
                for p, (used, left) in found
                for i, one in enumerate(group)
            ]
        else:
            found = [(p, (used, left + group)) for p, (used, left) in found]
    return found


def energy(particle: Protein) -> int:
    """Raises ValueError if a spring holds something that makes no sense."""
    if particle.head != "energy":
        return sum(map(energy, particle.children))
    if len(particle.children) != 1 or not isinstance(particle.children[0].head, int):
        raise ValueError(particle)
    if particle.children[0].head < 0:
        raise ValueError(particle)
    return particle.children[0].head


def react(
    world: World,
    state: State,
    acting: Protein,
    rule: Rule,
    bound: Sequence[Protein],
    values: Values,
) -> Odds[State | None]:
    """What the outcomes of a rule do to a place. None if the reaction fails."""
    holding = acting.head == BOUND
    outcomes = rule.outcomes or ((Outcome(None, ()),) if not holding else ())
    found: Odds[State | None] = []
    for p, outcome in decide(outcomes, values):
        if outcome is None:
            found.append((p, None))
        elif outcome.release:
            found.append((p, replace(state, after=plus(state.after, *acting.children))))
        else:
            for q, made in combine([value_of(expr, values) for expr in outcome.emit]):
                if made is None or any(particle.is_int for particle in made):
                    found.append((p * q, None))
                    continue
                for r, (used, left) in divide(rule, bound):
                    after = finish(world, state, acting, rule, used, left, made)
                    found.append((p * q * r, after))
    return found


def finish(
    world: World,
    state: State,
    acting: Protein,
    rule: Rule,
    used: list[Protein],
    left: list[Protein],
    made: list[Protein],
) -> State | None:
    enzyme = acting.children[0] if acting.head == BOUND else acting
    if acting != enzyme:
        before, now = [acting], [enzyme, *left, *made]
    elif not used and not made:
        return None
    else:
        before, now = [enzyme, *used, *left], [enzyme, *left, *made]
    heat = 0
    if world.conserve_energy:
        try:
            changed = (used, made) if acting == enzyme else (before, now)
            heat = sum(map(energy, changed[0])) - sum(map(energy, changed[1]))
        except ValueError:
            return None
        if heat < 0:
            return None
    free = state.free
    if world.masses is not None:
        needed = world.masses.total(now) - world.masses.total(before)
        if needed > dict(free).get(SPARE, 0):
            return None
        free = minus(free, *[SPARE] * needed)
        now += [SPARE] * -needed
    count = Counter(dict(state.reactions)) + Counter([rule.name])
    return replace(
        state,
        free=free,
        after=plus(state.after, *now),
        reactions=tuple(sorted(count.items())),
        heat=state.heat + heat,
    )


def turn(world: World, state: State, acting: Protein) -> Iterator[tuple[float, State]]:
    """Everything one enzyme might do. It is no longer among those waiting."""
    failed = replace(state, free=plus(state.free, acting))
    holding = acting.head == BOUND
    enzyme = acting.children[0] if holding else acting
    rule = world.rules[str(enzyme.head)]
    values: Values = dict(zip(rule.params, enzyme.children, strict=True))
    if holding:
        bound = acting.children[1:]
        [(_, (_, values))] = bindings_of(rule.patterns, bound, values)
        for p, after in react(world, state, acting, rule, bound, values):
            yield p, after or failed
        return
    everything = Counter(dict(state.waiting)) + Counter(dict(state.free))
    ways = bindings(rule.patterns, everything, values)
    if not ways:
        yield 1.0, failed
    for p, (found, known) in ways:
        for q, less in take(state, found):
            if rule.hold is None:
                for r, after in react(world, less, acting, rule, found, known):
                    yield p * q * r, after or failed
                continue
            together = Protein(BOUND, acting, *found)
            for r, chosen in decide([Outcome(rule.hold.when, ())], known):
                bound_after = replace(less, after=plus(less.after, together))
                yield p * q * r, bound_after if chosen is not None else failed


def bindings_of(
    patterns: Sequence[Pattern], bound: Sequence[Protein], values: Values
) -> Odds[tuple[list[Protein], Values]]:
    for pattern, particle in zip(patterns, bound, strict=True):
        found = fit(pattern, particle, values)
        assert found is not None
        values = found
    return [(1.0, (list(bound), values))]


def take(state: State, found: Sequence[Protein]) -> Odds[State]:
    """Bind these. Of equal enzymes, some may have had their turn, and any may be the one."""
    ways: Odds[State] = [(1.0, state)]
    for particle in found:
        further: Odds[State] = []
        for p, now in ways:
            waiting = dict(now.waiting).get(particle, 0)
            free = dict(now.free).get(particle, 0)
            if waiting:
                less = replace(now, waiting=minus(now.waiting, particle))
                further.append((p * waiting / (waiting + free), less))
            if free:
                less = replace(now, free=minus(now.free, particle))
                further.append((p * free / (waiting + free), less))
        ways = further
    return ways


def tick(
    world: World, particles: Sequence[Protein], light: Mapping[int, float] | None = None
) -> dict[Result, float]:
    """The chance of each result. `light` gives the chance of each number of packets."""
    enzymes = [p for p in particles if p.head == BOUND or p.head in world.rules]
    others = [p for p in particles if not (p.head == BOUND or p.head in world.rules)]
    states = {State(bag(enzymes), bag(others), ()): 1.0}
    results: dict[Result, float] = {}
    while states:
        later: dict[State, float] = {}
        for state, p in states.items():
            total = sum(n for _, n in state.waiting)
            if not total:
                for packets, q in (light or {0: 1.0}).items():
                    result = shine(state, packets)
                    results[result] = results.get(result, 0.0) + p * q
                continue
            for acting, n in state.waiting:  # any of them is equally likely to be next
                less = replace(state, waiting=minus(state.waiting, acting))
                for q, after in turn(world, less, acting):
                    if q:
                        later[after] = later.get(after, 0.0) + p * q * n / total
        states = later
    return results


def ticks(world: World, particles: Sequence[Protein], number: int) -> dict[Bag, float]:
    """The chance of each result after several ticks, with nothing moving and no light."""
    chances = {bag(particles): 1.0}
    for _ in range(number):
        later: dict[Bag, float] = {}
        for contents, p in chances.items():
            for result, q in tick(world, list(Counter(dict(contents)).elements())).items():
                later[result.contents] = later.get(result.contents, 0.0) + p * q
        chances = later
    return chances


def shine(state: State, packets: int) -> Result:
    slack, wound = Protein("energy", 0), Protein("energy", 1)
    n = min(packets, dict(state.free).get(slack, 0))
    free = plus(minus(state.free, *[slack] * n), *[wound] * n)
    contents = plus(state.after, *Counter(dict(free)).elements())
    return Result(contents, state.reactions, state.heat, n)
