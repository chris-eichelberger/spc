"""Does the KaiABC clock keep the time that its published rates say it should?

    uv run python spikes/kai_clock.py                 the published equations; a few seconds
    uv run python spikes/kai_clock.py period [runs]   `programs/kai.json` against its rules; minutes
    uv run python spikes/kai_clock.py amounts         other amounts of KaiA and KaiB; minutes

The rates were fitted to experiments by Rust and others (Science 318, 809, 2007), and are taken from
Table S1 of https://arxiv.org/abs/2507.20750, which reprints them. Nothing is fitted here.

  published   their equations, for endless amounts
  program     the same, with KaiA acting by giving KaiC fresh ATP, as in `programs/kai.spc`
  rules       a simulation of the program's rules, turn by turn, with no code of the engines
"""

import itertools
import json
import random
import statistics
import sys
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from spc.config import parse_config
from spc.runner import load

PROGRAM = Path(__file__).parent.parent / "programs/kai.json"
TICK = 0.02  # hours
KAIC, KAIA, HALF = 3.4, 1.3, 0.43  # micromolar; at HALF, free KaiA has half of its full effect

NONE, T, BOTH, S = range(4)  # which sites have a phosphate
SITES = ((0, 0), (1, 0), (1, 1), (0, 1))
RATES = {  # per hour, without KaiA, and what its full effect adds
    (NONE, T): (0, 0.479077),
    (T, NONE): (0.21, 0.0798462),
    (T, BOTH): (0, 0.212923),
    (BOTH, T): (0, 0.173),
    (BOTH, S): (0.31, -0.319385),
    (S, BOTH): (0, 0.505692),
    (S, NONE): (0.11, -0.133077),
    (NONE, S): (0, 0.0532308),
}
SETTLING, EVERY = 40, 10  # hours before measuring, and ticks between measurements

type Series = NDArray[np.float64]


# --- the equations


def phosphorylated(
    *, own_atp: bool, kaia: float = KAIA, half: float = HALF, adding: float = 1, hours: float = 300
) -> Series:
    """The share of KaiC with any phosphate, at each tick. `adding` speeds up the first two steps.

    With `own_atp`, no rate is below zero, and KaiA's effect lags as KaiC swaps and spends ATP.
    """
    without, full = np.zeros((4, 4)), np.zeros((4, 4))
    for (start, end), (basal, effect) in RATES.items():
        rate = basal + effect * (adding if start < end <= BOTH else 1)
        for table, chance in ((without, basal), (full, max(rate, 0) if own_atp else rate)):
            table[end, start] += chance
            table[start, start] -= chance
    swap = 1 / (2 * TICK * KAIC)  # per hour: in every tick, each pair of KaiA meets one KaiC

    def change(state: Series) -> Series:
        amounts, atp = state[:4], state[4]
        free = max(kaia - 2 * KAIC * amounts[S], 0)
        effect = atp if own_atp else free / (half + free)
        moved = (without * (1 - effect) + full * effect) @ amounts
        return np.array([*moved, swap * (free * (1 - atp) - half * atp)])

    state = np.array([1.0, 0, 0, 0, 0])
    found = []
    for _ in range(round(hours / TICK)):
        middle = state + TICK / 2 * change(state)
        state = state + TICK * change(middle)
        found.append(1 - state[NONE])
    return np.array(found)


def periods(series: Sequence[float] | Series, step: float) -> list[float]:
    """Hours between rises through the average. Small wobbles are smoothed and passed over."""
    width = round(3 / step)
    smooth = np.convolve(series, np.ones(width) / width, "valid")
    average, margin = smooth.mean(), smooth.std() / 2
    rises, low = [], False
    for i, value in enumerate(smooth):
        if value < average - margin:
            low = True
        elif value > average + margin and low:
            rises.append(i * step)
            low = False
    return [after - before for before, after in itertools.pairwise(rises)]


