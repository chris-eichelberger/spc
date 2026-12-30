"""What period do the measured properties of KaiC rings give? Equations only.

    uv run python spikes/kai_switch.py

Lin and others (PNAS 111, E3937, 2014) found that a ring of six KaiC switches as a whole between a
shape that KaiA can act on and one that KaiB can bind. Each KaiC pushes the ring one way or the
other, by an energy that depends on its phosphates. They chose energies that give about 24 hours.
Here the energies come only from their measurements of binding and of KaiA's effect, so the period
is a prediction. The rates are those of `kai_2013.py`, but for how soon KaiB joins and leaves, and
one step without KaiA.

KaiB joins at the rate seen by fluorescence, in the tube, by Mukaiyama and others (Sci. Rep. 8,
8803, 2018) and Liu and others (bioRxiv 2026.05.03.722537). It is about the same for any amount of
KaiB. Tests that pulled KaiB out of the tube gave about half of it, as in `kai_2013.py`.

Simon and others (Biophys. Physicobiol. 19, e190008, 2022) measured how soon KaiB leaves KaiC with
almost no phosphates, and a mimic of both. Rings of the first kind are nearly always in KaiA's
shape, and of the second in KaiB's, so each shape has one of the two rates.

KaiC with t also gains s slowly without KaiA, at the rate that Liu and others fitted (Table S1). The
rates of 2007 left this out. The points of `kai_2013.py`'s paper also fit better with it (Fig. S2C).
"""

import itertools
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from math import comb, factorial, prod

import numpy as np
from kai_clock import ADDING, BOTH, HALF, KAIA, KAIC, NONE, RATES, S, Series, T, periods, swing
from kai_rings import COUNTS, PLACE, RING, RINGS, ROOM, STEP, after

# KaiA needed for half its effect on KaiC with this mix of states, and its error (Fig. 2). Two of
# the errors are lopsided, 0.25 up and 0.18 down, and 1.2 and 0.7, so these are near their averages.
MIXES = (
    ((0.67, 0.12, 0.08, 0.13), 0.45, 0.06),
    ((0.59, 0.06, 0.10, 0.25), 0.58, 0.22),
    ((0.42, 0.07, 0.18, 0.33), 1.9, 1.0),
    ((0.5, 0, 0, 0.5), 1.07, 0.21),  # half of it a mimic of s only
)
# KaiB bound to rings of mimics, by the share that mimic s only; the rest mimic t only (Fig. 1F)
SHARES = np.array([0, 0.16, 0.28, 0.40, 0.52, 0.64, 0.76, 1])
BOUND = np.array([0.55, 0.36, 0.50, 0.83, 0.96, 1.40, 1.80, 2.00])  # read from the graph
ERRORS = np.array([0.3, 0.17, 0.13, 0.1, 0.1, 0.13, 0.1, 0.25])

# How often rings of one kind should be in KaiB's shape (Fig. 1A): those that mimic both sites bind
# as much KaiB as those that mimic s, and those that mimic t, or neither, at most this much.
SAME, AT_MOST, LOOSELY = 0.9, {T: 0.3, NONE: 0.2}, 0.1

# KaiB joins a ring in KaiB's shape this often, per hour
JOINS = 0.28
# KaiB leaves this often, per hour, while a ring is in KaiA's shape, and in KaiB's
LEAVES = (0.086, 0.0056)
# KaiC with t gains s this often, per hour, without KaiA. The rate at KaiA's full effect stays.
SECOND = 0.118

PUBLISHED = np.array([1.0, 3.0, -1.0, -4.0])  # for neither, t, both, s; the middles in Fig. 5A


def mixture(shares: tuple[float, float, float, float]) -> Series:
    """How common each ring is, if KaiC join rings at random."""
    ways = [factorial(RING) / prod(factorial(n) for n in ring) for ring in RINGS]
    found: Series = np.array(ways) * np.prod(np.array(shares) ** COUNTS, axis=1)
    return found


