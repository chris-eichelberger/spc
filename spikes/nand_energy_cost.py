"""Does NAND still work if computing costs energy, and how fast can it go?

Run with: uv run python spikes/nand_energy_cost.py   (takes about a minute)

Three ways to pay one unit, taken from an energy(1) that light rewinds:

  reaction   every reaction pays
  switch     only a reaction that changes a wire pays
  set        only changing a 0 to a 1 pays, as when a cell spends ATP to add a phosphate

Each is compared with values derived from its rules and the amounts present. For the first two, the
scarcest of enzymes, pairs of wires and wound springs in each place sets the number of reactions.
For the last, that isn't enough: an enzyme whose `when` fails lets go, so another may try the same
wires. So every order of turns in a place is worked out. At a steady state, what is paid equals the
light absorbed.
"""

import json
import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from math import prod, sqrt

import numpy as np
from numpy.typing import NDArray

from spc.config import parse_config
from spc.runner import Simulation

RULES = {
    "free": "enzyme nand(): consume one wire(x) wire(y) emit wire(not (x and y))",
    "reaction": """
enzyme nand():
  consume one  wire(x)  wire(y)
  consume      energy(1)
  emit         wire(not (x and y))  energy(0)
""",
    "switch": """
enzyme nand():
  consume  wire(x)
  keep     wire(y)
  consume  energy(1)
  when     x == (not (x and y))
  emit     wire(x)  energy(1)
  when     1  # otherwise
  emit     wire(not (x and y))  energy(0)
""",
    "set": """
enzyme sets():
  consume  wire(x)
  keep     wire(y)
  consume  energy(1)
  when     x == 0
  emit     wire(1)  energy(0)

enzyme resets():
  consume  wire(x)
  keep     wire(y)
  when     x == 1 and y == 1
  emit     wire(0)
""",
}
CASES = [
    ("free", 0),
    *((cost, light) for cost in ("reaction", "switch") for light in (50, 200, 600, 2000)),
    *(("set", light) for light in (10, 40, 150, 600)),
]
SEEDS = range(18)
WIRES, ENZYMES, SPRINGS = 2000, 1000, 2000
GOLDEN = (sqrt(5) - 1) / 2  # the share of ones where 1 - a = a * a

type Result = tuple[float, float, float]  # share of ones, reactions per tick, heat per tick


def places(cost: str) -> int:
    """Setting and resetting are separate enzymes. In sparse places they compete less."""
    return 3000 if cost == "set" else 300


# --- theory


def exactly(amount: float, volume: int, most: int) -> list[float]:
    """The chance that a place holds 0, 1, 2... of this many particles, each landing at random."""
    chances = [(1 - 1 / volume) ** amount]
    for k in range(most - 1):
        chances.append(chances[-1] * max(amount - k, 0) / (k + 1) / (volume - 1))
    return chances


def at_least(amount: float, volume: int, most: int = 80) -> list[float]:
    """The chance that a place holds at least 0, 1, 2... of them."""
    chances = exactly(amount, volume, most)
    return [max(0.0, 1 - sum(chances[:k])) for k in range(most + 1)]


def scarcest(volume: int, amounts: list[float], pairs_from: float | None = None) -> float:
    """Reactions in a tick, if each needs one of every amount, and perhaps a pair of something."""
    singles = [at_least(n, volume) for n in amounts]
    pairs = [1.0] * 81 if pairs_from is None else at_least(pairs_from, volume)[::2]
    return volume * sum(prod(s[k] for s in singles) * pairs[k] for k in range(1, 41))


def root(rising: Callable[[float], float], low: float, high: float) -> float:
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (low, middle) if rising(middle) > 0 else (middle, high)
    return (low + high) / 2


@cache
def turns(sets: int, resets: int, zeros: int, ones: int, wound: int) -> tuple[float, float]:
    """The average number of settings and resettings in a place, over every order and choice.

    An enzyme picks two of the wires left. If it succeeds, both stay bound for the rest of the tick.
    """
    wires = zeros + ones
    if wires < 2 or not sets + resets:
        return 0, 0
    pairs = wires * (wires - 1)
    a_set, a_reset = sets / (sets + resets), resets / (sets + resets)
    ways = []  # the chance of each, what it sets and resets, and what happens afterwards
    if sets:
        after = sets - 1, resets
        failing = 1.0
        if wound:
            failing = ones / wires
            for other, chance in ((0, zeros * (zeros - 1) / pairs), (1, zeros * ones / pairs)):
                if chance:
                    left = zeros - 2 + other, ones - other, wound - 1
                    ways.append((a_set * chance, 1, 0, turns(*after, *left)))
        ways.append((a_set * failing, 0, 0, turns(*after, zeros, ones, wound)))
    if resets:
        after = sets, resets - 1
        chance = ones * (ones - 1) / pairs
        if chance:
            ways.append((a_reset * chance, 0, 1, turns(*after, zeros, ones - 2, wound)))
        ways.append((a_reset * (1 - chance), 0, 0, turns(*after, zeros, ones, wound)))
    return (
        sum(chance * (now + later[0]) for chance, now, _, later in ways),
        sum(chance * (now + later[1]) for chance, _, now, later in ways),
    )


