"""How much mass do NAND, Fibonacci and TSP create and destroy?

Run with: uv run python spikes/mass_comparison.py

Every element of a particle is a motif with one fixed mass, and a particle weighs what its elements
do. An enzyme's elements are those of its whole rule, plus its parameters. Two ways to count an
integer are compared:

  whole   one element, whatever its value: a register that changes shape, not size
  bits    one element for the integer, and one more for each bit that is set, as in 2009
"""

import dataclasses
import statistics
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from spc.config import parse_config
from spc.engine import Compartment
from spc.protein import Protein
from spc.rules import Binding, Equals, Literal, Outcome, Rule
from spc.runner import Simulation, load

ROOT = Path(__file__).parent.parent
READINGS = ("whole", "bits")
SEEDS = range(20)
INTEGER, BIT = "integer", "set bit"

type Elements = Counter[str]  # how many of each kind of element


def integer(value: int, reading: str) -> Elements:
    return Counter({INTEGER: 1, BIT: value.bit_count() if reading == "bits" else 0})


@cache
def elements(particle: Protein, reading: str) -> Elements:
    """What a data particle is made of."""
    if isinstance(particle.head, int):
        return integer(particle.head, reading)
    found = Counter({particle.head: 1})
    for child in particle.children:
        found.update(elements(child, reading))
    return found


def instructions(part: object, reading: str) -> int:
    """How many elements a rule has. Each keyword, operator, name, label and integer is one."""
    match part:
        case Literal(value):
            return integer(value, reading).total()
        case Equals(expr):
            return instructions(expr, reading)
        case Outcome(when, emit, release):
            keywords = (when is not None) + bool(emit) + release
            return keywords + instructions((when, *emit), reading)
        case Rule():
            return 1 + instructions((part.bindings, part.outcomes, part.hold), reading)
        case Binding(_, patterns):
            return 1 + instructions(patterns, reading)
        case tuple():
            return sum(instructions(p, reading) for p in part)
    if not dataclasses.is_dataclass(part):
        return 0  # a missing `when`, or the text of a name or an operator
    inside = tuple(getattr(part, field.name) for field in dataclasses.fields(part))
    return 1 + instructions(inside, reading)


def start(name: str, seed: int) -> Simulation:
    """The program as it was before it conserved mass, to see what it would lose."""
    path = ROOT / f"programs/{name}.json"
    config = parse_config(path.read_text())
    infuse = [i for i in config.infuse if i.particles != ["spare()"]]
    changes = {"seed": seed, "conserve_mass": False, "masses": {}, "infuse": infuse}
    changes["engine"] = "reference"
    return load(path, config.model_copy(update=changes))


@dataclasses.dataclass
class Result:
    """Data only: none of these programs makes or destroys an enzyme."""

    series: list[int]  # total mass at each tick, if every element weighs 1
    created: int = 0
    destroyed: int = 0
    changes: dict[str, Counter[tuple[tuple[str, int], ...]]] = dataclasses.field(
        default_factory=dict
    )  # for each enzyme, how each kind of element changed, and how often
    first: Elements = dataclasses.field(default_factory=Counter)
    last: Elements = dataclasses.field(default_factory=Counter)


def contents(simulation: Simulation, reading: str) -> Elements:
    found: Elements = Counter()
    for particle, copies in simulation.store.largest(10**9):
        if particle.head not in simulation.rules:
            for kind, n in elements(particle, reading).items():
                found[kind] += n * copies
    return found


def measure(name: str, reading: str, seed: int) -> Result:
    simulation = start(name, seed)
    first = contents(simulation, reading)
    result = Result([first.total()], first=first)
    compartment = simulation.compartment
    assert isinstance(compartment, Compartment)  # which can say what each reaction did
    for _ in range(simulation.config.ticks):
        total = result.series[-1]
        for enzyme, reaction in compartment.tick():
            assert not any(p.head in simulation.rules for p in reaction.consumed + reaction.emitted)
            change: Elements = Counter()
            for particle in reaction.emitted:
                change.update(elements(particle, reading))
            for particle in reaction.consumed:
                change.subtract(elements(particle, reading))
            net = change.total()
            total += net
            result.created += max(net, 0)
            result.destroyed += max(-net, 0)
            key = tuple(sorted((kind, n) for kind, n in change.items() if n))
            result.changes.setdefault(str(enzyme.head), Counter())[key] += 1
        result.series.append(total)
    result.last = contents(simulation, reading)
    assert result.last.total() == result.series[-1]  # the books balance
    return result


