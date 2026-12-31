"""The fast engine: the same behaviour as `Compartment`, with particles kept in NumPy arrays.

Every kind of particle gets a number, and two arrays hold the kind and the place of each particle.
In a tick:

  1. Everything moves, all at once.
  2. Enzymes that could not react are passed over, all at once: those whose place lacks something
     they need, and those that fail a `when` made only of chances, which can be drawn in advance.
  3. The rest take turns, one by one. What a reaction makes is worked out by the same code as in
     `Compartment` the first time, then remembered.

`Compartment` is the readable reference. `tests/test_agreement.py` compares the two.

A volume with too many particles to hold can be sampled. Whenever more than `sample` are present, a
random share of them is kept, and the same share of the places. Particles are as crowded as before,
so they meet as often, and the rest of the volume is assumed to do the same as the kept part.
"""

import random
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from math import log as natural_log

import numpy as np
from numpy.typing import NDArray

from spc.energy import SLACK, WOUND, total_energy
from spc.engine import LimitReached, Limits, complaint, crowded
from spc.mass import SPARE, Masses
from spc.protein import Protein
from spc.reactions import (
    Failed,
    Values,
    emit,
    evaluate,
    held_values,
    integer,
    match_pattern,
    rule_of,
)
from spc.rules import (
    BOUND,
    CONSUME,
    CONSUME_ONE,
    Binary,
    Call,
    Equals,
    Expr,
    Outcome,
    Pattern,
    Rest,
    Rule,
    Shape,
)
from spc.space import Connected, Space

type Whole = NDArray[np.int64]
type Real = NDArray[np.float64]
type Flags = NDArray[np.bool_]
type Chain = tuple[int, ...]  # the kinds of an enzyme and of what it has bound, in order

GUESSES = 6  # at a particle that is free, before listing them all
REMEMBERED = 500_000  # results, before starting afresh

BIND = -1  # instead of the number of an outcome


@dataclass(frozen=True, slots=True)
class Options:
    """What a reaction might do, as chances that add up as they go."""

    chances: tuple[float, ...]
    outcomes: tuple[int, ...]

    @property
    def total(self) -> float:
        """The chance of doing anything."""
        return self.chances[-1] if self.chances else 0.0


@dataclass(frozen=True, slots=True)
class Made:
    """The changes that a reaction makes, besides using up what it consumes."""

    kinds: tuple[int, ...]
    spares: int  # needed, or given off if negative
    heat: int
    is_reaction: bool  # not just binding or letting go


@dataclass(frozen=True, slots=True)
class Enzyme:
    """What is known about one kind of enzyme before it looks for anything."""

    protein: Protein
    rule: Rule
    values: Values
    holding: bool  # it is an enzyme together with what it holds
    patterns: tuple[Pattern, ...]
    options: Options | None  # if they don't depend on what it binds
    needs: tuple[tuple[Fitting, int], ...]  # what its place must have, and how many

    @property
    def ready(self) -> float:
        """The chance that it can act, if it finds what it needs."""
        return 1.0 if self.options is None else self.options.total


class Column[T: (int, float, bool)]:
    """One value for each kind of particle, also as an array."""

    def __init__(self) -> None:
        self.values: list[T] = []
        self._array: NDArray[np.generic] = np.array([])

    def __getitem__(self, kind: int) -> T:
        return self.values[kind]

    def append(self, value: T) -> None:
        self.values.append(value)

    def whole(self) -> Whole:
        return self._as(np.int64)

    def real(self) -> Real:
        return self._as(np.float64)

    def flags(self) -> Flags:
        return self._as(np.bool_)

    def _as[N: np.generic](self, kind: type[N]) -> NDArray[N]:
        if len(self._array) != len(self.values) or self._array.dtype != kind:
            self._array = np.array(self.values, dtype=kind)
        return self._array  # type: ignore[return-value]


@dataclass
class Fitting:
    """The kinds that a pattern might fit, as far as can be told before binding anything."""

    pattern: Pattern
    values: Values
    fits: Column[bool] = field(default_factory=Column)

    def update(self, proteins: Sequence[Protein], rng: random.Random) -> Flags:
        for protein in proteins[len(self.fits.values) :]:
            try:
                fits = match_pattern(self.pattern, protein, self.values, rng) is not None
            except KeyError:  # it depends on what the other patterns find
                fits = True
            self.fits.append(fits)
        return self.fits.flags()


