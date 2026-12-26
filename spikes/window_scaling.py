"""Measure how the window size affects how long Fibonacci(5) takes to settle.

Evidence for PLAN.md, not production code. Each run starts with equal numbers of query(5), split()
and join(), and ends when every query has become an answer.

    uv run python spikes/window_scaling.py
"""

import random
import statistics
import time
from concurrent.futures import Future, ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple

from spc.engine import Compartment
from spc.language import parse_particle, parse_program
from spc.protein import Protein
from spc.storage import ExactCounts

RULES = parse_program((Path(__file__).parent.parent / "programs/fibonacci.spc").read_text())
ANSWER = Protein("answer", 5, 5)
WORKERS, REPLICATES, LAST_SUM_REPLICATES = 20, 8, 60
EVERYTHING = 10**9


class Job(NamedTuple):
    queries: int
    window: int
    seed: int
    last_sum: bool = False  # start with a single sum left to do


class Result(NamedTuple):
    most_done: int  # ticks until 90% of the answers are in
    settled: int  # ticks until all of them are
    seconds: float


def compartment(job: Job) -> Compartment:
    made = Compartment(RULES, ExactCounts(), job.window, random.Random(job.seed))
    start = {"split()": job.queries, "join()": job.queries}
    if job.last_sum:
        start |= {"answer(5, 5)": job.queries - 1}
        start |= {"sum(5)": 1, "answer(4, 3)": 1, "answer(3, 2)": 1}
    else:
        start |= {"query(5)": job.queries}
    for text, copies in start.items():
        made.add(parse_particle(text, RULES), copies)
    return made


def run(job: Job) -> Result:
    made = compartment(job)
    done = job.queries - 1 if job.last_sum else 0
    ticks = most_done = 0
    start = time.perf_counter()
    while done < job.queries:
        done += sum(r.emitted.count(ANSWER) for _, r in made.tick())
        ticks += 1
        if not most_done and done >= 0.9 * job.queries:
            most_done = ticks
    return Result(most_done, ticks, time.perf_counter() - start)


type Runs = list[Future[Result]]


def report(title: str, cases: dict[tuple[int, int], Runs]) -> None:
    print(f"\n{title}\nqueries  window  90% done  settled (range)          seconds")
    for (queries, window), futures in cases.items():
        results = [f.result() for f in futures]
        settled = [r.settled for r in results]
        shown = "all" if window == EVERYTHING else str(window)
        print(
            f"{queries:7}  {shown:>6}  {statistics.mean(r.most_done for r in results):8.0f}  "
            f"{statistics.mean(settled):7.0f} ({min(settled)}-{max(settled)})".ljust(52)
            + f"{statistics.mean(r.seconds for r in results):6.2f}",
            flush=True,
        )


def report_last_sum(cases: dict[tuple[int, int], Runs]) -> None:
    """The last sum needs three particular particles in one window: chance (window / total)^3."""
    print("\nWaiting for the last sum\nqueries  window  measured ± error  predicted")
    for (queries, window), futures in cases.items():
        waits = [f.result().settled for f in futures]
        total = 3 * queries + 2
        chance = 1.0
        for i in range(3):
            chance *= (window - i) / (total - i)
        error = statistics.stdev(waits) / len(waits) ** 0.5
        print(
            f"{queries:7}  {window:6}  {statistics.mean(waits):8.1f} ± {error:5.1f}"
            f"  {1 / chance:9.1f}",
            flush=True,
        )


def main() -> None:
    windows = [(100, w) for w in (50, 100, 200, 400, 800, EVERYTHING)]
    problems = [(q, 100) for q in (25, 50, 100, 200, 300)]
    together = [(q, q) for q in (50, 100, 200, 400)]
    last = [(100, 200), (100, 100), (100, 50), (50, 50), (200, 100), (300, 100)]
    with ProcessPoolExecutor(WORKERS) as pool:

        def start(
            cases: list[tuple[int, int]],
            replicates: int = REPLICATES,
            last_sum: bool = False,
        ) -> dict[tuple[int, int], Runs]:
            return {
                case: [pool.submit(run, Job(*case, seed, last_sum)) for seed in range(replicates)]
                for case in cases
            }

        # The slowest go first, so that they don't hold up the end.
        growing = start(together[::-1])
        bigger = start(windows[::-1])
        same, waits = start(problems[::-1]), start(last, LAST_SUM_REPLICATES, last_sum=True)
        report("Both grow together", growing)
        report("Same problem, bigger window", bigger)
        report("Bigger problem, same window", same)
        report_last_sum(waits)


if __name__ == "__main__":
    main()
