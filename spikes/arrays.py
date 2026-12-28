"""Would the engine be faster if it kept particles in NumPy arrays?

Run with: uv run python spikes/arrays.py   (takes about a minute and a half)

Every kind of particle gets a number. Two arrays hold the kind and the place of each particle. In a
tick:

  1. Everything moves, all at once.
  2. Enzymes whose place lacks something they need are passed over, all at once. So are those that
     fail a `when` that is only a `chance`, which can be drawn before looking for anything.
  3. The enzymes left take turns, one by one. What a reaction makes is worked out by the engine's
     own interpreter the first time, then remembered.

A trial, not part of the engine. It has no `hold`, membranes, energy or limits.
"""

import json
import random
import statistics
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from math import sqrt
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from spc.config import parse_config
from spc.mass import SPARE, labels
from spc.protein import Protein
from spc.reactions import Failed, Values, _choose, _emit, match_pattern
from spc.rules import CONSUME, CONSUME_ONE, Call, Literal, Rule
from spc.runner import Simulation, load
from spc.space import Connected

PROGRAMS = Path(__file__).parent.parent / "programs"

GUESSES = 8

type Table = NDArray[np.int64]
type Integers = np.ndarray[tuple[int], np.dtype[np.int64]]


@dataclass(frozen=True)
class Made:
    """What a reaction makes, and how many spare parts it needs (or gives off, if negative)."""

    kinds: tuple[int, ...]
    spares: int


@dataclass(frozen=True)
class Enzyme:
    """An enzyme particle's rule, and what each of its patterns might fit."""

    protein: Protein
    rule: Rule
    ready: float  # the chance that it can act at all, drawn before it looks for anything
    pure: bool  # whether the same particles always give the same result
    labels: tuple[int, ...]  # of each pattern


def plain_chance(rule: Rule) -> float | None:
    """The chance of a rule's only `when`, if it is just that."""
    if len(rule.outcomes) == 1:
        match rule.outcomes[0].when:
            case Call("chance", (Literal(part), Literal(whole))) if whole > 0:
                return part / whole
    return None