def odds(when: Expr | None, values: Values, rng: random.Random) -> float | None:
    """The chance that a condition holds, or None if that can't be told in advance."""
    if when is None:
        return 1.0
    match when:
        case Call("chance", (part, whole)) if not has_chance(part) and not has_chance(whole):
            wins, tries = integer(part, values, rng), integer(whole, values, rng)
            if tries <= 0:
                raise Failed(f"chance out of {tries}")
            return min(max(wins / tries, 0.0), 1.0)
        case Binary("and", left, right) if not has_chance(left):
            return odds(right, values, rng) if integer(left, values, rng) else 0.0
    return None if has_chance(when) else float(integer(when, values, rng) != 0)


def has_chance(expr: object) -> bool:
    return "chance(" in str(expr)  # a label can't have this name


class FastCompartment:
    """A fixed volume of places. The same seed always gives the same results."""

    def __init__(
        self,
        rules: Mapping[str, Rule],
        space: Space,
        seed: int | None = None,
        limits: Limits | None = None,
        masses: Masses | None = None,
        *,
        conserve_energy: bool = False,
        light: int = 0,
        sample: int | None = None,
    ) -> None:
        """`space` says how places are arranged. Its stores are not used.

        `sample` is the most particles to keep. What is measured is then an estimate for them all.
        """
        if sample is not None and isinstance(space, Connected):
            raise ValueError("only a well-mixed volume can be sampled")
        self.rules = rules
        self.limits = limits or Limits()
        self.masses = masses
        self.conserve_energy = conserve_energy
        self.light = light
        self.absorbed = 0
        self.heat = 0
        self.cut_short: Counter[str] = Counter()
        self.sample = sample
        self.all_places = space.places
        self.places = space.places  # those that are kept
        self._rng = random.Random(seed)
        self._numbers = np.random.default_rng(seed)
        self._kind: Whole = np.zeros(0, dtype=np.int64)
        self._place: Whole = np.zeros(0, dtype=np.int64)
        self._space = space if isinstance(space, Connected) else None
        self._neighbours: Whole = np.zeros((0, 0), dtype=np.int64)
        self._inside: list[Flags] = []
        if self._space is not None:
            around = self._space.neighbours
            # The last column, and any gaps before it, mean staying put.
            most = max(map(len, around)) + 1
            self._neighbours = np.array(
                [[*near, *[place] * (most - len(near))] for place, near in enumerate(around)]
            )
            for membrane in self._space.membranes:
                inside = np.zeros(self.places, dtype=np.bool_)
                inside[list(membrane.inside)] = True
                self._inside.append(inside)
        self._sought: set[str] | None = set()  # labels that rules look for, or None for all
        for rule in rules.values():
            for pattern in rule.patterns:
                if not isinstance(pattern, Shape):
                    self._sought = None  # a name can stand for anything
                elif self._sought is not None:
                    self._sought.add(pattern.label)
        self._learn_afresh([])

    # --- what is present ---------------------------------------------------------------------

    @property
    def total(self) -> int:
        """How many particles are kept."""
        return len(self._kind)

    @property
    def scale(self) -> float:
        """How many particles each one stands for."""
        return self.all_places / self.places

    def estimate(self, amount: int) -> int:
        """What an amount in the places that are kept comes to in them all."""
        return (2 * amount * self.all_places + self.places) // (2 * self.places)

    @property
    def store(self) -> Present:
        return Present(self)

    def within(self, places: Sequence[int]) -> Present:
        return Present(self, places)

    def add(self, particle: Protein, copies: int = 1, among: Sequence[int] | None = None) -> None:
        """Put each copy in one of these places at random, or in any place."""
        if problem := complaint(particle, self.limits):
            raise LimitReached(problem)
        if self.sample is not None:
            expected = self.total + copies * self.places / self.all_places
            if expected > self.sample:
                self._thin(expected)
            copies = self._share(copies, self.places, self.all_places)
        if self.total + copies > self.limits.particles:
            raise LimitReached(crowded(particle, self.limits))
        chosen: Whole = self._numbers.integers(
            self.places if among is None else len(among), size=copies
        )
        if among is not None:
            chosen = np.array(among, dtype=np.int64)[chosen]
        kinds = np.full(copies, self._number(particle), dtype=np.int64)
        self._kind = np.concatenate([self._kind, kinds])
        self._place = np.concatenate([self._place, chosen])

    def by_place(self, fits: Callable[[Protein], bool]) -> list[int]:
        """How many particles pass a test, in each place."""
        chosen = np.array([fits(protein) for protein in self._proteins], dtype=np.bool_)
        found = self._place[chosen[self._kind]]
        return list(np.bincount(found, minlength=self.places).tolist())

    def counts(self, places: Sequence[int] | None = None) -> dict[Protein, int]:
        kinds = self._kind
        if places is not None:
            chosen = np.zeros(self.places, dtype=np.bool_)
            chosen[list(places)] = True
            kinds = kinds[chosen[self._place]]
        found = np.bincount(kinds, minlength=len(self._proteins)).tolist()
        return {p: n for p, n in zip(self._proteins, found, strict=True) if n}

    # --- sampling ------------------------------------------------------------------------------

    def _share(self, amount: int, part: int, whole: int) -> int:
        """This share of an amount, rounded up or down at random so that it is right on average."""
        share, left = divmod(amount * part, whole)
        return share + (left > 0 and self._rng.randrange(whole) < left)

    def _thin(self, expected: float) -> None:
        """Keep a share of the places and of the particles, to make room for this many."""
        assert self.sample is not None
        places = int(self.places * self.sample / (2 * expected))
        if places == 0:
            raise LimitReached(
                f"a sample of {self.sample:,} is too small: it would leave less than one place"
            )
        keep = self._share(self.total, places, self.places)
        self.places = places
        if keep:
            # Line up the particles by kind, with the kinds in random order, and take one at each
            # step. All are equally likely to be kept, and each kind keeps its share, within 1.
            rank = self._numbers.permutation(len(self._proteins))
            line = np.argsort(rank[self._kind], kind="stable")
            steps = (np.arange(keep) + self._numbers.random()) * (self.total / keep)
            self._kind = self._kind[line[np.minimum(steps.astype(np.int64), self.total - 1)]]
        else:
            self._kind = self._kind[:0]
        self._place = self._numbers.integers(places, size=keep)

    # --- kinds of particle ---------------------------------------------------------------------

    def _learn_afresh(self, proteins: Sequence[Protein]) -> None:
        """Forget everything worked out so far, and number these kinds from 0."""
        self._proteins: list[Protein] = []
        self._numbered: dict[Protein, int] = {}
        self._labels: dict[str, int] = {}
        self._enzymes: dict[int, Enzyme] = {}
        self._fittings: dict[tuple[object, ...], Fitting] = {}
        self._label_of: Column[int] = Column()
        self._can_bind: Column[bool] = Column()
        self._ready: Column[float] = Column()  # 0 for all but enzymes
        self._moves: Column[int] = Column()
        membranes = self._space.membranes if self._space is not None else ()
        self._passes: list[Column[float]] = [Column() for _ in membranes]
        self._opens: list[list[Column[bool]]] = [[Column() for _ in m.channels] for m in membranes]
        self._through: list[list[Column[float]]] = [
            [Column() for _ in m.channels] for m in membranes
        ]
        self._matched: dict[Chain, Values | None] = {}
        self._options: dict[Chain, Options | None] = {}
        self._made: dict[tuple[Chain, tuple[int, ...], int], Made | None] = {}
        self._too_large: dict[int, str] = {}
        for protein in (SPARE, SLACK, WOUND, *proteins):
            self._number(protein)

    def _tidy(self) -> None:
        """Start afresh if most of what is known is about particles that are gone."""
        known = len(self._proteins)
        remembered = len(self._matched) + len(self._made)
        if remembered <= REMEMBERED and known <= 1000:
            return
        present = np.flatnonzero(np.bincount(self._kind, minlength=known))
        if remembered > REMEMBERED or known > 4 * len(present):
            proteins = [self._proteins[kind] for kind in present.tolist()]
            old = present
            self._learn_afresh(proteins)
            new = np.zeros(known, dtype=np.int64)
            new[old] = [self._numbered[protein] for protein in proteins]
            self._kind = new[self._kind]

    def _number(self, protein: Protein) -> int:
        """The number of this kind of particle, whether or not it is new."""
        if (known := self._numbered.get(protein)) is not None:
            return known
        number = self._numbered[protein] = len(self._proteins)
        self._proteins.append(protein)
        label = str(protein.head)
        self._label_of.append(self._labels.setdefault(label, len(self._labels)))
        self._can_bind.append(self._sought is None or label in self._sought or protein == SPARE)
        ready = 0.0
        if protein.head == BOUND or protein.head in self.rules:
            enzyme = self._enzymes[number] = self._about(protein)
            ready = enzyme.ready
        self._ready.append(ready)
        if self._space is not None:
            self._moves.append(self._space.moves.of(protein))
            for i, membrane in enumerate(self._space.membranes):
                self._passes[i].append(membrane.passes.of(protein) / 1000)
                for j, channel in enumerate(membrane.channels):
                    self._opens[i][j].append(channel.is_open(protein))
                    self._through[i][j].append(channel.passes.of(protein) / 1000)
        if problem := complaint(protein, self.limits):
            self._too_large[number] = problem
        return number

    def _about(self, protein: Protein) -> Enzyme:
        if protein.head == BOUND:
            values = held_values(self.rules, protein, self._rng)
            if values is None:
                raise ValueError(f"{protein} is not something an enzyme could hold")
            rule = rule_of(self.rules, protein.children[0])
            options = self._work_out(rule.outcomes, values)
            return Enzyme(protein, rule, values, True, (), options, ())
        rule = rule_of(self.rules, protein)
        values = dict(zip(rule.params, protein.children, strict=True))
        try:
            options = self._work_out(_first_step(rule), values, binds=rule.hold is not None)
        except KeyError:  # they depend on what it binds
            options = None
        needs: Counter[Pattern] = Counter(rule.patterns)
        for label, copies in Counter(
            p.label for p in rule.patterns if isinstance(p, Shape)
        ).items():
            if copies > 1:
                needs[Shape(label, (Rest(None),))] = copies
        found = []
        for pattern, copies in needs.items():
            key = (rule.name, pattern, *protein.children)
            found.append((self._fittings.setdefault(key, Fitting(pattern, values)), copies))
        return Enzyme(protein, rule, values, False, rule.patterns, options, tuple(found))

    def _work_out(
        self, outcomes: Sequence[Outcome], values: Values, *, binds: bool = False
    ) -> Options | None:
        """The chance of each outcome, or None if the rule mixes chance with other things."""
        chances: list[float] = []
        chosen: list[int] = []
        so_far, left = 0.0, 1.0  # the chance that an earlier outcome happened, or that none did
        for i, outcome in enumerate(outcomes):
            try:
                chance = odds(outcome.when, values, self._rng)
            except Failed:
                break  # reaching this ends the reaction
            if chance is None:
                return None
            if chance > 0:
                so_far = 1.0 if chance == 1 and not chances else so_far + left * chance
                chances.append(so_far)
                chosen.append(BIND if binds else i)
                left *= 1 - chance
            if left == 0:
                break
        return Options(tuple(chances), tuple(chosen))

    # --- a tick --------------------------------------------------------------------------------

    def advance(self) -> Counter[str]:
        """Move the particles, let the enzymes react, then apply every change at once.

        Returns how many times each enzyme reacted. Binding and letting go are not reactions.
        """
        self._tidy()
        self._move()
        reactions = Turns(self).take()
        if self.sample is not None and self.total > self.sample:
            self._thin(self.total)
        return reactions

    def _move(self) -> None:
        if self._space is None:
            self._place = self._numbers.integers(self.places, size=self.total)
            return
        chance = self._moves.whole()[self._kind]
        way = (self._numbers.random(self.total) * 1000).astype(np.int64) // np.maximum(chance, 1)
        way[chance == 0] = self.places  # beyond any neighbour
        there: Whole = self._neighbours[self._place, np.minimum(way, self._neighbours.shape[1] - 1)]
        if self._inside:
            crossing = np.zeros(self.total, dtype=np.bool_)
            for inside in self._inside:
                crossing |= inside[self._place] != inside[there]
            movers = np.flatnonzero(crossing)
            passed = self._numbers.random(len(movers)) < self._crossing(movers, there)
            back = movers[~passed]
            there[back] = self._place[back]
        self._place = there

    def _crossing(self, movers: Whole, there: Whole) -> Real:
        """The chance that each of these gets through every membrane in its way."""
        kinds, start, end = self._kind[movers], self._place[movers], there[movers]
        chance: Real = np.ones(len(movers))
        for i, inside in enumerate(self._inside):
            blocked = 1 - self._passes[i].real()[kinds]
            for opens, through in zip(self._opens[i], self._through[i], strict=True):
                channels = self._place[opens.flags()[self._kind]]
                number = np.bincount(channels, minlength=self.places)
                # Each open channel at either end is another chance to get through.
                blocked *= (1 - through.real()[kinds]) ** (number[start] + number[end])
            chance *= np.where(inside[start] != inside[end], 1 - blocked, 1.0)
        return chance


