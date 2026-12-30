"""Why does more phosphate remain on real KaiC, at its lowest, than `kai_switch.py` predicts?

    uv run python spikes/kai_depth.py   (takes about a minute and a half)

One idea was that real rings are out of step, so that some are high while others are low. Chance
alone puts them out of step, but the equations follow every kind of ring, so they count that
already. `memory` shows how fast the KaiA that rings share undoes it.

Three things that the equations leave out are tried here: rings that differ in speed for good,
rings that exchange KaiC, and KaiC that is stuck, with phosphates or without. How much of each
there is in real KaiC isn't known, so these are trials and not predictions.
"""

import statistics
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from kai_2013 import BINDING
from kai_clock import HALF, Series
from kai_periods import RANGE, TUBE, Rules, row, settled
from kai_rings import COUNTS, PLACE, RING, RINGS, ROOM, STEP
from kai_switch import LEAVES, leaving, moves, sample


def speeds(spread: float, many: int = 7) -> tuple[float, ...]:
    """Speeds as common as each other, whose logarithms have this standard deviation."""
    normal = statistics.NormalDist()
    logs = np.array([normal.inv_cdf((i + 0.5) / many) for i in range(many)])
    return tuple(float(n) for n in np.exp(spread * logs / logs.std()))


def memory(energies: Series, kaia: float, hours: float, settle: float = 200) -> float:
    """How much of its lead or lag a ring keeps after a cycle of this many `hours`.

    Once the clock has settled, a ring's chances follow equations that are linear, because one ring
    doesn't change how much KaiA is free. The size of the second eigenvalue over a cycle is the
    share that remains of the slowest difference to fade. The first is 1.
    """
    many = len(RINGS)
    ready = np.exp(-(COUNTS @ energies))
    without, added = moves()
    rings = np.zeros(2 * many)
    rings[PLACE[RING, 0, 0, 0]] = 1
    cycle = np.eye(2 * many)
    for step in range(round((settle + hours) / STEP)):
        free = max(kaia - ROOM * TUBE / RING * rings[many:].sum(), 0)
        shapes = 1 + ready + free / HALF
        table = without + added * (free / HALF / shapes)
        binds = np.diag(BINDING * ready / shapes)
        frees = np.diag(leaving(ready, free, LEAVES, reaches=True))
        change = np.block([[table - binds, frees], [binds, table - frees]])
        rings = rings + STEP * change @ rings
        if step >= round(settle / STEP):
            cycle = cycle + STEP * change @ cycle
    return float(np.sort(np.abs(np.linalg.eigvals(cycle)))[-2])


def with_stuck(energies: Series, kaia: float, full: float, bare: float) -> tuple[float, ...]:
    """As `settled`, when these shares of KaiC always and never have a phosphate, and do no more."""
    works = 1 - full - bare
    hours, least, most = settled(energies, kaia, kaic=TUBE * works)
    return hours, 100 * full + works * least, 100 * full + works * most


def main() -> None:
    sets = list(sample(40))
    trials = [
        ("As it stands", Rules()),
        *((f"Speeds differ by {n:.0%}", Rules(speeds=speeds(n))) for n in (0.2, 0.3, 0.5)),
        *((f"Exchange {n} an hour", Rules(exchange=n)) for n in (0.2, 1)),
    ]
    stuck = [(0.1, 0.0), (0.2, 0.0), (0.1, 0.3)]
    with ProcessPoolExecutor(20) as pool:
        found = {
            (name, kaia): [pool.submit(settled, one, kaia, rules) for one in sets]
            for name, rules in trials
            for kaia in (1, 2, 3)
        }
        jammed = {
            (f"Stuck: {full:.0%} full, {bare:.0%} bare", kaia): [
                pool.submit(with_stuck, one, kaia, full, bare) for one in sets
            ]
            for full, bare in stuck
            for kaia in (1, 2, 3)
        }
        for kaia in (1, 2):
            hours = [one.result()[0] for one in found["As it stands", kaia]]
            runs = [(e, h) for e, h in zip(sets, hours, strict=True) if np.isfinite(h)]
            kept = list(pool.map(memory, *zip(*((e, kaia, h) for e, h in runs), strict=True)))
            low, middle, high = np.percentile(kept, [16, 50, 84])
            print(f"With {kaia} uM of KaiA, after a cycle a ring keeps", end=" ")
            print(f"{middle:.0%} of its lead or lag ({low:.0%} to {high:.0%})")
        columns = f"{'KaiA':<6}{'sets run':<11}{'hours':<16}{'least %':<16}{'most %':<16}"
        print(f"\n{'':<28}{columns}measured")
        for (name, kaia), jobs in (found | jammed).items():
            values = np.array([one.result() for one in jobs])
            least, most = RANGE[kaia]
            print(f"{name:<28}{kaia:<6}{row(values)}{least} to {most}")


if __name__ == "__main__":
    main()
