"""What period do the measured properties of KaiC rings give? Equations only.

    uv run python spikes/kai_switch.py

Lin and others (PNAS 111, E3937, 2014) found that a ring of six KaiC switches as a whole between a
shape that KaiA can act on and one that KaiB can bind. Each KaiC pushes the ring one way or the
other, by an energy that depends on its phosphates. They chose energies that give about 24 hours.
Here the energies come only from their measurements of binding and of KaiA's effect, so the period
is a prediction. The rates are those of `kai_2013.py`. As there, KaiB leaves once the phosphate that
it needs is gone: here, when no KaiC in the ring has s.
"""

import itertools
import statistics
from concurrent.futures import ProcessPoolExecutor
from math import comb, factorial, prod

import numpy as np
from kai_2013 import BINDING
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


def model(
    energies: Series,
    *,
    atp: float = 1,
    kaia: float = KAIA,
    frees: float | None = None,
    hours: float = 600,
) -> Series:
    """The share of KaiC with a phosphate, at each step.

    A ring frees KaiB when no KaiC has s. Or, with a rate `frees`, for the share of time that it
    would be in KaiA's shape.
    """
    many = len(RINGS)
    ready = np.exp(-(COUNTS @ energies))
    without, added = np.zeros((many, many)), np.zeros((many, many))
    for ring, ((start, end), (basal, effect)) in itertools.product(RINGS, RATES.items()):
        if ring[start]:
            here, there = PLACE[ring], PLACE[after(ring, start, end)]
            weakened = atp if (start, end) in ADDING else 1
            for table, rate in ((without, basal), (added, effect * weakened)):
                table[there, here] += ring[start] * rate
                table[here, here] -= ring[start] * rate
    if frees is None:
        freeing = np.where(COUNTS[:, BOTH] + COUNTS[:, S] == 0, 10.0, 0)  # an hour; soon enough
    else:
        freeing = frees / (1 + ready)

    def change(rings: Series) -> Series:
        alone, held = rings
        free = max(kaia - ROOM * KAIC / RING * held.sum(), 0)
        shapes = 1 + ready + free / HALF
        moved = BINDING * ready / shapes * alone - freeing * held
        return np.array(
            [
                without @ alone + added @ (free / HALF / shapes * alone) - moved,
                without @ held + moved,
            ]
        )

    rings = np.zeros((2, many))
    rings[0, PLACE[RING, 0, 0, 0]] = 1
    found = []
    for _ in range(round(hours / STEP)):
        rings = rings + STEP * change(rings + STEP / 2 * change(rings))
        found.append(1 - COUNTS[:, NONE] @ rings.sum(axis=0) / RING)
    return np.array(found)


def period(energies: Series, atp: float, kaia: float, frees: float | None) -> float | None:
    """Hours in a cycle, or None if it stops."""
    series = model(energies, atp=atp, kaia=kaia, frees=frees)
    before, last = (swing(part) for part in np.split(series, 4)[2:])
    cycles = periods(np.split(series, 2)[1], STEP)
    return statistics.mean(cycles) if last > 0.9 * before and last > 0.02 and cycles else None


def main() -> None:
    sets = sample(120)
    for name, state in (("neither", NONE), ("t only", T), ("both", BOTH), ("s only", S)):
        low, middle, high = np.percentile(sets[:, state], [16, 50, 84])
        print(f"  {name:<8} {middle:5.1f} kT  ({low:.1f} to {high:.1f})")
    cases: list[tuple[float, float, float | None]] = [
        *((1, n, None) for n in (0.5, 1, KAIA, 1.6, 2, 2.5, 3)),
        *((n, KAIA, None) for n in (0.9, 0.75, 0.6, 0.5)),
        *((1, KAIA, n) for n in (0.1, 1)),
    ]
    print("ATP   KaiA  KaiB leaves   sets that run   hours: middle (and two thirds)   published")
    with ProcessPoolExecutor(20) as pool:
        jobs = [[pool.submit(period, one, *case) for one in (PUBLISHED, *sets)] for case in cases]
        for (atp, kaia, frees), row in zip(cases, jobs, strict=True):
            first, *others = (one.result() for one in row)
            hours = [n for n in others if n is not None]
            low, middle, high = np.percentile(hours, [16, 50, 84]) if hours else [np.nan] * 3
            print(
                f"{atp:<6}{kaia:<6}{'without s' if frees is None else frees:<14}"
                f"{len(hours) / len(others):>8.0%}{middle:>17.1f} ({low:.1f} to {high:.1f})"
                f"{'stops' if first is None else f'{first:.1f}':>14}",
                flush=True,
            )


if __name__ == "__main__":
    main()