def _first_step(rule: Rule) -> Sequence[Outcome]:
    """What an enzyme decides once it has found everything: to bind it, or an outcome."""
    if rule.hold is not None:
        return (Outcome(rule.hold.when, ()),)
    return rule.outcomes or (Outcome(None, ()),)


class Turns:
    """The reactions of one tick."""

    def __init__(self, state: FastCompartment) -> None:
        self.state = state
        self.rng = state._rng
        self.reactions: Counter[str] = Counter()
        self.heat = 0
        self.gone: list[int] = []  # particles that are used up
        self.made: list[int] = []  # kinds of new ones, and where they are
        self.where: list[int] = []
        self.stuck: set[tuple[int, int]] = set()  # places, and enzymes that found nothing there

    def take(self) -> Counter[str]:
        state = self.state
        turns = self._eligible()
        self._lay_out(turns)
        self.rng.shuffle(turns)
        own = np.full(state.total, -1, dtype=np.int64)
        own[self.particles_array] = np.arange(len(self.particles_array))
        for turn, kind, place, position in zip(
            turns,
            state._kind[turns].tolist(),
            state._place[turns].tolist(),
            own[turns].tolist(),
            strict=True,
        ):
            if position >= 0 and self.held[position]:
                continue  # another enzyme has bound it
            self._take_turn(turn, kind, place, position)
        if state.light:
            self._shine()
        state.heat += self._everywhere(self.heat)
        reactions = Counter({name: self._everywhere(n) for name, n in self.reactions.items()})
        self._apply()
        return reactions

    def _everywhere(self, amount: int) -> int:
        """What happened in the places that are kept, for all of them. Right on average."""
        return self.state._share(amount, self.state.all_places, self.state.places)

    # --- choosing who takes a turn, and laying out what they might bind ------------------------

    def _eligible(self) -> list[int]:
        """The enzymes that might react, having drawn any chance that can be drawn already."""
        state = self.state
        ready = state._ready.real()[state._kind]
        acting = np.flatnonzero(ready)
        acting = acting[state._numbers.random(len(acting)) < ready[acting]]
        if not len(acting):
            return []
        kinds = state._kind[acting]
        found: list[int] = []
        counts: dict[int, Whole] = {}
        tally = self._tally()
        for kind in np.unique(kinds).tolist():
            these = acting[kinds == kind]
            for fitting, copies in state._enzymes[kind].needs:
                if id(fitting) not in counts:
                    fits = fitting.update(state._proteins, self.rng)
                    counts[id(fitting)] = (
                        np.bincount(state._place[fits[state._kind]], minlength=state.places)
                        if tally is None
                        else tally[:, np.flatnonzero(fits)].sum(1)
                    )
                these = these[counts[id(fitting)][state._place[these]] >= copies]
            found += these.tolist()
        return found

    def _tally(self) -> Whole | None:
        """How many of each kind are in each place, unless that table would be mostly empty."""
        state = self.state
        known = len(state._proteins)
        if state.places * known > 4 * state.total + 10_000:
            return None
        cells = np.bincount(state._place * known + state._kind, minlength=state.places * known)
        table: Whole = cells.reshape(state.places, known)
        return table

    def _lay_out(self, turns: Sequence[int]) -> None:
        """List what could be bound in the places that matter, sorted by place, label and kind."""
        state = self.state
        active = np.zeros(state.places, dtype=np.bool_)
        active[state._place[turns]] = True
        loose = np.flatnonzero(state._can_bind.flags()[state._kind] & active[state._place])
        kinds = state._kind[loose]
        self.known, self.labels = len(state._proteins), len(state._labels)
        keys = (state._place[loose] * self.labels + state._label_of.whole()[kinds]) * self.known
        keys += kinds
        order = np.argsort(keys)
        self.particles_array: Whole = loose[order]
        self.particles: list[int] = self.particles_array.tolist()
        self.kinds: list[int] = kinds[order].tolist()
        self.keys: list[int] = keys[order].tolist()
        self.held = bytearray(len(loose))
        self.taken: dict[int, int] = {}  # how many are held, of each run of equal particles
        self.spans: dict[tuple[int, int], tuple[int, int]] = {}

    def _span(self, place: int, label: int) -> tuple[int, int]:
        """Where particles with this label in this place are listed."""
        if (span := self.spans.get((place, label))) is None:
            first = (place * self.labels + label) * self.known
            start = bisect_left(self.keys, first)
            span = start, bisect_left(self.keys, first + self.known, start)
            self.spans[place, label] = span
        return span

    # --- one enzyme's turn ---------------------------------------------------------------------

    def _take_turn(self, turn: int, kind: int, place: int, position: int) -> None:
        state = self.state
        enzyme = state._enzymes[kind]
        found: tuple[list[int], Chain] | None = [], (kind,)
        if enzyme.patterns:
            if (place, kind) in self.stuck:
                return
            if position >= 0:
                self._hold(position)  # so that it can't bind itself
            self.tries = state.limits.tries
            self.gave_up = False
            found = self._find(enzyme, (kind,), place)
            if found is None:
                if self.gave_up:
                    state.cut_short[enzyme.rule.name] += 1
                else:
                    # What is free only shrinks during a tick, so equal enzymes would fail again.
                    self.stuck.add((place, kind))
        elif position >= 0:
            self._hold(position)
        if found is None or not self._react(enzyme, turn, place, *found):
            for bound in (*(found[0] if found else ()), *([position] if position >= 0 else ())):
                self._release(bound)

    def _hold(self, position: int) -> None:
        self.held[position] = 1
        key = self.keys[position]
        self.taken[key] = self.taken.get(key, 0) + 1

    def _release(self, position: int) -> None:
        self.held[position] = 0
        self.taken[self.keys[position]] -= 1

    def _find(self, enzyme: Enzyme, chain: Chain, place: int) -> tuple[list[int], Chain] | None:
        """Hold a free particle for each remaining pattern, trying others until all of them fit."""
        level = len(chain) - 1
        if level == len(enzyme.patterns):
            return [], chain
        for position in self._candidates(enzyme, chain, place):
            if self.tries == 0:
                self.gave_up = True
                return None
            self.tries -= 1
            longer = (*chain, self.kinds[position])
            if self._match(enzyme, longer) is None:
                continue
            self._hold(position)
            rest = self._find(enzyme, longer, place)
            if rest is not None:
                rest[0].insert(0, position)
                return rest
            self._release(position)
        return None

    def _candidates(self, enzyme: Enzyme, chain: Chain, place: int) -> Iterator[int]:
        """A free particle of each kind that might fit, in random order.

        Every free particle is equally likely to come first. Most searches soon end, so begin by
        guessing. Only if that fails, list the kinds that are left.
        """
        pattern = enzyme.patterns[len(chain) - 1]
        if isinstance(pattern, Shape):
            start, end = self._span(place, self.state._labels.get(pattern.label, -1))
        else:
            start, end = self._run_of(pattern, enzyme, chain, place)
        if start == end:
            return
        tried = set()
        for _ in range(GUESSES):
            position = start + int(self.rng.random() * (end - start))
            if not self.held[position] and self.kinds[position] not in tried:
                tried.add(self.kinds[position])
                yield position
        waits = []
        while start < end:
            after = bisect_left(self.keys, self.keys[start] + 1, start, end)
            free = after - start - self.taken.get(self.keys[start], 0)
            if free and self.kinds[start] not in tried:
                # Give every particle a random waiting time. The first of n equal ones comes n
                # times as soon on average.
                waits.append((-natural_log(1 - self.rng.random()) / free, start, after))
            start = after
        for _, first, after in sorted(waits):
            yield self.rng.choice([p for p in range(first, after) if not self.held[p]])

    def _run_of(
        self, pattern: Pattern, enzyme: Enzyme, chain: Chain, place: int
    ) -> tuple[int, int]:
        """Where the one kind that a name stands for is listed."""
        if not isinstance(pattern, Equals):
            raise TypeError(f"{pattern} cannot stand for a whole particle")
        wanted = evaluate(pattern.expr, self._values(enzyme, chain), self.rng)
        kind = self.state._numbered.get(wanted)
        if kind is None:
            return 0, 0
        start, end = self._span(place, self.state._label_of[kind])
        key = (place * self.labels + self.state._label_of[kind]) * self.known + kind
        first = bisect_left(self.keys, key, start, end)
        return first, bisect_left(self.keys, key + 1, first, end)

    def _values(self, enzyme: Enzyme, chain: Chain) -> Values:
        """What a rule's names stand for, once it has bound these kinds."""
        if len(chain) == 1:
            return enzyme.values
        values = self._match(enzyme, chain)
        assert values is not None
        return values

    def _match(self, enzyme: Enzyme, chain: Chain) -> Values | None:
        """The same, or None if the last of them doesn't fit."""
        matched = self.state._matched
        if chain not in matched:
            matched[chain] = match_pattern(
                enzyme.patterns[len(chain) - 2],
                self.state._proteins[chain[-1]],
                self._values(enzyme, chain[:-1]),
                self.rng,
            )
        return matched[chain]

    # --- what a reaction does ------------------------------------------------------------------

    def _react(
        self, enzyme: Enzyme, turn: int, place: int, positions: list[int], chain: Chain
    ) -> bool:
        """Record what changes. False if nothing does."""
        outcome = self._choose(enzyme, chain)
        if outcome is None:
            return False
        rule = enzyme.rule
        picks: tuple[int, ...] = ()
        if outcome != BIND:
            picks = tuple(
                int(self.rng.random() * len(binding.patterns))
                for binding in rule.bindings
                if binding.kind == CONSUME_ONE
            )
        made = self._result(enzyme, chain, picks, outcome)
        if made is None:
            return False
        spares = self._spares(place, made.spares) if made.spares > 0 else []
        if spares is None:
            return False
        state = self.state
        if enzyme.holding or outcome == BIND:
            self.gone.append(turn)
            used = positions  # it has them already, if it is holding, so then there are none
        else:
            used = _consumed(rule, positions, picks)
        self.gone += [self.particles[position] for position in (*used, *spares)]
        self.made += made.kinds
        if made.spares < 0:
            self.made += [state._numbered[SPARE]] * -made.spares
        self.where += [place] * (len(self.made) - len(self.where))
        self.heat += made.heat
        if made.is_reaction:
            self.reactions[rule.name] += 1
        return True

    def _choose(self, enzyme: Enzyme, chain: Chain) -> int | None:
        """The number of the outcome that happens, or BIND."""
        state = self.state
        options = enzyme.options
        ready = enzyme.ready  # this much of the chance has already been drawn
        binds = enzyme.rule.hold is not None and not enzyme.holding
        outcomes = enzyme.rule.outcomes if enzyme.holding else _first_step(enzyme.rule)
        if options is None:
            if chain not in state._options:
                state._options[chain] = state._work_out(
                    outcomes, self._values(enzyme, chain), binds=binds
                )
            options = state._options[chain]
        if options is None:  # each `when` must be evaluated afresh
            values = self._values(enzyme, chain)
            try:
                for i, outcome in enumerate(outcomes):
                    if outcome.when is None or integer(outcome.when, values, self.rng):
                        return BIND if binds else i
            except Failed:
                pass
            return None
        if len(options.chances) == 1 and options.total >= ready:
            return options.outcomes[0]
        drawn = self.rng.random() * ready
        for chance, choice in zip(options.chances, options.outcomes, strict=True):
            if drawn < chance:
                return choice
        return None

    def _result(
        self, enzyme: Enzyme, chain: Chain, picks: tuple[int, ...], outcome: int
    ) -> Made | None:
        """What this makes, or None if it can't happen."""
        key = chain, picks, outcome
        made = self.state._made
        if key in made:
            return made[key]
        try:
            result = self._work_out_result(enzyme, chain, picks, outcome)
        except Failed:
            result = None
        rule = enzyme.rule
        if outcome == BIND or not rule.outcomes or not has_chance(rule.outcomes[outcome].emit):
            made[key] = result
        return result

    def _work_out_result(
        self, enzyme: Enzyme, chain: Chain, picks: tuple[int, ...], outcome: int
    ) -> Made | None:
        state, rule = self.state, enzyme.rule
        consumed: Sequence[Protein]
        emitted: Sequence[Protein]
        if outcome == BIND:
            bound = [state._proteins[kind] for kind in chain]
            return Made((state._number(Protein(BOUND, *bound)),), 0, 0, is_reaction=False)
        chosen = _outcomes(rule)[outcome]
        if enzyme.holding:
            acting, *particles = enzyme.protein.children
            if chosen.release:
                kinds = tuple(map(state._number, enzyme.protein.children))
                return Made(kinds, 0, 0, is_reaction=False)
            used = set(_consumed(rule, range(len(particles)), picks))
            left = [particle for i, particle in enumerate(particles) if i not in used]
            consumed = (enzyme.protein,)
            emitted = (acting, *left, *emit(chosen, enzyme.values, self.rng))
        else:
            particles = [state._proteins[kind] for kind in chain[1:]]
            consumed = [particles[i] for i in _consumed(rule, range(len(particles)), picks)]
            emitted = emit(chosen, self._values(enzyme, chain), self.rng)
            if not consumed and not emitted:
                return None
        heat = 0
        if state.conserve_energy:
            try:
                heat = total_energy(consumed) - total_energy(emitted)
            except ValueError as problem:
                raise Failed(str(problem)) from None
            if heat < 0:
                raise Failed(f"this would create {-heat} units of energy")
        needed = 0
        if state.masses is not None:
            needed = state.masses.total(emitted) - state.masses.total(consumed)
        return Made(tuple(map(state._number, emitted)), needed, heat, is_reaction=True)

    def _spares(self, place: int, needed: int) -> list[int] | None:
        """Hold this many spare parts, or None if there are too few."""
        state = self.state
        start, end = self._span(place, state._labels[str(SPARE.head)])
        if start == end or end - start - self.taken.get(self.keys[start], 0) < needed:
            return None
        found: list[int] = []
        while len(found) < needed:
            position = start + int(self.rng.random() * (end - start))
            if self.held[position]:  # so look at each one after it
                position = self.held.find(0, position, end)
                if position < 0:
                    position = self.held.find(0, start, end)
            self._hold(position)
            found.append(position)
        return found

    # --- the end of a tick ---------------------------------------------------------------------

    def _shine(self) -> None:
        """Each packet of light lands in a place, and winds a slack spring that is left there."""
        state = self.state
        slack = state._kind == state._numbered[SLACK]
        slack[self.particles_array[np.frombuffer(self.held, dtype=np.int8) != 0]] = False
        slack[self.gone] = False
        springs = np.flatnonzero(slack)
        springs = springs[np.argsort(state._place[springs])]
        places = state._place[springs]
        light = state._share(state.light, state.places, state.all_places)
        packets = np.bincount(
            state._numbers.integers(state.places, size=light), minlength=state.places
        )
        turn = np.arange(len(springs)) - np.searchsorted(places, places)  # 0, 1, ... in each place
        wound = springs[turn < packets[places]]
        state._kind[wound] = state._numbered[WOUND]
        state.absorbed += self._everywhere(len(wound))

    def _apply(self) -> None:
        """Make every change. New particles take the rows of old ones, as far as they go."""
        state = self.state
        gone, made, where = self.gone, self.made, self.where
        limit = state.limits.particles
        room = limit - state.total + len(gone)
        problem = None
        if len(made) > room or (state._too_large and not state._too_large.keys().isdisjoint(made)):
            first = next(i for i, kind in enumerate(made) if i >= room or kind in state._too_large)
            problem = state._too_large.get(made[first]) or crowded(
                state._proteins[made[first]], state.limits
            )
            made, where = made[:first], where[:first]
        same = min(len(gone), len(made))
        state._kind[gone[:same]] = made[:same]
        state._place[gone[:same]] = where[:same]
        if len(gone) > same:
            state._kind = np.delete(state._kind, gone[same:])
            state._place = np.delete(state._place, gone[same:])
        elif len(made) > same:
            state._kind = np.concatenate([state._kind, np.array(made[same:], dtype=np.int64)])
            state._place = np.concatenate([state._place, np.array(where[same:], dtype=np.int64)])
        if problem:
            raise LimitReached(problem)