def misfit(energies: Series) -> Series:
    """How far each set of energies is from the measurements, as chi squared."""
    ready = np.exp(-(energies @ COUNTS.T))  # how much more often a ring is in KaiB's shape
    total = np.zeros(len(energies))
    for shares, measured, error in MIXES:
        weight = mixture(shares) * COUNTS[:, NONE]  # the rate was that of KaiC with no phosphate
        low, high = ((weight * a / (a + HALF * (1 + ready))).sum(axis=1) for a in (1.0, 3.0))
        ratio = low / high
        half = 3 * (1 - ratio) / np.maximum(3 * ratio - 1, 1e-9)
        total += ((half - measured) / error) ** 2
    rings = [PLACE[0, RING - n, 0, n] for n in range(RING + 1)]
    shaped = ready / (1 + ready)
    whole = [shaped[:, int(np.argmax(COUNTS[:, state]))] for state in range(4)]
    total += (np.minimum(whole[BOTH] - SAME, 0) / LOOSELY) ** 2
    for state, most in AT_MOST.items():
        total += (np.maximum(whole[state] - most, 0) / LOOSELY) ** 2
    chance = np.array(
        [[comb(RING, n) * x**n * (1 - x) ** (RING - n) for x in SHARES] for n in range(RING + 1)]
    )
    bound = shaped[:, rings] @ chance
    # The scale and background of the graph are arbitrary, so the best are used.
    w = 1 / ERRORS**2
    mean, level = (bound @ w)[:, None] / w.sum(), BOUND @ w / w.sum()
    spread = (bound - mean) ** 2 @ w
    slope = np.maximum(((bound - mean) * (BOUND - level)) @ w, 0) / np.maximum(spread, 1e-12)
    fitted = level + slope[:, None] * (bound - mean)
    return np.asarray(total + ((BOUND - fitted) ** 2) @ w)


def sample(many: int, seed: int = 1) -> Series:
    """Sets of energies, as often as the measurements make them likely."""
    rng = np.random.default_rng(seed)
    tried = rng.uniform(-6, 6, (400_000, 4))
    worse = np.concatenate([misfit(part) for part in np.split(tried, 100)])
    chance = np.exp(-(worse - worse.min()) / 2)
    print(f"The best set has a chi squared of {worse.min():.1f}, for 15 measurements.")
    return tried[rng.choice(len(tried), many, p=chance / chance.sum())]


def leaving(
    ready: Series, free: float, leaves: tuple[float, float] | None, reaches: bool
) -> Series:
    """How often each ring that holds KaiB loses it, per hour, with this much `free` KaiA."""
    if leaves is None:
        return np.where(COUNTS[:, BOTH] + COUNTS[:, S] == 0, 10.0, 0)  # soon enough
    suits_b = ready / (1 + ready + reaches * free / HALF)
    rate: Series = leaves[0] * (1 - suits_b) + leaves[1] * suits_b
    return rate


def moves(atp: float = 1, second: float = SECOND) -> tuple[Series, Series]:
    """How often each ring becomes each other: without KaiA, and what KaiA adds at full effect."""
    many = len(RINGS)
    without, added = np.zeros((many, many)), np.zeros((many, many))
    rates = RATES | {(T, BOTH): (second, sum(RATES[T, BOTH]) - second)}
    for ring, ((start, end), (basal, effect)) in itertools.product(RINGS, rates.items()):
        if ring[start]:
            here, there = PLACE[ring], PLACE[after(ring, start, end)]
            weakened = atp if (start, end) in ADDING else 1
            for table, rate in ((without, basal * weakened), (added, effect * weakened)):
                table[there, here] += ring[start] * rate
                table[here, here] -= ring[start] * rate
    return without, added


def swapping() -> Series:
    """How rings change if each KaiC is swapped, once an hour, for one in a given state."""
    many = len(RINGS)
    swaps = np.zeros((4, many, many))
    for ring, start, end in itertools.product(RINGS, range(4), range(4)):
        if ring[start] and start != end:
            here = PLACE[ring]
            swaps[end, PLACE[after(ring, start, end)], here] += ring[start]
            swaps[end, here, here] -= ring[start]
    return swaps


