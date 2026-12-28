"""Can regions of places run in parallel, and how much faster?

Run with: uv run python spikes/strips.py   (half a minute; run little else meanwhile)

Cuts the sheet of `programs/bz_waves.json` into strips, each in a process of its own. In every tick
each process moves its particles, sends those that left its strip to the process next door, waits
for its own newcomers, then reacts. Nothing else is shared: there is no global state and no control.

  fixed size   the same sheet, cut into more strips
  growing      a strip of the same size for each process, so the sheet grows

A trial, not part of the engine. It handles no membranes.
"""

import json
import multiprocessing as mp
import random
import statistics
import time
from dataclasses import dataclass
from multiprocessing.connection import Connection
from multiprocessing.queues import Queue
from multiprocessing.synchronize import Barrier
from pathlib import Path

from spc.config import Config, parse_config
from spc.engine import Compartment
from spc.protein import Protein
from spc.runner import load
from spc.space import Chances, Connected
from spc.storage import ExactCounts

PROGRAM = Path(__file__).parent.parent / "programs/bz_waves.json"
WIDTH, HEIGHT = 60, 60  # as in the program

type Leaving = dict[Protein, list[int]]  # where each copy is going


def sheet(rows: int, seed: int) -> Config:
    """The same mixture on a sheet with this many rows, with nothing to set it off."""
    data = json.loads(PROGRAM.read_text()) | {"seed": seed, "places": WIDTH * rows, "observe": []}
    data["space"].pop("regions")
    data["infuse"] = [
        infusion | {"copies": round(infusion["copies"] * rows / HEIGHT)}
        for infusion in data["infuse"]
        if "region" not in infusion
    ]
    return parse_config(json.dumps(data))


class Strip:
    """The places from `first` up to `end`, with a connection to each strip next door."""

    def __init__(
        self, whole: Connected, moves: Chances, first: int, end: int, doors: dict[int, Connection]
    ) -> None:
        self.places = whole.places
        self.contents = whole.contents
        self.stores = whole.stores
        self.total = sum(store.total for store in whole.stores[first:end])
        self.sent = 0
        self.waited = 0.0
        self._moves = moves
        self._own = range(first, end)
        self._doors = doors
        self._neighbours = {place: whole.layout.neighbours(place) for place in self._own}
        for place in range(whole.places):
            if place not in self._own:
                whole.stores[place] = ExactCounts()

    def add(
        self,
        particle: Protein,
        copies: int,
        among: object,
        rng: random.Random,  # noqa: ARG002
    ) -> None:  # only what a reaction leaves in its own place
        assert isinstance(among, tuple)
        self.stores[among[0]].add(particle, copies)
        self.total += copies

    def remove(self, particle: Protein, where: int) -> None:
        self.stores[where].remove(particle)
        self.total -= 1

    def move(self, rng: random.Random) -> dict[int, list[Protein]]:
        found: dict[int, list[Protein]] = {place: [] for place in self._own}
        moved: list[tuple[Protein, int, int]] = []
        leaving: dict[int, Leaving] = {-1: {}, 1: {}}
        for place, neighbours in self._neighbours.items():
            for particle in self.stores[place].shuffled(rng):
                there = place
                which = int(rng.random() * 1000) // self._moves.of(particle)
                if which < len(neighbours):
                    there = neighbours[which]
                    moved.append((particle, place, there))
                if there in self._own:
                    found[there].append(particle)
                else:
                    side = -1 if there < place else 1
                    leaving[side].setdefault(particle, []).append(there)
        for particle, place, there in moved:
            self.stores[place].remove(particle)
            if there in self._own:
                self.stores[there].add(particle)
        self._exchange(leaving, found)
        for particles in found.values():
            rng.shuffle(particles)
        return {place: particles for place, particles in found.items() if particles}

    def _exchange(self, leaving: dict[int, Leaving], found: dict[int, list[Protein]]) -> None:
        start = time.perf_counter()
        for side, door in self._doors.items():
            door.send(leaving[side])
            crossed = sum(map(len, leaving[side].values()))
            self.sent += crossed
            self.total -= crossed
        for door in self._doors.values():
            arriving: Leaving = door.recv()
            for particle, places in arriving.items():
                self.total += len(places)
                for place in places:
                    self.stores[place].add(particle)
                    found[place].append(particle)
        self.waited += time.perf_counter() - start


@dataclass(frozen=True)
class Report:
    seconds: float
    waited: float
    sent: int
    before: int
    after: int
    changed: int  # cerium that has burst


def work(
    which: int,
    strips: int,
    rows: int,
    ticks: int,
    seed: int,
    doors: dict[int, Connection],
    ready: Barrier,
    reports: Queue[Report],
) -> None:
    config = sheet(rows, seed).model_copy(update={"engine": "reference"})
    compartment = load(PROGRAM, config).compartment
    assert isinstance(compartment, Compartment)
    whole = compartment.space
    assert isinstance(whole, Connected)
    assert config.space is not None
    others = config.space.moves_per_1000["others"]
    assert isinstance(others, int)
    first, end = (rows * n // strips * WIDTH for n in (which, which + 1))
    strip = Strip(whole, Chances(others), first, end, doors)
    compartment.space = strip
    compartment.rng = random.Random(f"{seed}, strip {which}")
    before = strip.total
    ready.wait()
    start = time.perf_counter()
    for _ in range(ticks):
        compartment.tick()
    seconds = time.perf_counter() - start
    changed = strip.contents.count(lambda particle: str(particle) == "cerium(4)")
    reports.put(Report(seconds, strip.waited, strip.sent, before, strip.total, changed))


def run(strips: int, rows: int, ticks: int, seed: int = 1) -> list[Report]:
    context = mp.get_context("spawn")
    ready = context.Barrier(strips)
    reports: Queue[Report] = context.Queue()
    doors: list[dict[int, Connection]] = [{} for _ in range(strips)]
    for n in range(strips - 1):
        doors[n][1], doors[n + 1][-1] = context.Pipe()
    workers = [
        context.Process(target=work, args=(n, strips, rows, ticks, seed, doors[n], ready, reports))
        for n in range(strips)
    ]
    for worker in workers:
        worker.start()
    found = [reports.get(timeout=300) for _ in workers]
    for worker in workers:
        worker.join()
    assert sum(r.before for r in found) == sum(r.after for r in found)  # as every rule keeps count
    return found


def main() -> None:
    print(
        "             strips  particles  ms per tick  "
        "particles handled per second  waiting  crossing"
    )
    for name, sizes in (
        ("fixed size", [(n, HEIGHT) for n in (1, 2, 4, 8, 12, 20)]),
        ("growing", [(n, 20 * n) for n in (1, 4, 12, 20)]),
    ):
        for strips, rows in sizes:
            ticks = min(8 + 2 * strips, 40) if name == "fixed size" else 10
            found = run(strips, rows, ticks)
            seconds = max(r.seconds for r in found)
            particles = sum(r.before for r in found)
            waiting = statistics.mean(r.waited / r.seconds for r in found)
            crossing = sum(r.sent for r in found) / particles / ticks
            print(
                f"{name:<11}  {strips:>6}  {particles:>9,}  {1000 * seconds / ticks:>11.0f}  "
                f"{particles * ticks / seconds:>28,.0f}  {waiting:>7.0%}  {crossing:>8.1%}"
            )


if __name__ == "__main__":
    main()
