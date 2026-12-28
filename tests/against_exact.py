"""Compares an engine with the exact chances in `exact.py`, for one tick."""

import math
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import exact

from spc.engine import Compartment, Engine, Limits
from spc.fast import FastCompartment
from spc.language import parse_particle, parse_program
from spc.mass import Masses
from spc.protein import Protein
from spc.reactions import DEFAULT_TRIES
from spc.rules import Rule
from spc.space import Chances, Connected, Layout
from spc.storage import ExactCounts


@dataclass(frozen=True)
class Case:
    """What is in each place at the start of a tick, and the rules there."""

    source: str
    start: Mapping[str, int]
    conserve_mass: bool = False
    conserve_energy: bool = False
    light: int = 0  # packets for each place, on average
    tries: int = DEFAULT_TRIES  # the exact chances are for no limit

    @property
    def rules(self) -> dict[str, Rule]:
        return parse_program(self.source)

    @property
    def world(self) -> exact.World:
        masses = Masses(self.rules) if self.conserve_mass else None
        return exact.World(self.rules, masses, self.conserve_energy)

    def particles(self) -> list[Protein]:
        rules = self.rules
        return [parse_particle(text, rules) for text, n in self.start.items() for _ in range(n)]

    def expected(self, places: int) -> dict[exact.Result, float]:
        packets = self.light * places
        light = {  # lands in this place, out of all of them
            n: math.comb(packets, n) * places**-n * (1 - 1 / places) ** (packets - n)
            for n in range(12 * self.light + 1)
        }
        return exact.tick(self.world, self.particles(), light)


def make(name: str, case: Case, places: int, seed: int) -> Engine:
    """Many separate places, all starting with the same contents."""
    rules = case.rules
    space = Connected(Layout(places), Chances(0), ExactCounts)
    masses = Masses(rules) if case.conserve_mass else None
    light = case.light * places
    limits = Limits(tries=case.tries)
    energy = case.conserve_energy
    made: Engine
    if name == "fast":
        made = FastCompartment(
            rules, space, seed, limits, masses, conserve_energy=energy, light=light
        )
    else:
        made = Compartment(
            rules,
            space,
            random.Random(seed),
            limits,
            masses=masses,
            conserve_energy=energy,
            light=light,
        )
    for particle, copies in Counter(case.particles()).items():
        for place in range(places):
            made.add(particle, copies, among=[place])
    return made


def contents(made: Engine, places: int) -> list[exact.Bag]:
    found: list[Counter[Protein]] = [Counter() for _ in range(places)]
    for particle, _ in made.store.largest(10**9):
        for place, n in enumerate(made.by_place(particle.__eq__)):
            found[place][particle] += n
    return [exact.bag(counts) for counts in found]


def excess(found: Mapping[exact.Bag, int], chances: Mapping[exact.Bag, float]) -> float:
    """How far the results are from what was expected, in standard deviations.

    That is a chi-squared test, given as the equally unlikely value of a normal distribution
    (Wilson and Hilferty). Results expected fewer than 5 times are counted together.
    """
    if not found.keys() <= {result for result, chance in chances.items() if chance > 1e-12}:
        return math.inf  # something impossible happened
    total = sum(found.values())
    rare_found = rare_expected = squares = 0.0
    kinds = 0
    for result, chance in chances.items():
        expected, n = chance * total, found.get(result, 0)
        if expected < 5:
            rare_expected += expected
            rare_found += n
        else:
            squares += (n - expected) ** 2 / expected
            kinds += 1
    if rare_expected >= 5:
        squares += (rare_found - rare_expected) ** 2 / rare_expected
        kinds += 1
    freedom = kinds - 1
    if freedom < 1:
        return 0.0
    spread = 2 / (9 * freedom)
    return (math.cbrt(squares / freedom) - (1 - spread)) / math.sqrt(spread)


def disagreement(name: str, case: Case, places: int, seed: int) -> dict[str, float]:
    """How far an engine is from the exact chances, in standard deviations, for each measurement."""
    results = case.expected(places)
    assert math.isclose(sum(results.values()), 1, abs_tol=1e-6)
    chances: dict[exact.Bag, float] = {}
    for result, p in results.items():
        chances[result.contents] = chances.get(result.contents, 0.0) + p
    made = make(name, case, places, seed)
    fired = made.advance()
    found = {"contents": excess(Counter(contents(made, places)), chances)}
    totals: list[tuple[str, int, Sequence[tuple[float, int]]]] = [
        (f"{rule} reactions", fired[rule], [(p, dict(r.reactions).get(rule, 0)) for r, p in items])
        for items in [list(results.items())]
        for rule in case.rules
    ]
    totals.append(("heat", made.heat, [(p, r.heat) for r, p in results.items()]))
    totals.append(("absorbed", made.absorbed, [(p, r.absorbed) for r, p in results.items()]))
    for what, total, expected in totals:
        mean = sum(p * n for p, n in expected)
        spread = math.sqrt(places * max(sum(p * (n - mean) ** 2 for p, n in expected), 0))
        off = abs(total - places * mean)
        found[what] = off / spread if spread > 1e-4 else (math.inf if off > 0.01 else 0.0)
    return found