def model(
    energies: Series,
    *,
    atp: float = 1,
    kaia: float = KAIA,
    kaic: float = KAIC,
    room: float = ROOM,
    binding: float = JOINS,
    leaves: tuple[float, float] | None = LEAVES,
    reaches: bool = True,
    first: tuple[float, float, float, float] = (1, 0, 0, 0),
    speeds: Sequence[float] = (1,),
    exchange: float = 0,
    second: float = SECOND,
    hours: float = 600,
) -> Series:
    """The share of KaiC with a phosphate, at each step.

    KaiB `leaves` a ring at one rate in KaiA's shape and another in KaiB's. With None it leaves as
    soon as no KaiC in the ring has s, which was our first rule. KaiA acts on rings that hold KaiB
    only if it `reaches` them. At first, KaiC with each mix of phosphates are as common as `first`
    says, and none hold KaiB. Rings may differ for good: equal shares of them do everything at each
    of the `speeds`. Rings may also `exchange` KaiC, this many times an hour for each KaiC. KaiC
    with t gains s this often without KaiA: `second`.
    """
    many = len(RINGS)
    ready = np.exp(-(COUNTS @ energies))[:, None]  # a column for each speed
    without, added = moves(atp, second)
    swaps = swapping() if exchange else None

    def change(rings: Series) -> Series:
        alone, held = rings
        free = max(kaia - room * kaic / RING * held.sum(), 0)
        shapes = 1 + ready + free / HALF
        active = free / HALF / shapes
        moved = binding * ready / shapes * alone - leaving(ready, free, leaves, reaches) * held
        changed: Series = np.array(
            [
                without @ alone + added @ (active * alone) - moved,
                without @ held + reaches * (added @ (active * held)) + moved,
            ]
        ) * np.array(speeds)
        if swaps is not None:
            shares = COUNTS.T @ rings.sum(axis=(0, 2)) / RING
            changed += exchange * np.tensordot(shares, swaps, 1) @ rings
        return changed

    rings = np.zeros((2, many, len(speeds)))
    rings[0] = mixture(first)[:, None] / len(speeds)
    found = []
    for _ in range(round(hours / STEP)):
        rings = rings + STEP * change(rings + STEP / 2 * change(rings))
        found.append(1 - COUNTS[:, NONE] @ rings.sum(axis=(0, 2)) / RING)
    return np.array(found)


def period(
    energies: Series,
    atp: float,
    kaia: float,
    leaves: tuple[float, float] | None = LEAVES,
    reaches: bool = True,
    second: float = SECOND,
) -> float | None:
    """Hours in a cycle, or None if it stops."""
    series = model(energies, atp=atp, kaia=kaia, leaves=leaves, reaches=reaches, second=second)
    before, last = (swing(part) for part in np.split(series, 4)[2:])
    cycles = periods(np.split(series, 2)[1], STEP)
    return statistics.mean(cycles) if last > 0.9 * before and last > 0.02 and cycles else None


def main() -> None:
    sets = sample(80)
    for name, state in (("neither", NONE), ("t only", T), ("both", BOTH), ("s only", S)):
        low, middle, high = np.percentile(sets[:, state], [16, 50, 84])
        print(f"  {name:<8} {middle:5.1f} kT  ({low:.1f} to {high:.1f})")
    cases = [
        *((1, n, LEAVES, True) for n in (0.5, 1, KAIA, 2, 2.5, 3)),
        *((n, KAIA, LEAVES, True) for n in (0.9, 0.75, 0.6, 0.5, 0.25)),
        (1, KAIA, LEAVES, False),
        (1, KAIA, None, False),
    ]
    print("ATP   KaiA  sets that run   hours: middle (and two thirds)   published energies")
    with ProcessPoolExecutor(20) as pool:
        jobs = [[pool.submit(period, one, *case) for one in (PUBLISHED, *sets)] for case in cases]
        for (atp, kaia, leaves, reaches), row in zip(cases, jobs, strict=True):
            first, *others = (one.result() for one in row)
            hours = [n for n in others if n is not None]
            low, middle, high = np.percentile(hours, [16, 50, 84]) if hours else [np.nan] * 3
            note = "" if reaches else "   KaiA kept off rings with KaiB"
            note += "" if leaves else ", which leaves as soon as none has s"
            print(
                f"{atp:<6}{kaia:<6}{len(hours) / len(others):>8.0%}"
                f"{middle:>17.1f} ({low:.1f} to {high:.1f})"
                f"{'stops' if first is None else f'{first:.1f}':>14}{note}",
                flush=True,
            )


if __name__ == "__main__":
    main()