def settled_period(series: Series) -> float | None:
    """None if it has stopped swinging."""
    late = series[len(series) // 2 :]
    return statistics.mean(periods(late, TICK)) if np.ptp(late) > 0.02 else None


# --- the program, and its rules alone


def constants() -> dict[str, int]:
    found: dict[str, int] = json.loads(PROGRAM.read_text())["constants"]
    return found


def engine(job: tuple[int, int, dict[str, int]]) -> list[float]:
    """The share with any phosphate, once settled. The job is a seed, ticks, and other constants."""
    seed, ticks, changed = job
    data = json.loads(PROGRAM.read_text())
    data |= {"seed": seed, "ticks": ticks, "observe_every": EVERY}
    data["constants"] |= changed
    rows = list(load(PROGRAM, parse_config(json.dumps(data))).rows())
    return [1 - (row["no phosphate"] or 0) / 1000 for row in rows[round(SETTLING / TICK / EVERY) :]]


class Rules:
    """The rules of `programs/kai.spc`, written out with no code of the engines."""

    def __init__(self, seed: int, given: dict[str, int]) -> None:
        self.rng = random.Random(f"rules {seed}")
        self.kaia, self.kaib = given["kaiA"], given["kaiB"]  # those not trapped
        self.state, self.atp, self.trap = [NONE] * 1000, [0] * 1000, [False] * 1000
        chance = {name: n / 1e6 for name, n in given.items()}
        self.swap, self.spend = chance["swap"], chance["spend"]
        # Where a KaiC goes, and how often, given its state and whether its neighbour has ATP
        self.steps: dict[tuple[int, int], list[tuple[int, float]]] = {
            (NONE, 0): [],
            (NONE, 1): [(T, chance["none_to_t"]), (S, chance["none_to_s"])],
            (T, 0): [(NONE, chance["t_to_none"])],
            (T, 1): [(BOTH, chance["t_to_both"]), (NONE, chance["t_to_none_atp"])],
            (BOTH, 0): [(S, chance["both_to_s"])],
            (BOTH, 1): [(T, chance["both_to_t"])],
            (S, 0): [(NONE, chance["s_to_none"])],
            (S, 1): [(BOTH, chance["s_to_both"])],
        }

    def tick(self) -> None:
        places: list[tuple[list[int], list[str], list[str]]] = [([], [], []) for _ in range(100)]
        for one in range(1000):
            places[int(self.rng.random() * 100)][0].append(one)
        for i in range(self.kaia):
            places[int(self.rng.random() * 100)][1].append(f"A{i}")
        for i in range(self.kaib):
            places[int(self.rng.random() * 100)][2].append(f"B{i}")
        for ring, kaia, kaib in places:
            self.react(ring, kaia, kaib)

    def react(self, ring: list[int], kaia: list[str], kaib: list[str]) -> None:
        """Each takes a turn, in random order, unless something has used it already."""
        turns: list[int | str] = [*ring, *kaia, *kaib]
        self.rng.shuffle(turns)
        used: set[int | str] = set()
        for turn in turns:
            if turn in used:
                continue
            if isinstance(turn, int):
                others = [one for one in ring if one not in used and one != turn]
                if others and self.act(turn, other := self.rng.choice(others)):
                    used |= {turn, other}
            elif turn[0] == "A":
                others = [one for one in ring if one not in used]
                if others:
                    other = self.rng.choice(others)
                    if not self.atp[other] and self.rng.random() < self.swap:
                        self.atp[other] = 1
                        used |= {turn, other}
            else:
                last = [
                    one
                    for one in ring
                    if self.state[one] == S and not self.trap[one] and one not in used
                ]
                free_a = [one for one in kaia if one not in used]
                free_b = [one for one in kaib if one not in used and one != turn]
                if last and free_a and free_b:
                    other = self.rng.choice(last)
                    self.trap[other] = True
                    self.kaia, self.kaib = self.kaia - 1, self.kaib - 1
                    used |= {turn, other, self.rng.choice(free_a), self.rng.choice(free_b)}

    def act(self, one: int, other: int) -> bool:
        """What a KaiC does to its neighbour, if anything."""
        if self.trap[other] and self.state[other] != S:
            self.trap[other] = False
            self.kaia, self.kaib = self.kaia + 1, self.kaib + 1
            return True
        for end, odds in self.steps[self.state[other], self.atp[one]]:
            if self.rng.random() < odds:
                self.state[other] = end
                return True
        if self.atp[other] and self.rng.random() < self.spend:
            self.atp[other] = 0
            return True
        return False


def rules_alone(job: tuple[int, int, dict[str, int]]) -> list[float]:
    """The same as `engine`, from the rules alone."""
    seed, ticks, changed = job
    rules = Rules(seed, constants() | changed)
    found = []
    for tick in range(1, ticks + 1):
        rules.tick()
        if tick % EVERY == 0 and tick * TICK >= SETTLING:
            found.append(1 - rules.state.count(NONE) / 1000)
    return found


def swing(series: Sequence[float] | Series) -> float:
    """From trough to peak, if the series is a smooth wave with this much spread."""
    return float(np.std(series)) * 2 * sqrt(2)


def main(what: str = "published", runs: str = "36") -> None:
    if what == "published":
        print("Hours in a cycle   reported  published   program")
        for name, paper, changed in (
            ("as they are", "21", {}),
            ("adding at 0.56", "30", {"adding": 0.56}),
            ("adding at 1.5", "17", {"adding": 1.5}),
            ("half at 0.35", "24", {"half": 0.35}),
            ("half at 0.60", "18", {"half": 0.60}),
        ):
            found = [
                settled_period(phosphorylated(own_atp=own_atp, hours=600, **changed))
                for own_atp in (False, True)
            ]
            shown = "".join(f"{'stops' if n is None else f'{n:.1f}':>11}" for n in found)
            print(f"  {name:<16}{paper:>11}{shown}")
        return
    with ProcessPoolExecutor(18) as pool:
        if what == "period":
            print("Hours in a cycle, its standard error, and how much single cycles vary")
            for measure in (engine, rules_alone):
                series = pool.map(measure, [(seed, 11_000, {}) for seed in range(int(runs))])
                cycles = [periods(one, TICK * EVERY) for one in series]
                together = [cycle for one in cycles for cycle in one]
                error = statistics.stdev(map(statistics.mean, cycles)) / sqrt(len(cycles))
                print(
                    f"  {measure.__name__:<12}{statistics.mean(together):>6.2f} ({error:.2f})"
                    f"{statistics.stdev(together):>6.1f}   {len(together)} cycles",
                    flush=True,
                )
            return
        print("  KaiA  KaiB   equations: swing, hours    engine: swing (standard error), hours")
        cases = [(a, 3.5) for a in (0.6, 0.8, 1.0, 1.3, 1.5, 1.8, 2.6)] + [(1.3, 0.5), (1.3, 0)]
        for kaia, kaib in cases:
            changed = {"kaiA": round(500 * kaia / KAIC), "kaiB": round(1000 * kaib / KAIC)}
            runs_of = list(pool.map(engine, [(seed, 6000, changed) for seed in range(9)]))
            values = [swing(one) for one in runs_of]
            error = statistics.stdev(values) / 3
            hours = [n for one in runs_of for n in periods(one, TICK * EVERY)]
            expected = "-"
            if kaib == 3.5:
                ideal = phosphorylated(own_atp=True, kaia=kaia, hours=600)
                period = settled_period(ideal)
                expected = (
                    "stops"
                    if period is None
                    else f"{swing(ideal[len(ideal) // 2 :]):.2f}, {period:.1f}"
                )
            print(
                f"  {kaia:>4}  {kaib:>4}   {expected:>24}    {statistics.mean(values):>18.2f} "
                f"({error:.2f}), {statistics.mean(hours):.1f}",
                flush=True,
            )


if __name__ == "__main__":
    main(*sys.argv[1:])