def _outcomes(rule: Rule) -> Sequence[Outcome]:
    return rule.outcomes or (Outcome(None, ()),)


def _consumed(rule: Rule, bound: Sequence[int], picks: Sequence[int]) -> list[int]:
    """Which of the bound particles a reaction uses up."""
    found: list[int] = []
    chosen = iter(picks)
    first = 0
    for binding in rule.bindings:
        group = bound[first : first + len(binding.patterns)]
        first += len(group)
        if binding.kind == CONSUME:
            found += group
        elif binding.kind == CONSUME_ONE:
            found.append(group[next(chosen)])
    return found


class Present:
    """What can be measured, everywhere or in some places. From a sample, these are estimates."""

    def __init__(self, state: FastCompartment, places: Sequence[int] | None = None) -> None:
        self._state = state
        self._places = places

    @property
    def total(self) -> int:
        if self._places is None:
            return self._state.estimate(self._state.total)
        return self._state.estimate(sum(self._state.counts(self._places).values()))

    def count(self, fits: Callable[[Protein], bool]) -> int:
        found = self._state.counts(self._places)
        return self._state.estimate(sum(n for p, n in found.items() if fits(p)))

    def minimum(self, value: Callable[[Protein], int | None]) -> int | None:
        found = map(value, self._state.counts(self._places))
        return min((v for v in found if v is not None), default=None)

    def sum(self, value: Callable[[Protein], int | None]) -> int:
        found = self._state.counts(self._places)
        return self._state.estimate(sum((value(p) or 0) * n for p, n in found.items()))

    def largest(self, limit: int) -> list[tuple[Protein, int]]:
        found = Counter(self._state.counts(self._places)).most_common(limit)
        return [(p, self._state.estimate(n)) for p, n in found]