class Arrays:
    """The state of a simulation, in arrays."""

    def __init__(self, simulation: Simulation, seed: int) -> None:
        compartment = simulation.compartment
        assert not compartment.conserve_energy
        assert all(rule.hold is None for rule in simulation.rules.values())
        self.rules = simulation.rules
        self.masses = compartment.masses
        self.numbers = np.random.default_rng(seed)
        self.rng = random.Random(seed)
        self.reactions: Counter[str] = Counter()

        self.proteins: list[Protein] = []
        self.kinds: dict[Protein, int] = {}
        self.label_numbers: dict[str, int] = {}
        self.enzymes: dict[int, Enzyme] = {}
        self.label_of: list[int] = []
        self.chance_of: list[int] = []
        self.wanted: list[bool] = []  # kinds that some pattern might fit
        self._matched: dict[tuple[int, ...], Values | None] = {}
        self._made: dict[tuple[tuple[int, ...], tuple[int, ...]], Made | None] = {}
        self._needs: dict[int, tuple[int, list[tuple[Integers, int]]]] = {}
        self._sought = {name for rule in self.rules.values() for name in labels(rule.bindings)}

        space = compartment.space
        self.places = space.places
        self.neighbours: Table | None = None
        if isinstance(space, Connected):
            assert not space._membranes
            self._moves = space._moves
            around = [space.layout.neighbours(place) for place in range(self.places)]
            most = max(map(len, around)) + 1  # the last column, and any gaps, mean staying put
            table: Table = np.array(
                [[*near, *[place] * (most - len(near))] for place, near in enumerate(around)]
            )
            self.neighbours = table
            stores = space.stores
        else:
            stores = [space.contents]  # type: ignore[list-item]
        self.spare = self.number(SPARE)
        kind = [
            (self.number(protein), place)
            for place, store in enumerate(stores)
            for protein, copies in store.largest(10**9)
            for _ in range(copies)
        ]
        self.kind, self.place = np.array(kind, dtype=np.int64).T.copy()

    def number(self, protein: Protein) -> int:
        """The number of this kind of particle, new or old."""
        if (known := self.kinds.get(protein)) is not None:
            return known
        number = self.kinds[protein] = len(self.proteins)
        label = str(protein.head)
        self.proteins.append(protein)
        self.label_of.append(self._label(label))
        self.chance_of.append(self._moves.of(protein) if self.neighbours is not None else 0)
        self.wanted.append(label in self._sought or protein == SPARE)
        if rule := self.rules.get(label):
            chance = plain_chance(rule)
            if chance is not None:
                rule = replace(rule, outcomes=(replace(rule.outcomes[0], when=None),))
            self.enzymes[number] = Enzyme(
                protein,
                rule,
                1 if chance is None else chance,
                "chance" not in str(rule),
                tuple(self._label(name.label) for name in rule.patterns),  # type: ignore[union-attr]
            )
        return number

    def _label(self, label: str) -> int:
        return self.label_numbers.setdefault(label, len(self.label_numbers))

    def tick(self) -> None:
        self._move()
        turns = self._turns()
        if turns is None:
            return
        gone: list[int] = []
        made: list[int] = []
        where: list[int] = []
        self._react(*turns, gone, made, where)
        self._apply(gone, made, where)

    def _move(self) -> None:
        if self.neighbours is None:
            self.place = self.numbers.integers(self.places, size=len(self.kind))
            return
        chance = np.array(self.chance_of)[self.kind]
        way = (self.numbers.random(len(self.kind)) * 1000).astype(np.int64) // np.maximum(chance, 1)
        way[chance == 0] = 1000
        np.minimum(way, self.neighbours.shape[1] - 1, out=way)
        self.place = self.neighbours[self.place, way].reshape(-1)

    def _needed(self, enzyme: int) -> list[tuple[Integers, int]]:
        """Which kinds might fit its patterns, and how many of them a place must have."""
        checked, needs = self._needs.get(enzyme, (0, []))
        if checked == len(self.proteins):
            return needs
        about = self.enzymes[enzyme]
        values: Values = dict(zip(about.rule.params, about.protein.children, strict=True))
        sets: Counter[tuple[int, ...]] = Counter()
        for pattern in about.rule.patterns:
            fitting = []
            for number, protein in enumerate(self.proteins):
                try:
                    fits = match_pattern(pattern, protein, values, self.rng) is not None
                except KeyError:  # it depends on what the other patterns find
                    fits = True
                if fits:
                    fitting.append(number)
            sets[tuple(fitting)] += 1
        needs = [(np.array(kinds, dtype=np.int64), copies) for kinds, copies in sets.items()]
        self._needs[enzyme] = len(self.proteins), needs
        return needs

    def _turns(self) -> tuple[list[int], list[list[int]], Integers] | None:
        """Enzymes that might react, in random order, and where to look for what they need.

        The last array has every particle that could be bound, sorted by place and label, but in
        random order within those.
        """
        many = len(self.proteins)
        tally = np.bincount(self.place * many + self.kind, minlength=self.places * many)
        present = tally.reshape(self.places, many)
        acting = []
        for number, enzyme in self.enzymes.items():
            possible = present[:, number] > 0
            for kinds, copies in self._needed(number):
                possible &= present[:, kinds].sum(1) >= copies
            if not possible.any():
                continue
            found = np.flatnonzero((self.kind == number) & possible[self.place])
            if enzyme.ready < 1:
                found = found[self.numbers.random(len(found)) < enzyme.ready]
            acting.append((found, enzyme.labels))
        if not sum(len(found) for found, _ in acting):
            return None

        active = np.zeros(self.places, dtype=bool)
        for found, _ in acting:
            active[self.place[found]] = True
        loose = np.flatnonzero(np.array(self.wanted)[self.kind] & active[self.place])
        size = len(self.label_numbers)
        key = self.place[loose] * size + np.array(self.label_of)[self.kind[loose]]
        key = key + 0.999 * self.numbers.random(len(loose))
        order = np.argsort(key)
        key, loose = key[order], loose[order]

        width = 2 * (1 + max(len(sought) for _, sought in acting))
        rows = []
        for found, sought in acting:
            row = np.zeros((len(found), width), dtype=np.int64)
            for i, label in enumerate((*sought, self.label_of[self.spare])):
                first = self.place[found] * size + label
                row[:, 2 * i] = np.searchsorted(key, first)
                row[:, 2 * i + 1] = np.searchsorted(key, first + 1)
            rows.append(row)
        turns = np.concatenate([found for found, _ in acting])
        shuffled = self.numbers.permutation(len(turns))
        return turns[shuffled].tolist(), np.concatenate(rows)[shuffled].tolist(), loose

    def _react(
        self,
        turns: list[int],
        spans: list[list[int]],
        loose: Integers,
        gone: list[int],
        made: list[int],
        where: list[int],
    ) -> None:
        particles = loose.tolist()
        kinds = self.kind[loose].tolist()
        held = bytearray(len(self.kind))
        numbers = self.kind[turns].tolist()
        places = self.place[turns].tolist()
        for turn, number, place, span in zip(turns, numbers, places, spans, strict=True):
            if held[turn]:
                continue
            held[turn] = 1  # so that it can't bind itself
            enzyme = self.enzymes[number]
            bound = self._bind(enzyme, (number,), span, 0, particles, kinds, held)
            result = None
            if bound is not None:
                positions, chain = bound
                consumed, picks = self._consumed(enzyme.rule, positions)
                result = self._result(enzyme, chain, picks, [kinds[p] for p in consumed])
            if bound is None or result is None:
                for position in bound[0] if bound else ():
                    held[particles[position]] = 0
                held[turn] = 0
                continue
            spares: list[int] = []
            if result.spares > 0:
                first = 2 * len(enzyme.labels)
                free = (p for p in particles[span[first] : span[first + 1]] if not held[p])
                spares = [p for _, p in zip(range(result.spares), free, strict=False)]
                if len(spares) < result.spares:
                    for position in positions:
                        held[particles[position]] = 0
                    held[turn] = 0
                    continue
                for particle in spares:
                    held[particle] = 1
            self.reactions[enzyme.rule.name] += 1
            gone.extend(particles[p] for p in consumed)
            gone.extend(spares)
            new = result.kinds + (self.spare,) * -result.spares
            made.extend(new)
            where.extend([place] * len(new))

    def _bind(
        self,
        enzyme: Enzyme,
        chain: tuple[int, ...],
        span: list[int],
        level: int,
        particles: list[int],
        kinds: list[int],
        held: bytearray,
    ) -> tuple[list[int], tuple[int, ...]] | None:
        """Hold a free particle for each pattern, trying others until all of them fit."""
        if level == len(enzyme.labels):
            return [], chain
        first, end = span[2 * level], span[2 * level + 1]
        if first == end:
            return None
        tried = set()
        for position in self._any_order(first, end):
            kind = kinds[position]
            if kind in tried or held[particles[position]]:
                continue
            tried.add(kind)
            longer = (*chain, kind)
            if self._match(enzyme, longer, level) is None:
                continue
            held[particles[position]] = 1
            rest = self._bind(enzyme, longer, span, level + 1, particles, kinds, held)
            if rest is not None:
                return [position, *rest[0]], rest[1]
            held[particles[position]] = 0
        return None

    def _any_order(self, first: int, end: int) -> Iterator[int]:
        """These positions in random order. Most searches soon end, so start with a few guesses.

        Going round from a random start instead would favour whatever comes after a gap.
        """
        for _ in range(GUESSES):
            yield first + int(self.rng.random() * (end - first))
        yield from self.rng.sample(range(first, end), end - first)

    def _match(self, enzyme: Enzyme, chain: tuple[int, ...], level: int) -> Values | None:
        """The values of a rule's names, once it has bound these kinds in turn."""
        try:
            return self._matched[chain]
        except KeyError:
            pass
        before = self._matched[chain[:-1]] if level else None
        values = before or dict(zip(enzyme.rule.params, enzyme.protein.children, strict=True))
        pattern = enzyme.rule.patterns[level]
        found = match_pattern(pattern, self.proteins[chain[-1]], values, self.rng)
        self._matched[chain] = found
        return found

    def _consumed(self, rule: Rule, positions: list[int]) -> tuple[list[int], tuple[int, ...]]:
        """Which of the bound particles are used up, and which one each `consume one` picked."""
        consumed: list[int] = []
        picks: list[int] = []
        first = 0
        for binding in rule.bindings:
            group = positions[first : first + len(binding.patterns)]
            first += len(group)
            if binding.kind == CONSUME:
                consumed += group
            elif binding.kind == CONSUME_ONE:
                picks.append(int(self.rng.random() * len(group)))
                consumed.append(group[picks[-1]])
        return consumed, tuple(picks)

    def _result(
        self, enzyme: Enzyme, chain: tuple[int, ...], picks: tuple[int, ...], consumed: list[int]
    ) -> Made | None:
        key = chain, picks
        if enzyme.pure and key in self._made:
            return self._made[key]
        values = self._matched[chain]
        assert values is not None
        made: Made | None
        try:
            rule = enzyme.rule
            emitted = (
                _emit(_choose(rule, values, self.rng), values, self.rng) if rule.outcomes else ()
            )
        except Failed:
            made = None
        else:
            needed = 0
            if self.masses is not None:
                before = self.masses.total(self.proteins[kind] for kind in consumed)
                needed = self.masses.total(emitted) - before
            made = Made(tuple(map(self.number, emitted)), needed) if emitted or consumed else None
        if enzyme.pure:
            self._made[key] = made
        return made

    def _apply(self, gone: list[int], made: list[int], where: list[int]) -> None:
        """New particles take the rows of old ones, as far as they go."""
        same = min(len(gone), len(made))
        self.kind[gone[:same]] = made[:same]
        self.place[gone[:same]] = where[:same]
        if len(gone) > same:
            self.kind = np.delete(self.kind, gone[same:])
            self.place = np.delete(self.place, gone[same:])
        elif len(made) > same:
            self.kind = np.append(self.kind, made[same:])
            self.place = np.append(self.place, where[same:])

    def contents(self) -> dict[Protein, int]:
        counts = np.bincount(self.kind, minlength=len(self.proteins)).tolist()
        return {p: n for p, n in zip(self.proteins, counts, strict=True) if n}


