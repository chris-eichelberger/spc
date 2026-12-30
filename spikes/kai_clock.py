"""Does the KaiABC clock keep the time that its published rates say it should?

    uv run python spikes/kai_clock.py                 the equations; about a minute
    uv run python spikes/kai_clock.py period [runs]   `programs/kai.json` against its rules; minutes
    uv run python spikes/kai_clock.py amounts         other amounts of KaiA and KaiB; minutes
    uv run python spikes/kai_clock.py closed          no light, so the ATP runs out

The rates were fitted to experiments by Rust and others (Science 318, 809, 2007), and are taken from
Table S1 of https://arxiv.org/abs/2507.20750, which reprints them. Nothing is fitted here.

  published   their equations, for endless amounts
  program     equations for the rules of `programs/kai.spc`, where KaiA acts by giving KaiC fresh
              ATP, KaiB waits for its second part (CI), and energy is kept account of
  rules       a simulation of those rules, turn by turn, with no code of the engines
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
KAIC, KAIA, KAIB, HALF = (
    3.4,
    1.3,
    3.5,
    0.43,
)  # micromolar; at HALF, free KaiA has half of its full effect
SWAP = 0.25  # the chance that a KaiC swaps its ATP or ADP on meeting KaiA; a free choice
CI = 10  # ATP burned in a day by the second part of a KaiC, measured without KaiB
REFILL = (
    5  # per hour, for new ATP in that part; also free, but quick beside the 2.4 hours of a turn
)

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


def published(
    *, kaia: float = KAIA, half: float = HALF, adding: float = 1, hours: float = 300
) -> Series:
    """The share of KaiC with a phosphate, at each tick. `adding` speeds up the first two steps."""
    without, full = np.zeros((4, 4)), np.zeros((4, 4))
    for (start, end), (basal, effect) in RATES.items():
        rate = basal + effect * (adding if start < end <= BOTH else 1)
        for table, chance in ((without, basal), (full, rate)):
            table[end, start] += chance
            table[start, start] -= chance

    def change(amounts: Series) -> Series:
        free = max(kaia - 2 * KAIC * amounts[S], 0)
        effect = free / (half + free)
        moved: Series = (without * (1 - effect) + full * effect) @ amounts
        return moved

    amounts = np.array([1.0, 0, 0, 0])
    found = []
    for _ in range(round(hours / TICK)):
        amounts = amounts + TICK * change(amounts + TICK / 2 * change(amounts))
        found.append(1 - amounts[NONE])
    return np.array(found)


ADDING = {(NONE, T), (T, BOTH), (S, BOTH), (NONE, S)}  # the steps that add a phosphate


def program(
    *,
    kaia: float = KAIA,
    half: float = HALF,
    adding: float = 1,
    swap: float = SWAP,
    atp: float = 1,
    kaib: float = KAIB,
    ci: float = CI,
    refill: float = REFILL,
    water: float | None = None,
    hours: float = 300,
) -> tuple[Series, Series]:
    """The same for the rules of the program, and the ATP that a KaiC burns in a day.

    The share of ATP in the water is `atp`. It stays there, unless there is only this much `water`,
    in ATP and ADP for each KaiC, and no light.
    """
    # The second part of a KaiC is closed with ATP, open with ADP, or bound to KaiB. For each of
    # these, first come the KaiC with ADP in the first part, in four states, and then with ATP.
    moves, lost = np.zeros((24, 24)), np.zeros(24)

    def move(start: int, end: int, rate: float) -> None:
        moves[end, start] += rate
        moves[start, start] -= rate

    for (start, end), (basal, effect) in RATES.items():
        full = max(basal + effect * (adding if start < end <= BOTH else 1), 0)
        adds = (start, end) in ADDING
        for part, (has, rate) in itertools.product((0, 8, 16), ((0, basal), (1, full))):
            after = 8 if part == 16 and end in (NONE, T) else part  # KaiB lets go
            move(start + 4 * has + part, end + (0 if adds else 4) + after, rate)
            if has and not adds:
                lost[start + 4 + part] = lost[start + 4 + part] + rate
    opening = 1 / (24 / ci - 1 / refill) if ci else 0  # so that whole turns take 24 / ci
    for one in range(8):
        move(one, one + 8, opening)
    lost[:8] += opening
    meeting = swap / (2 * TICK * KAIC)  # per hour, for each micromolar of KaiA
    burn = meeting * half
    spent = np.array([one for one in range(24) if one % 8 < 4])
    fresh = spent + 4
    lost[fresh] += burn
    opened = np.arange(8, 16)
    ready = np.array([8 + BOTH, 8 + S, 12 + BOTH, 12 + S])

    def change(state: Series) -> Series:
        amounts, share = state[:24], state[24]
        meets = meeting * max(kaia - 2 * KAIC * (amounts[16 + S] + amounts[20 + S]), 0)
        gains = meets * share * amounts[spent]
        returns = (meets * (1 - share)) * amounts[fresh]
        found = moves @ amounts
        found[spent] += returns + burn * amounts[fresh] - gains
        found[fresh] += gains - returns - burn * amounts[fresh]
        filled = refill * share * amounts[opened]
        found[opened] -= filled
        found[opened - 8] += filled
        # KaiB finds an open KaiC in about a tick, while there is plenty.
        loose = max(kaib - KAIC * amounts[16:].sum(), 0) / KAIB
        binds = loose / TICK * amounts[ready]
        found[ready] -= binds
        found[ready + 8] += binds
        taken = 0 if water is None else (gains.sum() - returns.sum() + filled.sum()) / water
        return np.array([*found, -taken])

    state = np.zeros(25)
    state[NONE], state[24] = 1, atp
    phosphate, burned = [], []
    for _ in range(round(hours / TICK)):
        state = state + TICK * change(state + TICK / 2 * change(state))
        phosphate.append(1 - state[NONE:24:4].sum())
        burned.append(24 * (lost @ state[:24]))
    return np.array(phosphate), np.array(burned)


def direct(*, atp: float, second: bool, only_adding: bool, hours: float = 600) -> Series:
    """The published effect of KaiA, with no account of ATP, to see why a shortage stops the clock.

    ADP weakens the whole effect of KaiA, or `only_adding`, its effect on the steps that add a
    phosphate. KaiB waits for the `second` part of KaiC, or binds at once.
    """
    without, full = np.zeros((12, 12)), np.zeros((12, 12))
    for (start, end), (basal, effect) in RATES.items():
        weakened = atp if (start, end) in ADDING or not only_adding else 1
        for part in (0, 4, 8):  # closed, open, and bound to KaiB, as in `program`
            after = 4 if part == 8 and end in (NONE, T) else part
            for table, rate in ((without, basal), (full, max(basal + effect * weakened, 0))):
                table[after + end, part + start] += rate
                table[part + start, part + start] -= rate
    opening = 1 / (24 / CI - 1 / REFILL)

    def change(amounts: Series) -> Series:
        holding = amounts[8 + S] if second else amounts[S::4].sum()
        free = max(KAIA - 2 * KAIC * holding, 0)
        effect = free / (HALF + free)
        found: Series = (without * (1 - effect) + full * effect) @ amounts
        if second:
            turned = REFILL * amounts[4:8] - opening * amounts[:4]
            found[:4] += turned
            found[4:8] -= turned
            loose = max(KAIB - KAIC * amounts[8:].sum(), 0) / KAIB
            binds = loose / TICK * amounts[[4 + BOTH, 4 + S]]
            found[[4 + BOTH, 4 + S]] -= binds
            found[[8 + BOTH, 8 + S]] += binds
        return found

    amounts = np.zeros(12)
    amounts[NONE] = 1
    phosphate = []
    for _ in range(round(hours / TICK)):
        amounts = amounts + TICK * change(amounts + TICK / 2 * change(amounts))
        phosphate.append(1 - amounts[NONE::4].sum())
    return np.array(phosphate)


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


type Job = tuple[int, int, dict[str, int]]  # a seed, ticks, and other constants
type Run = tuple[list[float], float]  # the share with any phosphate, and ATP burned in a day


def engine(job: Job) -> Run:
    """Both once settled, unless light is changed, which is followed from the start."""
    seed, ticks, changed = job
    data = json.loads(PROGRAM.read_text())
    data |= {"seed": seed, "ticks": ticks, "observe_every": EVERY}
    data["constants"] |= changed
    simulation = load(PROGRAM, parse_config(json.dumps(data)))
    start = 0 if "light" in changed else round(SETTLING / TICK)
    shares, before = [], 0
    for row in simulation.rows():
        tick = row["tick"] or 0
        if tick == start:
            before = simulation.compartment.heat
        if tick >= start:
            shares.append(1 - (row["no phosphate"] or 0) / 1000)
    days = (ticks - start) * TICK / 24
    return shares, (simulation.compartment.heat - before) / 1000 / days


class Rules:
    """The rules of `programs/kai.spc`, written out with no code of the engines."""

    def __init__(self, seed: int, given: dict[str, int]) -> None:
        self.rng = random.Random(f"rules {seed}")
        self.kaia, self.kaib = given["kaiA"], given["kaiB"]  # those not trapped
        self.state, self.atp, self.ci = [NONE] * 1000, [0] * 1000, [1] * 1000
        self.held = [""] * 1000  # and then "B", and then "BA"
        chance = {name: n / 1e6 for name, n in given.items()}
        self.swap, self.burn = chance["swap"], chance["burn"]
        self.ci_burn, self.ci_refill = chance["ci_burn"], chance["ci_refill"]
        self.water = [1] * given["atp"]  # ATP and ADP
        self.light = given["light"]
        self.heat = 0
        # Where a KaiC goes, and how often, given its state and whether it has ATP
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
        places: list[tuple[list[int], list[str], list[str], list[int]]] = [
            ([], [], [], []) for _ in range(100)
        ]
        for one in range(1000):
            places[int(self.rng.random() * 100)][0].append(one)
        for i in range(self.kaia):
            places[int(self.rng.random() * 100)][1].append(f"A{i}")
        for i in range(self.kaib):
            places[int(self.rng.random() * 100)][2].append(f"B{i}")
        for i in range(len(self.water)):
            places[int(self.rng.random() * 100)][3].append(i)
        packets = [0] * 100
        for _ in range(self.light):
            packets[int(self.rng.random() * 100)] += 1
        for (ring, kaia, kaib, water), light in zip(places, packets, strict=True):
            swapped = self.react(ring, kaia, kaib, water)
            for spent in [i for i in water if not self.water[i] and i not in swapped][:light]:
                self.water[spent] = 1

    def react(
        self, ring: list[int], kaia: list[str], kaib: list[str], water: list[int]
    ) -> set[int]:
        """Each takes a turn, in random order, unless something has used it already.

        Returns which ATP and ADP in the water were swapped.
        """
        swapped: set[int] = set()
        turns: list[int | str] = [*ring, *kaia, *kaib]
        self.rng.shuffle(turns)
        used: set[int | str] = set()
        for turn in turns:
            if turn in used:
                continue
            if isinstance(turn, int):
                others = [one for one in ring if one not in used and one != turn]
                loose = [i for i in water if i not in swapped]
                if others and loose:
                    other, near = self.rng.choice(others), self.rng.choice(loose)
                    if self.act(other, near):
                        used |= {turn, other}
                        swapped.add(near)
            elif turn[0] == "A":
                others = [one for one in ring if one not in used]
                loose = [i for i in water if i not in swapped]
                if others and loose:
                    other, new = self.rng.choice(others), self.rng.choice(loose)
                    if self.atp[other] != self.water[new] and self.rng.random() < self.swap:
                        self.atp[other], self.water[new] = self.water[new], self.atp[other]
                        used |= {turn, other}
                        swapped.add(new)
            else:
                free = {
                    "": [one for one in kaib if one not in used and one != turn],
                    "B": [one for one in kaia if one not in used],
                    "BA": [],
                }
                fits = [
                    one
                    for one in ring
                    if one not in used
                    and self.state[one] in (BOTH, S)
                    and not self.ci[one]
                    and free[self.held[one]]
                ]
                if fits:
                    other = self.rng.choice(fits)
                    if self.held[other] == "B" and self.state[other] != S:
                        continue
                    used |= {turn, other, self.rng.choice(free[self.held[other]])}
                    if self.held[other]:
                        self.kaia -= 1
                    else:
                        self.kaib -= 1
                    self.held[other] = "BA" if self.held[other] else "B"
        return swapped

    def act(self, other: int, near: int) -> bool:
        """What a KaiC does to its neighbour, if anything, with this ATP or ADP from the water."""
        start, atp, held = self.state[other], self.atp[other], self.held[other]
        keeps = {NONE: "", T: "", BOTH: "B", S: "BA"}[start]
        if len(held) > len(keeps):
            self.held[other] = keeps
            self.kaia += held == "BA"
            self.kaib += not keeps
            return True
        for end, odds in self.steps[start, atp]:
            if self.rng.random() < odds:
                self.state[other] = end
                adds = (start, end) in ADDING
                self.atp[other] = 0 if adds else 1
                self.heat += atp and not adds
                return True
        if atp and self.rng.random() < self.burn:
            self.atp[other] = 0
            self.heat += 1
            return True
        if self.ci[other]:
            if self.rng.random() < self.ci_burn:
                self.ci[other] = 0
                self.heat += 1
                return True
        elif self.water[near] and not held and self.rng.random() < self.ci_refill:
            self.ci[other], self.water[near] = 1, 0
            return True
        return False


def rules_alone(job: Job) -> Run:
    """The same as `engine`, from the rules alone."""
    seed, ticks, changed = job
    rules = Rules(seed, constants() | changed)
    start = 0 if "light" in changed else round(SETTLING / TICK)
    shares, before = [], 0
    for tick in range(ticks + 1):
        if tick:
            rules.tick()
        if tick == start:
            before = rules.heat
        if tick >= start and tick % EVERY == 0:
            shares.append(1 - rules.state.count(NONE) / 1000)
    return shares, (rules.heat - before) / 1000 / ((ticks - start) * TICK / 24)


def swing(series: Sequence[float] | Series) -> float:
    """From trough to peak, if the series is a smooth wave with this much spread."""
    return float(np.std(series)) * 2 * sqrt(2)


def shown(solved: tuple[Series, Series]) -> str:
    phosphate, burned = solved
    period = settled_period(phosphate)
    late = len(phosphate) // 2
    clock = "stops" if period is None else f"{swing(phosphate[late:]):.2f}, {period:.1f}"
    return f"{clock:>12}{burned[late:].mean():>8.1f}"


def equations() -> None:
    print("Hours in a cycle  reported  published   program")
    for name, reported, changed in (
        ("as they are", 21, {}),
        ("adding at 0.56", 30, {"adding": 0.56}),
        ("adding at 1.5", 17, {"adding": 1.5}),
        ("half at 0.35", 24, {"half": 0.35}),
        ("half at 0.60", 18, {"half": 0.60}),
    ):
        found = published(hours=600, **changed), program(hours=600, **changed)[0]
        columns = [settled_period(one) for one in found]
        print(
            f"  {name:<16}{reported:>8}"
            + "".join(f"{'stops' if n is None else f'{n:.1f}':>11}" for n in columns)
        )
    print("\nThe program                       swing, hours    ATP burned by a KaiC in a day")
    cases: list[tuple[str, dict[str, float]]] = [
        *((f"swapping at a chance of {n}", {"swap": n}) for n in (1, 0.5, 0.25, 0.15, 0.1)),
        *((f"ATP share of {n}", {"atp": n}) for n in (0.95, 0.9, 0.85, 0.8, 0.7)),
        *((f"second part burns {n}", {"ci": float(n)}) for n in (0, 5, 15, 20)),
        *((f"refill of {n} an hour", {"refill": float(n)}) for n in (2, 10)),
        ("no KaiA", {"kaia": 0.0}),
        ("no KaiB", {"kaib": 0.0}),
    ]
    names = [name for name, _ in cases]
    with ProcessPoolExecutor(12) as pool:
        solved = pool.map(solve, [changed for _, changed in cases])
        for name, line in zip(names, solved, strict=True):
            print(f"  {name:<30}{line}")
        shares = (1, 0.9, 0.8, 0.7, 0.6, 0.5)
        print("\nWhy a shortage of ATP stops it: hours, for ATP shares of", *shares)
        for second, only in itertools.product((False, True), repeat=2):
            late = [pool.submit(direct, atp=n, second=second, only_adding=only) for n in shares]
            hours = [settled_period(one.result()) for one in late]
            print(
                f"  {'with' if second else 'without':<8}the second part, ADP weakens "
                f"{'only adding' if only else 'all of it':<12}"
                + "".join(f"{'stops' if n is None else f'{n:.1f}':>7}" for n in hours)
            )


def solve(changed: dict[str, float]) -> str:
    return shown(program(hours=600, **changed))


def period(runs: int) -> None:
    print("Hours in a cycle, its standard error, how much cycles vary, and ATP a day (error)")
    with ProcessPoolExecutor(18) as pool:
        for measure in (engine, rules_alone):
            found = list(pool.map(measure, [(seed, 8000, {}) for seed in range(runs)]))
            cycles = [periods(shares, TICK * EVERY) for shares, _ in found]
            together = [cycle for one in cycles for cycle in one]
            error = statistics.stdev(map(statistics.mean, cycles)) / sqrt(runs)
            burned = [atp for _, atp in found]
            print(
                f"  {measure.__name__:<12}{statistics.mean(together):>6.2f} ({error:.2f})"
                f"{statistics.stdev(together):>6.1f}   {len(together)} cycles"
                f"{statistics.mean(burned):>8.2f} ({statistics.stdev(burned) / sqrt(runs):.2f})",
                flush=True,
            )


def amounts() -> None:
    print("  KaiA  KaiB  second part   equations: swing, hours, ATP a day   engine: the same")
    cases = [(a, KAIB, CI) for a in (0.8, 1.0, 1.3, 1.5, 1.8)] + [(1.3, 0.5, CI), (1.3, KAIB, 0)]
    runs = 6
    jobs: list[Job] = []
    for kaia, kaib, ci in cases:
        changed = {"kaiA": round(500 * kaia / KAIC), "kaiB": round(1000 * kaib / KAIC)}
        jobs += [(seed, 6000, changed | ({} if ci else {"ci_burn": 0})) for seed in range(runs)]
    with ProcessPoolExecutor(20) as pool:
        measured = list(pool.map(engine, jobs))
    for (kaia, kaib, ci), group in zip(
        cases, itertools.batched(measured, runs, strict=True), strict=True
    ):
        swings = [swing(shares) for shares, _ in group]
        hours = [n for shares, _ in group for n in periods(shares, TICK * EVERY)]
        expected = shown(program(kaia=kaia, kaib=kaib, ci=ci, hours=600))
        print(
            f"  {kaia:>4}  {kaib:>4}  {ci:>4}   {expected:>24}   {statistics.mean(swings):>12.2f}, "
            f"{statistics.mean(hours) if hours else 0:.1f}"
            f"{statistics.mean(atp for _, atp in group):>8.1f}"
        )


def closed() -> None:
    """A test tube with no light, so that its ATP runs down."""
    water, hours, runs = 30, 60, 18
    changed = {"light": 0, "atp": 1000 * water}
    with ProcessPoolExecutor(18) as pool:
        jobs = [(seed, round(hours / TICK), changed) for seed in range(runs)]
        found = [shares for shares, _ in pool.map(engine, jobs)]
    expected = program(water=water, hours=hours)[0]
    print(f"Hours, and the share with a phosphate, from {water} ATP a KaiC: engine, equations")
    for hour in range(6, hours, 6):
        here = [shares[round(hour / TICK / EVERY)] for shares in found]
        error = statistics.stdev(here) / sqrt(runs)
        ideal = expected[round(hour / TICK)]
        print(f"  {hour:>3}  {statistics.mean(here):.3f} ({error:.3f})  {ideal:.3f}")


def main(what: str = "equations", runs: str = "36") -> None:
    match what:
        case "period":
            period(int(runs))
        case "amounts":
            amounts()
        case "closed":
            closed()
        case _:
            equations()


if __name__ == "__main__":
    main(*sys.argv[1:])
