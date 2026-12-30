"""Both engines against the exact chances, and so against each other.

Neither engine is taken to be right. `exact.py` works out what `docs/language.md` says should
happen, for a few particles, and shares no code with either for choosing or matching.
"""

import itertools
import random
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import exact
import pytest
from against_exact import Case, contents, disagreement, excess, make

import spc.fast
from spc.engine import Compartment, Engine, LimitReached, Limits
from spc.fast import FastCompartment
from spc.language import parse_particle, parse_program
from spc.protein import Protein
from spc.reactions import Place, Values
from spc.rules import Pattern, Shape
from spc.space import Chances, Channel, Connected, Layout, Membrane, Mixed
from spc.storage import ExactCounts

ENGINES = ("fast", "reference")
PLACES = 4000
FAR = 4.5  # standard deviations; chance alone goes past this about once in 150,000 measurements

CASES = {
    "scarce": Case(
        "enzyme eat(): consume A(x) emit B(x)", {"eat()": 2, "A(0)": 2, "A(1)": 1, "C()": 2}
    ),
    "picky": Case(
        "enzyme pick(): consume A(x) when x == 1 emit B()",
        {"pick()": 3, "A(0)": 3, "A(1)": 1, "C()": 3},
    ),
    "chances": Case(
        """enzyme try():
        consume A(x) when chance(1, 3) emit B(x) when chance(x, 2) emit C() when x == 0 emit D()""",
        {"try()": 3, "A(0)": 1, "A(1)": 2, "A(2)": 1},
    ),
    "chances on a condition": Case(
        """enzyme try(): consume A(x)
        when x == 1 and chance(1, 3) emit B(x) when x and chance(x, 4) emit C()""",
        {"try()": 3, "A(0)": 1, "A(1)": 2, "A(2)": 1},
    ),
    "going back": Case(
        "enzyme join(): consume A(x) B(x, y) A(y) emit C(x, y)",
        {"join()": 2, "A(0)": 1, "A(1)": 2, "A(2)": 1, "B(0, 1)": 1, "B(1, 1)": 1, "B(2, 0)": 1},
    ),
    "one of several": Case(
        "enzyme pick(): consume one A(x) A(y) keep B(z) emit C(x + y + z)",
        {"pick()": 2, "A(0)": 2, "A(1)": 2, "B(0)": 1, "B(1)": 1},
    ),
    "one while holding": Case(
        """enzyme grip(): consume one A(x) A(y) keep B() when chance(1, 2) hold
        when chance(1, 2) emit C(x, y) when chance(1, 3) release""",
        {"bound(grip(), A(0), A(1), B())": 2, "grip()": 1, "A(0)": 1, "A(2)": 1, "B()": 1},
    ),
    "inhibitor": Case(
        """enzyme convert(): consume S() when chance(1, 2) hold when chance(1, 2) emit P()
        enzyme block(): consume convert() hold when chance(1, 2) release
        enzyme spoil(): consume bound(convert(), _) emit J()""",
        {"convert()": 2, "S()": 2, "block()": 1, "spoil()": 1, "bound(convert(), S())": 1},
    ),
    "enzymes eating enzymes": Case(
        "enzyme eat(k): consume eat(j) when chance(j + 1, 4) emit A(k, j)",
        {"eat(0)": 2, "eat(1)": 2, "eat(2)": 1},
    ),
    "names in another order": Case(
        """enzyme first(a, b): consume A(a) emit B(b)
        enzyme second(b, a): consume A(a) emit C(b)""",
        {"first(0, 1)": 1, "second(0, 1)": 1, "A(0)": 1, "A(1)": 1},
    ),
    "whole particles": Case(
        "enzyme react(a, b, c): consume a b emit c",
        {"react(A(1), A(1), B())": 1, "react(A(1), C(), A(1))": 1, "A(1)": 3, "C()": 1},
    ),
    "remaining values": Case(
        "enzyme rest(): consume A(x, rest...) B(rest...) emit C(rest..., x)",
        {"rest()": 2, "A(1, 2, 3)": 1, "A(5)": 1, "B(2, 3)": 1, "B()": 1, "B(4)": 1},
    ),
    "making no sense": Case(
        """enzyme divide(): consume A(x) when 6 / x > 2 emit B(6 / x) when chance(1, x - 5) emit C()
        enzyme grow(): consume A(x) emit A(x * 9223372036854775807)""",
        {"divide()": 2, "grow()": 1, "A(0)": 1, "A(2)": 1, "A(3)": 1, "A(7)": 1},
    ),
    "mass": Case(
        """enzyme grow(): consume A(x) when chance(3, 4) emit B(x, x, x)
        enzyme shrink(): consume B(x, _, _) emit A(x)
        enzyme use(): consume spare() emit C()""",
        {"grow()": 2, "shrink()": 1, "use()": 1, "A(1)": 2, "B(0, 0, 0)": 1, "spare()": 3},
        conserve_mass=True,
    ),
    "energy": Case(
        """enzyme charge(): consume A(energy(e)) energy(1) when chance(1, 2)
        emit A(energy(e + 1)) energy(0) when 1 emit A(energy(e)) energy(0)
        enzyme steal(): keep energy(0) consume A(energy(e)) emit A(energy(e + 1))
        enzyme spend(): consume A(energy(e)) emit A(energy(e - 1))""",
        {
            "charge()": 2,
            "steal()": 1,
            "spend()": 1,
            "A(energy(0))": 2,
            "A(energy(2))": 1,
            "energy(1)": 2,
            "energy(0)": 1,
        },
        conserve_energy=True,
    ),
    "light": Case(
        "enzyme sit(): consume energy(0) hold when chance(1, 2) release",
        {"sit()": 1, "bound(sit(), energy(0))": 1, "energy(0)": 3, "energy(1)": 1},
        conserve_energy=True,
        light=2,
    ),
}


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("name", CASES)
def test_a_tick_has_the_exact_chances(name: str, engine: str) -> None:
    found = disagreement(engine, CASES[name], PLACES, seed=1)
    assert max(found.values()) < FAR, found