# --- comparisons -------------------------------------------------------------------------------


def simulation(program: str, seed: int, larger: int = 1) -> Simulation:
    """A program, or a larger volume of the same mixture."""
    path = PROGRAMS / f"{program}.json"
    data = json.loads(path.read_text()) | {"seed": seed, "observe": []}
    if larger > 1:
        assert "space" not in data
        constants = data.get("constants", {})
        data["places"] *= larger
        for entry in data["infuse"]:
            copies = entry["copies"]
            entry["copies"] = larger * (constants[copies[1:]] if copies in _names(data) else copies)
    return load(path, parse_config(json.dumps(data)))


def _names(data: dict[str, dict[str, int]]) -> set[object]:
    return {f"${name}" for name in data.get("constants", {})}


def outcome(job: tuple[str, int, str]) -> dict[str, float]:
    """What a run ends with, whichever way it is run."""
    program, seed, way = job
    ready = simulation(program, seed)
    ticks = {"nand": 60, "bz_waves": 40, "tsp": 12}[program]
    fired: Counter[str]
    if way == "arrays":
        arrays = Arrays(ready, seed)
        for _ in range(ticks):
            arrays.tick()
        contents, fired = arrays.contents(), arrays.reactions
        assert ready.compartment.masses is not None
        mass = sum(ready.compartment.masses.of(p) * n for p, n in contents.items())
        assert mass == ready.mass  # the engine's copy hasn't moved
    else:
        fired = Counter()
        for _ in range(ticks):
            fired.update(str(enzyme.head) for enzyme, _ in ready.compartment.tick())
        contents = dict(ready.store.largest(10**9))
    found = {f"{name} reactions": float(fired[name]) for name in ready.rules}
    for name in ("wire(0, 1)", "cerium(4)", "bromous_acid()", "spare()"):
        found[name] = sum(n for p, n in contents.items() if str(p) == name)
    for name in ("path", "tour"):
        found[f"{name}(...)"] = sum(n for p, n in contents.items() if p.head == name)
    return found


