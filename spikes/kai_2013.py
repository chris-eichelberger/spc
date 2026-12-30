"""What would the measured KaiB rate, and a better KaiA, do to the KaiABC clock? Equations only.

    uv run python spikes/kai_2013.py        about a minute

"Model A" is from the supplement of Phong and others (PNAS 110, 1124, 2013), equations S1 to S9 and
Table S5. It has the phosphate rates of 2007, which are in `kai_clock.py`, but KaiB binds at a rate
that they measured, and ADP slows only the steps that add a phosphate.
"""

import itertools
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from kai_clock import (
    ADDING,
    BOTH,
    HALF,
    KAIA,
    KAIC,
    NONE,
    RATES,
    SWAP,
    TICK,
    S,
    Series,
    T,
    settled_period,
    swing,
)

BINDING = 0.133  # per hour, for KaiB; about the same for any amount of KaiB (Table S3)
MANY, FEW = 5, 0.1  # KaiA trapped by each KaiC with KaiB: with only s, and with both phosphates


def model(
    *,
    atp: float = 1,
    trapped: float = MANY,
    early: float = FEW,
    binding: float = BINDING,
    only_adding: bool = True,
    delay: float = 0,
    kaia: float = KAIA,
    hours: float = 1200,
) -> Series:
    """The share of KaiC with a phosphate, at each tick.

    ADP slows `only_adding`, or weakens all of KaiA's effect. With a `delay` of 0 KaiA's effect is
    the published formula. Otherwise KaiA switches a KaiC on when they meet, at the chance `delay`,
    and it switches off by itself, at the rate that leads to the same formula.
    """
    # Eight kinds of KaiC: four states without KaiB, then with it. Off, and then on.
    off, on = np.zeros((8, 8)), np.zeros((8, 8))
    for (start, end), (basal, effect) in RATES.items():
        weakened = atp if (start, end) in ADDING or not only_adding else 1
        for part in (0, 4):
            after = 4 if part and end in (BOTH, S) else 0  # or KaiB lets go
            for table, rate in ((off, basal), (on, basal + effect * weakened)):
                table[after + end, part + start] += rate
                table[part + start, part + start] -= rate
    for table, state in itertools.product((off, on), (BOTH, S)):
        table[4 + state, state] += binding
        table[state, state] -= binding
    if delay:  # A step of its own can't have a rate below 0, as two of these do.
        on = np.maximum(on, 0) - np.diag(np.diag(on))
        on -= np.diag(on.sum(axis=0))
    meeting = delay / (2 * TICK * KAIC)

    def change(amounts: Series) -> Series:
        held = amounts.reshape(2, 8).sum(axis=0)
        free = max(kaia - KAIC * (trapped * held[4 + S] + early * held[4 + BOTH]), 0)
        if not delay:
            share = free / (HALF + free)
            moved = (off * (1 - share) + on * share) @ amounts[:8]
            return np.array([*moved, *np.zeros(8)])
        switched = meeting * (free * amounts[:8] - HALF * amounts[8:])
        return np.array([*(off @ amounts[:8] - switched), *(on @ amounts[8:] + switched)])

    amounts = np.zeros(16)
    amounts[[NONE, T, BOTH, S]] = 0.3, 0.2, 0.4, 0.1  # as in Table S5
    found = []
    for _ in range(round(hours / TICK)):
        amounts = amounts + TICK * change(amounts + TICK / 2 * change(amounts))
        found.append(1 - amounts[[NONE, 8 + NONE]].sum())
    return np.array(found)


def shown(atp: float, changed: dict[str, float]) -> str:
    """Hours in a cycle and the swing, if it is still swinging as much as before."""
    series = model(
        atp=atp,
        trapped=changed.get("trapped", MANY),
        early=changed.get("early", FEW),
        binding=changed.get("binding", BINDING),
        only_adding=bool(changed.get("only_adding", 1)),
        delay=changed.get("delay", 0),
        kaia=changed.get("kaia", KAIA),
    )
    before, last = (swing(part) for part in np.split(series, 4)[2:])
    hours = settled_period(series)
    if hours is None or last < 0.9 * before or last < 0.02:
        return "stops"
    return f"{hours:.1f}/{last:.2f}"


SHARES = (1, 0.9, 0.75, 0.5, 0.45, 0.4)


def main() -> None:
    better: dict[str, float] = {"delay": SWAP, "early": 0}
    cases: list[tuple[str, dict[str, float]]] = [
        ("Model A, as published", {}),
        ("  ADP weakens all of KaiA", {"only_adding": 0}),
        ("  nothing trapped early", {"early": 0}),
        *((f"  traps {n} KaiA", {"trapped": n}) for n in (4, 3, 2.5, 2)),
        *((f"KaiA fixed, traps {n}", better | {"trapped": n}) for n in (12, 8, 5, 4, 3, 2.5, 2)),
        *(
            (f"  traps 2, KaiB at {n} an hour", better | {"trapped": 2, "binding": n})
            for n in (0.2, 0.3, 0.4)
        ),
        ("  traps 2, with 0.8 KaiA", better | {"trapped": 2, "kaia": 0.8}),
        ("  traps 5, swaps at a chance of 0.5", better | {"delay": 0.5}),
        ("  traps 5, swaps at a chance of 1", better | {"delay": 1}),
    ]
    print("Hours in a cycle/swing, for ATP shares of", *SHARES)
    with ProcessPoolExecutor(20) as pool:
        jobs = [(name, [pool.submit(shown, n, changed) for n in SHARES]) for name, changed in cases]
        for name, row in jobs:
            print(f"{name:<36}" + "".join(f"{one.result():>11}" for one in row))


if __name__ == "__main__":
    main()