# --- programs nobody chose -----------------------------------------------------------------------


class Writer:
    """Writes random programs. They do nothing sensible, but use every part of the language."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.enzymes = [
            (f"e{i}", self.rng.choice(["", "", "k", "k, m", "m, k"]))
            for i in range(self.rng.randint(1, 3))
        ]
        self.holders: list[str] = []

    def call(self, value: Callable[[], str]) -> str:
        """An enzyme, with these for its parameters."""
        name, params = self.rng.choice(self.enzymes)
        return f"{name}({', '.join(value() for _ in params.split())})"

    def number(self, names: Sequence[str], depth: int = 0) -> str:
        if depth == 2 or self.rng.random() < 0.45:
            return self.rng.choice([*names, *names, "0", "1", "2"])
        a, b = self.number(names, depth + 1), self.number(names, depth + 1)
        operator = self.rng.choice(["+", "-", "*", "/", "&", "|", "min", "max"])
        return f"{operator}({a}, {b})" if operator.isalpha() else f"({a} {operator} {b})"

    def condition(self, names: Sequence[str], depth: int = 0) -> str:
        number, deeper = partial(self.number, names), partial(self.condition, names, 1)
        kind = self.rng.random()
        if kind < 0.35:
            return f"chance({self.rng.randint(0, 4)}, 4)"
        if kind < 0.45:
            return f"chance({number()}, {number()})"
        if kind < 0.8 or depth:
            comparison = self.rng.choice(["==", "!=", "<", "<=", ">", ">="])
            return f"{number()} {comparison} {number()}"
        if kind < 0.9:
            return f"not ({deeper()})"
        return f"({deeper()}) {self.rng.choice(['and', 'or'])} ({deeper()})"

    def pattern(self, names: list[str], new: Iterator[str]) -> str:
        def part() -> str:
            kind = self.rng.random()
            if kind < 0.5:
                names.append(next(new))
                return names[-1]
            return "_" if kind < 0.6 else self.number(names)

        choices = [f"A({part()})"] * 4 + [f"B({part()}, {part()})"] * 2
        choices += ["B(_, ...)", "C()", "spare()", self.call(lambda: "_")]
        choices += [f"bound({holder}, ...)" for holder in self.holders]
        return self.rng.choice(choices)

    def emitted(self, names: Sequence[str]) -> str:
        number = partial(self.number, names)
        choices = [f"A({number()})", f"B({number()}, {number()})", "C()", self.call(number)]
        return " ".join(self.rng.choices(choices, k=self.rng.randint(1, 2)))

    def rule(self, name: str, params: str) -> str:
        rng = self.rng
        names, new = params.replace(",", "").split(), (f"n{i}" for i in itertools.count())
        lines = [f"enzyme {name}({params}):"]
        for kind in rng.choices(["consume", "keep", "consume one"], [2, 1, 1], k=rng.randint(1, 2)):
            copies = 2 if kind == "consume one" else rng.randint(1, 2)
            lines.append(" ".join([kind, *(self.pattern(names, new) for _ in range(copies))]))
        holds = rng.random() < 0.3
        if holds:
            lines += [f"when {self.condition(names)}", "hold"]
            self.holders.append(self.of(name, params))
        for _ in range(rng.randint(1, 3)):
            lines.append(f"when {self.condition(names)}")
            lines.append(
                "release" if holds and rng.random() < 0.3 else f"emit {self.emitted(names)}"
            )
        return "\n  ".join(lines) + "\n"

    @staticmethod
    def of(name: str, params: str) -> str:
        return f"{name}({', '.join('_' for _ in params.split())})"

    def case(self) -> Case:
        rng = self.rng
        self.holders.clear()
        source = "".join(self.rule(*enzyme) for enzyme in self.enzymes)
        small = partial(rng.choice, "0012")
        start = [self.call(small) for _ in range(rng.randint(1, 4))]
        data = [f"A({small()})", f"A({small()})", f"B({small()}, {small()})", "C()", "spare()"]
        start += rng.choices(data, k=rng.randint(2, 5))
        conserve_mass = rng.random() < 0.35
        if conserve_mass:
            start += ["spare()"] * rng.randint(0, 5)
        return Case(source, Counter(start), conserve_mass)


def written(seed: int) -> Case:
    """A random case where something happens, but not too much to list.

    Half of them start from what an earlier tick could have led to, so some enzymes are bound.
    """
    writer = Writer(seed)
    while True:
        case = writer.case()
        try:
            results = case.expected(1)
        except ValueError:  # not a proper program, such as one that writes `rest` twice
            continue
        if writer.rng.random() < 0.5:
            later = writer.rng.choice(sorted(results, key=str)).contents
            if sum(n for _, n in later) > 10:
                continue
            case = Case(case.source, {str(p): n for p, n in later}, case.conserve_mass)
            results = case.expected(1)
        if 2 <= len(results) <= 200:
            return case


def random_program(seed: int) -> list[tuple[int, str, str, float]]:
    """The measurements of a random case that are too far from the exact chances."""
    case = written(seed)
    return [
        (seed, engine, what, off)
        for engine in ENGINES
        for what, off in disagreement(engine, case, 1500, seed).items()
        if off > FAR
    ]


def test_random_programs_have_the_exact_chances() -> None:
    with ProcessPoolExecutor(12) as pool:
        found = [bad for some in pool.map(random_program, range(300)) for bad in some]
    assert not found


@pytest.mark.parametrize("engine", [*ENGINES, "forgetful"])
@pytest.mark.parametrize("name", ["chances", "one while holding", "inhibitor", "mass"])
def test_several_ticks_have_the_exact_chances(
    name: str, engine: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The fast engine remembers results, and now and then forgets them all."""
    if engine == "forgetful":
        monkeypatch.setattr(spc.fast, "REMEMBERED", 0)
        engine = "fast"
    case = CASES[name]
    made = make(engine, case, PLACES, seed=2)
    for _ in range(4):
        made.advance()
    chances = exact.ticks(case.world, case.particles(), 4)
    assert excess(Counter(contents(made, PLACES)), chances) < FAR