def compare(program: str, runs: int, pool: ProcessPoolExecutor) -> None:
    """Averages from each way of running it, with standard errors."""
    ways = ("engine", "arrays")
    jobs = [(program, seed + runs * n, way) for n, way in enumerate(ways) for seed in range(runs)]
    found = list(pool.map(outcome, jobs))
    print(f"\n{program}, {runs} runs each{'':<8}" + "".join(f"{way:>20}" for way in ways))
    for name in found[0]:
        row = [[run[name] for run in found[runs * n : runs * (n + 1)]] for n in range(len(ways))]
        if any(map(any, row)):
            cells = [
                f"{statistics.mean(v):,.1f} ({statistics.stdev(v) / sqrt(runs):.1f})" for v in row
            ]
            print(f"  {name:<25}" + "".join(f"{cell:>20}" for cell in cells))


def timing(program: str, larger: int, ticks: int) -> None:
    ready = simulation(program, 1, larger)
    arrays = Arrays(ready, 1)
    particles = len(arrays.kind)
    seconds = []
    for tick in (ready.compartment.tick, arrays.tick):
        start = time.perf_counter()
        for _ in range(ticks):
            tick()
        seconds.append(1000 * (time.perf_counter() - start) / ticks)
    engine, fast = seconds
    print(
        f"  {program:<9} {particles:>8,} particles  {engine:>8.1f}  {fast:>8.1f}"
        f"  {engine / fast:>5.1f} times as fast"
    )


def main() -> None:
    print("Milliseconds per tick, on one core: engine, arrays")
    for program, larger, ticks in (
        ("nand", 1, 100),
        ("nand", 16, 10),
        ("bz_waves", 1, 30),
        ("tsp", 1, 100),
        ("tsp", 16, 40),
    ):
        timing(program, larger, ticks)
    with ProcessPoolExecutor(12) as pool:
        compare("nand", 60, pool)
        compare("bz_waves", 24, pool)
        compare("tsp", 120, pool)


if __name__ == "__main__":
    main()