def report(name: str, reading: str, results: list[Result]) -> None:
    def mean(values: list[int]) -> str:
        return f"{statistics.mean(values):,.0f}"

    print(f"\n{name}, {reading}: average of {len(results)} runs, if every element weighs 1")
    print(f"  start {mean([r.series[0] for r in results])}", end="")
    print(f"  highest {mean([max(r.series) for r in results])}", end="")
    print(f"  lowest {mean([min(r.series) for r in results])}", end="")
    print(f"  end {mean([r.series[-1] for r in results])}", end="")
    print(f"  created {mean([r.created for r in results])}", end="")
    print(f"  destroyed {mean([r.destroyed for r in results])}")
    merged: dict[str, Counter[tuple[tuple[str, int], ...]]] = {}
    for result in results:
        for enzyme, changes in result.changes.items():
            merged.setdefault(enzyme, Counter()).update(changes)
    for enzyme, changes in merged.items():
        balanced = changes[()] / changes.total()
        nets = {sum(n for _, n in key) for key in changes}
        print(f"  {enzyme}: {balanced:.0%} of reactions balance, {len(changes)} kinds of change, "
              f"net {min(nets):+} to {max(nets):+}")  # fmt: skip
        for key, times in changes.most_common(3):
            shown = ", ".join(f"{n:+} {kind}" for kind, n in key) or "no change"
            print(f"      {times / len(results):7.0f} per run: {shown}")


def main() -> None:
    names = ("nand", "fibonacci", "tsp")
    print("Elements in one enzyme, with its parameters (whole / bits), against its data")
    for name in names:
        simulation = start(name, 0)
        for enzyme, copies in simulation.store.largest(10**9):
            if (rule := simulation.rules.get(str(enzyme.head))) is not None:
                weights = [
                    instructions(rule, reading)
                    + sum(elements(p, reading).total() for p in enzyme.children)
                    for reading in READINGS
                ]
                print(f"  {name}: {enzyme} {weights[0]} / {weights[1]}, {copies} copies")
    jobs = [(name, reading, seed) for name in names for reading in READINGS for seed in SEEDS]
    with ProcessPoolExecutor(12) as pool:
        results = dict(zip(jobs, pool.map(measure, *zip(*jobs, strict=True)), strict=True))
    for name in names:
        for reading in READINGS:
            report(name, reading, [results[name, reading, seed] for seed in SEEDS])

    # Derived by hand from the rules, for `whole` with every element weighing 1.
    for seed in SEEDS:
        fibonacci, tsp = results["fibonacci", "whole", seed], results["tsp", "whole", seed]
        # Each query(5) takes 7 splits (+4 each), 7 joins (-5) and 8 easy answers (+1).
        assert (fibonacci.created, fibonacci.destroyed) == (100 * (7 * 4 + 8), 100 * 7 * 5)
        # If a query weighs as much as an answer and an integer, the end weighs what the start did.
        masses = {"query": 2, "answer": 1, "sum": 1, INTEGER: 1}
        before, after = (
            sum(masses[kind] * n for kind, n in made_of.items() if n)
            for made_of in (fibonacci.first, fibonacci.last)
        )
        assert before == after == 300
        # Each of 500 paths gains four cities, then drops `visited` and `first`; most tours then go.
        assert tsp.created == 500 * 4
        assert tsp.destroyed == 500 * 2 + 7 * (500 - tsp.last["tour"])
        assert all(change == () for change in results["nand", "whole", seed].changes["nand"])
    print("\nHand-derived totals: all agree")


if __name__ == "__main__":
    main()