# --- would a mistake be noticed? -----------------------------------------------------------------


def test_the_bias_that_the_engine_once_had_would_be_noticed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Going round from a random start favours what follows a gap, so failures are repeated."""

    def biased(place: Place, pattern: Pattern, _: Values, rng: random.Random) -> Iterator[int]:
        assert isinstance(pattern, Shape)
        free = sorted(p for some in place._free[pattern.label].values() for p in some)
        start = rng.random() * len(place.particles)
        yield from [p for p in free if p >= start] + [p for p in free if p < start]

    monkeypatch.setattr(Place, "_candidates", biased)
    found = disagreement("reference", CASES["picky"], PLACES, seed=1)
    assert found["contents"] > FAR


def test_counting_kinds_instead_of_particles_would_be_noticed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without guesses, and with every kind waiting equally long."""
    monkeypatch.setattr(spc.fast, "GUESSES", 0)
    assert disagreement("fast", CASES["scarce"], PLACES, seed=1)["contents"] < FAR
    monkeypatch.setattr(spc.fast, "natural_log", lambda _: -1.0)
    assert disagreement("fast", CASES["scarce"], PLACES, seed=1)["contents"] > FAR


# --- movement ------------------------------------------------------------------------------------

CELL, NUCLEUS = frozenset(range(7, 20)), frozenset({7, 8, 13})
CHANNELS = {"bound(gate(), key())": 0.3, "pore()": 0.15}  # the chance of passing each kind
PLACED = {"bound(gate(), key())": {2: 2, 7: 1, 6: 1}, "pore()": {2: 1, 8: 3}, "gate()": {2: 4}}


