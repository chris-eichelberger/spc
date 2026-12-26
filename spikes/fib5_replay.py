"""Replay the 2009 Java Fibonacci(5) run under several semantics.

Throwaway evidence for PLAN.md, not production code. The enzymes are hard-coded.
Oracle: reference/documentation/universal/fib5x10000.tsv (a single Java run).

    python3 spikes/fib5_replay.py

Each cell is mean±sd over 60 seeds, then the z-score of the Java run.
"""

import random
import statistics as st
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

ORACLE = Path(__file__).parent.parent / "reference/documentation/universal/fib5x10000.tsv"
# A label, then its numbers. Loosely typed because every shape shares one population.
type Item = tuple[Any, ...]

DECON, RECON, LIMIT = ("DECON",), ("RECON",), ("L", 5)
WINDOW, REPLICATES = 100, 60
TIMES = [5, 10, 20, 50, 100, 300, 1000]
SPECIES = {
    "Q5": ("Q", 5),
    "A1,1": ("A", 1, 1),
    "A2,1": ("A", 2, 1),
    "A3,2": ("A", 3, 2),
    "A4,3": ("A", 4, 3),
    "A5,5": ("A", 5, 5),
}
# mode: (integer masks match by bit prefix, bound species removed twice, clean sampling/rollback)
MODES = {
    "java": (True, True, False),
    "exact-int": (False, True, False),
    "one-removal": (True, False, False),
    "clean": (False, False, True),
}


def bits(n: int) -> list[int]:
    return [i for i in range(20, -1, -1) if n >> i & 1]


def int_match(mask: int, candidate: int, prefix: bool) -> bool:
    if not prefix:
        return mask == candidate
    m = bits(mask)
    return bits(candidate)[: len(m)] == m


def discard(items: list[Item], x: Item) -> None:
    if x in items:
        items.remove(x)


def activate(
    enzyme: Item,
    ctx: list[Item],
    used: list[Item],
    add: list[Item],
    delete: list[Item],
    rng: random.Random,
    prefix: bool,
) -> bool:
    def bind(test: Callable[[Item], bool]) -> Item | None:
        for i, x in enumerate(ctx):
            if test(x):
                used.append(x)
                del ctx[i]
                return x
        return None

    if enzyme == DECON:
        if q := bind(lambda x: x[0] == "Q"):
            n = q[1]
            add.extend([("A", n, n)] if n < 2 else [("Q", n - 1), ("Q", n - 2)])
            delete.append(q)
            return True
    elif a := bind(lambda x: x[0] == "A"):
        b = bind(lambda x: x[0] == "A" and int_match(a[1] + 1, x[1], prefix))
        if b and bind(lambda x: x == LIMIT) and b[1] < LIMIT[1]:
            add.append(("A", b[1] + 1, a[2] + b[2]))
            delete.append(rng.choice([a, b]))
            return True
    return False


def run(args: tuple[str, int]) -> tuple[str, list[list[int]]]:
    mode, seed = args
    prefix, twice, clean = MODES[mode]
    rng = random.Random(seed)
    pop: Counter[Item] = Counter({("Q", 5): 1000, LIMIT: 1000, DECON: 1000, RECON: 1000})
    out = []
    for t in range(1, max(TIMES) + 1):
        add: list[Item] = []
        delete: list[Item] = []
        kinds = list(pop)
        if clean:  # sample without replacement
            window = rng.sample(kinds, WINDOW, counts=[pop[k] for k in kinds])
        else:  # Java: with replacement, so scarce species can be overdrawn
            window = rng.choices(kinds, [max(0, pop[k]) for k in kinds], k=WINDOW)
        ctx = list(window)
        for p in window:
            is_enzyme = p in (DECON, RECON)
            used: list[Item] = []
            if clean:
                before = list(ctx)
                if is_enzyme and not activate(p, ctx, used, add, delete, rng, prefix):
                    ctx = before  # a failed binding releases what it held
                continue
            discard(ctx, p)
            if is_enzyme:
                activate(p, ctx, used, add, delete, rng, prefix)
            ctx.append(p)  # Java: may resurrect a consumed particle
            if twice:
                for u in used + ([p] if is_enzyme else []):
                    discard(ctx, u)
        pop.update(add)
        pop.subtract(delete)
        if t in TIMES:
            out.append([pop[k] for k in SPECIES.values()])
    return mode, out


def oracle() -> dict[int, list[float]]:
    rows = [line.split("\t") for line in ORACLE.read_text().splitlines()]
    names = [h.split("path:")[-1].rstrip(')"') for h in rows[0]]
    cols = [names.index(k) for k in SPECIES]
    return {int(r[0]): [float(r[c]) for c in cols] for r in rows[1:] if r[0].isdigit()}


if __name__ == "__main__":
    gold = oracle()
    with ProcessPoolExecutor(12) as pool:
        results = list(pool.map(run, [(m, s) for m in MODES for s in range(REPLICATES)]))
    print("species:".ljust(14), *(k.rjust(20) for k in SPECIES))
    for j, t in enumerate(TIMES):
        print(f"t={t}  Java run: {gold[t]}")
        for mode in MODES:
            cells = zip(*(r[j] for m, r in results if m == mode), strict=True)
            text = []
            for want, xs in zip(gold[t], cells, strict=True):
                mu, sd = st.mean(xs), st.stdev(xs)
                z = f"{(want - mu) / sd:+.1f}" if sd else "  - "
                text.append(f"{mu:7.1f}±{sd:<5.1f}z{z:>6}")
            print("  " + mode.ljust(12), *text)
