"""Does NAND still work if computing costs energy, and how fast can it go?

Run with: uv run python spikes/nand_energy_cost.py   (takes about a minute and a half)

Three ways to pay one unit, taken from an energy(1) that light rewinds:

  reaction   every reaction pays
  switch     only a reaction that changes a wire pays
  set        only changing a 0 to a 1 pays, as when a cell spends ATP to add a phosphate

Each is compared with values derived from its rules and the amounts present. In each place, the
scarcest of enzymes, pairs of wires and wound springs sets the number of reactions. At a steady
state, what is paid equals the light absorbed.
"""

import json
import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from math import exp, prod, sqrt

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
SEEDS = range(6)
WIRES, ENZYMES, SPRINGS = 2000, 1000, 2000
GOLDEN = (sqrt(5) - 1) / 2  # the share of ones where 1 - a = a * a

type Result = tuple[float, float, float]  # share of ones, reactions per tick, heat per tick


def places(cost: str) -> int:
    """Setting and resetting are separate enzymes. In sparse places they compete less."""
    return 3000 if cost == "set" else 300


# --- theory


def at_least(average: float, most: int = 80) -> list[float]:
    """The chance that a place holds at least 0, 1, 2... of something."""
    chances, term, total = [1.0], exp(-average), 0.0
    for k in range(most):
        total += term
        chances.append(max(0.0, 1 - total))
        term *= average / (k + 1)
    return chances


def scarcest(volume: int, amounts: list[float], pairs_from: float | None = None) -> float:
    """Reactions in a tick, if each needs one of every amount, and perhaps a pair of something."""
    singles = [at_least(n / volume) for n in amounts]
    pairs = [1.0] * 81 if pairs_from is None else at_least(pairs_from / volume)[::2]
    return volume * sum(prod(s[k] for s in singles) * pairs[k] for k in range(1, 41))


def root(rising: Callable[[float], float], low: float, high: float) -> float:
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (low, middle) if rising(middle) > 0 else (middle, high)
    return (low + high) / 2


def derived(cost: str, light: int) -> Result:
    volume = places(cost)
    unpaid = scarcest(volume, [ENZYMES], WIRES)
    if cost == "free":
        return GOLDEN, unpaid, 0

    def speed(wound: float) -> float:
        return scarcest(volume, [ENZYMES, wound], WIRES)

    def ones(wound: float) -> float:
        if cost != "set":
            return GOLDEN  # zeros and ones are slowed alike
        found = speed(wound) / unpaid  # the chance of finding energy: found * (1 - a) = a * a
        return (sqrt(found * found + 4 * found) - found) / 2

    def paid(wound: float) -> float:
        share = {"reaction": 1.0, "switch": 2 * (1 - GOLDEN), "set": 1 - ones(wound)}[cost]
        return share * speed(wound)

    wound = root(
        lambda w: paid(w) - scarcest(volume, [light, SPRINGS - w]),
        1e-6,
        SPRINGS,
    )
    # As many are reset, for free, as are set.
    reactions = 2 * paid(wound) if cost == "set" else speed(wound)
    return ones(wound), reactions, paid(wound)


# --- measurement


def measure(cost: str, light: int, seed: int) -> Result:
    """Averages over the second half of a run."""
    ticks = 600 if light <= 100 or cost == "set" else 300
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