def sheet() -> Connected:
    """A cell in a sheet, with a nucleus. In one connection, both of their membranes are crossed."""
    membranes = [
        Membrane(
            CELL,
            Chances(0, {"sodium": 100}),
            [
                Channel(partial(is_like, text), Chances(0, {"sodium": round(1000 * chance)}))
                for text, chance in CHANNELS.items()
            ],
        ),
        Membrane(NUCLEUS, Chances(0, {"sodium": 400})),
    ]
    return Connected(Layout(5, 4), Chances(0, {"sodium": 150}), ExactCounts, membranes)


def is_like(text: str, particle: Protein) -> bool:
    return str(particle) == text


def crossing(here: int, there: int) -> float:
    """The chance that sodium gets through whatever lies between two places, from the guide."""
    chance = 1.0
    if (here in CELL) != (there in CELL):
        blocked = 1 - 0.1
        for text, through in CHANNELS.items():
            blocked *= (1 - through) ** (PLACED[text].get(here, 0) + PLACED[text].get(there, 0))
        chance *= 1 - blocked
    if (here in NUCLEUS) != (there in NUCLEUS):
        chance *= 0.4
    return chance


@pytest.mark.parametrize("engine", ENGINES)
@pytest.mark.parametrize("start", [1, 2, 6, 7, 8, 13, 19])
def test_particles_move_and_cross_with_the_exact_chances(engine: str, start: int) -> None:
    space = sheet()
    rules = parse_program("enzyme gate(): consume key() hold")
    made: Engine = (
        FastCompartment(rules, space, seed=start)
        if engine == "fast"
        else Compartment(rules, space, random.Random(start))
    )
    for text, where in PLACED.items():
        for place, copies in where.items():
            made.add(parse_particle(text, rules), copies, among=[place])
    sodium = Protein("sodium")
    made.add(sodium, 20_000, among=[start])
    made.advance()
    near = {there: 0.15 * crossing(start, there) for there in space.layout.neighbours(start)}
    chances = {place_bag(place): chance for place, chance in near.items()}
    chances[place_bag(start)] = 1 - sum(near.values())
    found = {place_bag(place): n for place, n in enumerate(made.by_place(sodium.__eq__)) if n}
    assert excess(found, chances) < FAR


def place_bag(place: int) -> exact.Bag:
    return exact.bag([Protein(place)])


@pytest.mark.parametrize("engine", ENGINES)
def test_each_enzyme_has_its_own_tries(engine: str) -> None:
    """One that gives up says nothing about the next, which may be luckier.

    Each of 3 looks at one particle, and 1 in 4 fits. All fail with a chance of (3/4)^3.
    """
    case = Case(
        "enzyme pick(): consume A(1) emit B()",
        {"pick()": 3, "A(0)": 1, "A(1)": 1, "A(2)": 1, "A(3)": 1},
        tries=1,
    )
    reactions = make(engine, case, PLACES, seed=1).advance()["pick"]
    chance = 1 - 0.75**3
    assert abs(reactions - PLACES * chance) < FAR * (PLACES * chance * (1 - chance)) ** 0.5


# --- limits --------------------------------------------------------------------------------------


@pytest.mark.parametrize("limits", [Limits(particles=5), Limits(size=6)])
def test_both_stop_at_the_same_limits(limits: Limits) -> None:
    rules = parse_program("enzyme grow(): consume A(rest...) emit A(1, rest...) C()")
    space = Mixed(ExactCounts(), 1)
    stopped = []
    for made in (
        FastCompartment(rules, space, 0, limits),
        Compartment(rules, Mixed(ExactCounts(), 1), random.Random(0), limits),
    ):
        made.add(parse_particle("A()"))
        made.add(parse_particle("grow()", rules))
        totals: list[int] = []
        with pytest.raises(LimitReached) as reason:
            totals.extend(made.store.total for _ in iter(made.advance, None))
        stopped.append((totals, str(reason.value), made.store.total))
    assert stopped[0] == stopped[1]