MOST = 9  # of each kind in a place; averages here are below 1


@cache
def table() -> NDArray[np.float64]:
    """`turns` for every number of each kind."""
    found = np.array([turns(*map(int, held)) for held in np.ndindex((MOST,) * 5)])
    return found.reshape(*(MOST,) * 5, 2)


def setting(volume: int, ones: float, wound: float) -> tuple[float, float]:
    """Settings and resettings in a tick."""
    found = table()
    for amount in (ENZYMES, ENZYMES, WIRES * (1 - ones), WIRES * ones, wound):
        found = np.tensordot(exactly(amount, volume, MOST), found, 1)
    return volume * float(found[0]), volume * float(found[1])


def derived(cost: str, light: int) -> Result:
    volume = places(cost)
    unpaid = scarcest(volume, [ENZYMES], WIRES)
    if cost == "free":
        return GOLDEN, unpaid, 0

    def ones(wound: float) -> float:
        if cost != "set":
            return GOLDEN  # zeros and ones are slowed alike

        def surplus(share: float) -> float:
            sets, resets = setting(volume, share, wound)
            return resets - sets

        return root(surplus, 0, 1)

    def speed(wound: float) -> float:
        if cost == "set":
            return sum(setting(volume, ones(wound), wound))
        return scarcest(volume, [ENZYMES, wound], WIRES)

    def paid(wound: float) -> float:
        # As many are reset, for free, as are set.
        share = {"reaction": 1.0, "switch": 2 * (1 - GOLDEN), "set": 0.5}[cost]
        return share * speed(wound)

    wound = root(
        lambda w: paid(w) - scarcest(volume, [light, SPRINGS - w]),
        1e-6,
        SPRINGS,
    )
    return ones(wound), speed(wound), paid(wound)


# --- measurement


def measure(cost: str, light: int, seed: int) -> Result:
    """Averages over the second half of a run."""
    ticks = 600 if light <= 100 or cost == "set" else 300
    if cost == "set" and light <= 100:
        ticks = 1800  # as few reactions take long to settle
    names = ["sets()", "resets()"] if cost == "set" else ["nand()"]
    config = {
        "enzymes": "nand.spc",
        "seed": seed,
        "ticks": ticks,
        "places": places(cost),
        "conserve_mass": True,
        "conserve_energy": True,
        "light": light,
        "infuse": [
            {"copies": WIRES // 2, "particles": ["wire(0)", "wire(1)"]},
            {"copies": ENZYMES, "particles": names},
            {"copies": 0 if cost == "free" else SPRINGS, "particles": ["energy(1)"]},
        ],
        "observe": [{"name": "ones", "count": "wire(1)"}],
    }
    simulation = Simulation(parse_config(json.dumps(config)), RULES[cost])
    ones, reactions, heat_before = [], 0, 0
    for row in simulation.rows():
        tick = row["tick"] or 0
        if tick == ticks // 2:
            heat_before = simulation.compartment.heat
        elif tick > ticks // 2:
            ones.append(row["ones"] or 0)
            reactions += sum(row[f"{name} reactions"] or 0 for name in simulation.rules)
    heat = simulation.compartment.heat - heat_before
    half = len(ones)
    return statistics.mean(ones) / WIRES, reactions / half, heat / half


def main() -> None:
    with ProcessPoolExecutor(18) as pool:
        jobs = [[pool.submit(measure, *case, seed) for seed in SEEDS] for case in CASES]
        print("Found, with its standard error, then derived.\n")
        print(f"{'pays':9}{'light':>6}{'ones':>22}{'reactions/tick':>26}{'heat/tick':>22}")
        for (cost, light), futures in zip(CASES, jobs, strict=True):
            columns = list(zip(*(future.result() for future in futures), strict=True))
            line = f"{cost:9}{light:6}"
            for values, expected, digits in zip(
                columns, derived(cost, light), (3, 1, 1), strict=True
            ):
                error = statistics.stdev(values) / sqrt(len(values))
                found = f"{statistics.mean(values):.{digits}f} ({error:.{digits + 1}f})"
                line += f"{found:>16}{expected:8.{digits}f}"
            print(line)


if __name__ == "__main__":
    main()
