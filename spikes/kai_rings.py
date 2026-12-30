"""Do rings of six KaiC let the KaiABC clock run with the measured rate of KaiB? Equations only.

    uv run python spikes/kai_rings.py

A ring holds at most 12 KaiA, which is 2 for each KaiC. `kai_2013.py` shows that KaiC on its own
would need to trap about 4. Here six KaiB bind a ring at once, and it then traps KaiA as a whole.

The rates are those of `kai_2013.py`. When a ring binds KaiB, and when it lets go, are from Byrne
(https://arxiv.org/abs/1405.3586): with at least 3 KaiC that have only the last phosphate, s, and
with none. He found the 3 by trying each number, so the others are tried here too. So are rules
where KaiC with both phosphates count, as in the model of 2013, and where those with only t count
against.
"""

import itertools
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from kai_2013 import BINDING
from kai_clock import ADDING, HALF, KAIA, KAIC, NONE, RATES, S, Series, periods, swing

RING, ROOM = 6, 12  # KaiC in a ring, and KaiA that it can hold
STEP = 0.04  # hours
ONLY_S, EITHER, AGAINST = (0, 0, 0, 1), (0, 0, 1, 1), (0, -1, 0, 1)  # none, t, both, s

type Ring = tuple[int, int, int, int]  # how many of its KaiC are in each state
RINGS: list[Ring] = [
    (a, b, c, RING - a - b - c)
    for a, b, c in itertools.product(range(RING + 1), repeat=3)
    if a + b + c <= RING
]
PLACE = {ring: i for i, ring in enumerate(RINGS)}
COUNTS = np.array(RINGS, dtype=float)


def after(ring: Ring, start: int, end: int) -> Ring:
    """The ring once one of its KaiC has gone from one state to another."""
    a, b, c, d = (n - (i == start) + (i == end) for i, n in enumerate(ring))
    return a, b, c, d


def model(
    *,
    atp: float = 1,
    binds: int = 3,
    lets_go: int = 0,
    counts: Sequence[int] = ONLY_S,
    traps: int = 0,
    first: int = NONE,
    room: float = ROOM,
    binding: float = BINDING,
    exchange: float = 0,
    kaia: float = KAIA,
    hours: float = 800,
) -> tuple[Series, Series]:
    """The share of KaiC with a phosphate, and of rings with KaiB, at each step.

    A ring binds KaiB with at least `binds` KaiC that have only s, and frees it with `lets_go` or
    fewer. `counts` says how much a KaiC in each state counts towards both. A ring with KaiB traps
    KaiA while at least `traps` of its KaiC have only s. Rings may `exchange` KaiC, at this many
    times an hour for each KaiC. All KaiC begin in the state `first`.
    """
    many = len(RINGS)
    without, full = np.zeros((2 * many, 2 * many)), np.zeros((2 * many, 2 * many))
    swaps = np.zeros((4, 2 * many, 2 * many))

    def score(ring: Ring) -> int:
        return sum(n * count for n, count in zip(ring, counts, strict=True))

    def move(table: Series, ring: Ring, held: bool, start: int, end: int, rate: float) -> None:
        new = after(ring, start, end)
        here = PLACE[ring] + many * held
        table[PLACE[new] + many * (held and score(new) > lets_go), here] += rate
        table[here, here] -= rate

    for ring, held in itertools.product(RINGS, (False, True)):
        for (start, end), (basal, effect) in RATES.items():
            if ring[start]:
                weakened = atp if (start, end) in ADDING else 1
                move(without, ring, held, start, end, ring[start] * basal)
                move(full, ring, held, start, end, ring[start] * (basal + effect * weakened))
        for start, end in itertools.product(range(4), repeat=2):
            if ring[start] and start != end:
                move(swaps[end], ring, held, start, end, ring[start] * exchange)
        if not held and score(ring) >= binds:
            here = PLACE[ring]
            for table in (without, full):
                table[here + many, here] += binding
                table[here, here] -= binding

    trapping = COUNTS[:, S] >= traps

    def change(rings: Series) -> Series:
        free = max(kaia - room * KAIC / RING * rings[many:][trapping].sum(), 0)
        effect = free / (HALF + free)
        found: Series = (without @ rings) * (1 - effect) + (full @ rings) * effect
        if exchange:
            pool = COUNTS.T @ (rings[:many] + rings[many:]) / RING
            for end in range(4):
                found = found + pool[end] * (swaps[end] @ rings)
        return found

    rings = np.zeros(2 * many)
    rings[int(np.argmax(COUNTS[:, first]))] = 1
    phosphate, held_by = [], []
    for _ in range(round(hours / STEP)):
        rings = rings + STEP * change(rings + STEP / 2 * change(rings))
        phosphate.append(1 - COUNTS[:, NONE] @ (rings[:many] + rings[many:]) / RING)
        held_by.append(rings[many:].sum())
    return np.array(phosphate), np.array(held_by)


type Case = dict[str, float | Sequence[int]]


def shown(changed: Case) -> str:
    """Hours in a cycle and the swing, if it is still swinging as much as before."""
    series, _ = model(**changed)  # type: ignore[arg-type]
    before, last = (swing(part) for part in np.split(series, 4)[2:])
    if last < 0.9 * before or last < 0.02:
        return "stops"
    cycles = periods(np.split(series, 2)[1], STEP)
    return f"{np.mean(cycles) if cycles else np.inf:.1f}/{last:.2f}"


SHARES = (1, 0.9, 0.75, 0.6, 0.5, 0.4)


def main() -> None:
    cases: list[tuple[str, Case]] = []
    for rule, counts in (("only s", ONLY_S), ("s or both", EITHER), ("s against t", AGAINST)):
        for binds, lets_go in itertools.product(range(1, 6), range(3)):
            if lets_go < binds:
                case: Case = {"counts": counts, "binds": binds, "lets_go": lets_go}
                cases.append((f"{rule}: binds at {binds}, frees at {lets_go}", case))
    for binds, traps in itertools.product(range(1, 7), (1, 2, 3)):
        both: Case = {"counts": EITHER, "binds": binds, "traps": traps}
        cases.append((f"s or both: binds at {binds}, traps at {traps}", both))
    for name, values in (
        ("exchange", (0.1, 1)),
        ("room", (6, 24)),
        ("binding", (0.07, 0.2, 0.4, 1)),
        ("kaia", (0.8, 1.0, 1.6, 2.0)),
    ):
        for binds, value in itertools.product((1, 3), values):
            other: Case = {"binds": binds, name: value}
            cases.append((f"only s: binds at {binds}, {name} {value}", other))
    print("Hours in a cycle/swing, for ATP shares of", *SHARES)
    with ProcessPoolExecutor(20) as pool:
        jobs = [
            (name, [pool.submit(shown, case | {"atp": n}) for n in SHARES]) for name, case in cases
        ]
        stopped = 0
        for name, row in jobs:
            if all(one.result() == "stops" for one in row):
                stopped += 1
                continue
            print(f"{name:<38}" + "".join(f"{one.result():>11}" for one in row), flush=True)
    print(f"The other {stopped} of {len(cases)} rules always stop.")


if __name__ == "__main__":
    main()
