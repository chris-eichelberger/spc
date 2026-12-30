"""Can regions of places run in parallel on the fast engine, and how much faster?

    uv run python spikes/regions.py          speed: a minute or two, with little else running
    uv run python spikes/regions.py copies   the same for separate copies, which share nothing
    uv run python spikes/regions.py check    does splitting change the results?

Each region has a process of its own, with its own random numbers. In every tick it moves its
particles, hands over those that left, waits for its newcomers, then reacts. Particles cross through
shared memory. Where places have neighbours, a region only deals with those next door. In a
well-mixed volume it deals with every other one, as a particle may go anywhere.

  same size   the same volume, cut into more regions
  growing     the volume grows with the number of regions

A trial, not part of the engine. It handles no membranes, light or limits on the whole population.
"""

import json
import math
import multiprocessing as mp
import statistics
import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from ctypes import c_int64
from dataclasses import dataclass, field
from multiprocessing.connection import Connection
from multiprocessing.queues import Queue
from multiprocessing.synchronize import Barrier
from pathlib import Path
from queue import Empty
from random import Random
from typing import Any

import numpy as np
from numpy.typing import NDArray

from spc.config import Config, parse_config
from spc.fast import FastCompartment
from spc.protein import Protein
from spc.runner import Simulation, load

PROGRAMS = Path(__file__).parent.parent / "programs"

type Whole = NDArray[np.int64]


def scaled(name: str, times: int, seed: int) -> Config:
    """The program with this many times the places and particles, at the same concentrations.

    A sheet grows by whole tiles, one below the other, each set off in its own middle.
    """
    data: dict[str, Any] = json.loads((PROGRAMS / f"{name}.json").read_text())
    data |= {"seed": seed, "observe": [], "places": data["places"] * times}
    constants = data.get("constants", {})
    infusions = []
    for infusion in data["infuse"]:
        copies = infusion["copies"]
        copies = constants[copies[1:]] if isinstance(copies, str) else copies
        if "region" not in infusion:
            infusions.append(infusion | {"copies": copies * times})
        else:
            infusions += [
                infusion | {"copies": copies, "region": f"{infusion['region']}_{tile}"}
                for tile in range(times)
            ]
    data["infuse"] = infusions
    if "space" in data:
        height = data["places"] // times // data["space"]["width"]
        data["space"]["regions"] = {
            f"{region}_{tile}": where | {"y": [y + tile * height for y in where["y"]]}
            for region, where in data["space"]["regions"].items()
            if "y" in where
            for tile in range(times)
        }
    return parse_config(json.dumps(data))


def simulation_of(name: str, times: int, seed: int) -> Simulation:
    config = scaled(name, times, seed)
    limits = config.limits.model_copy(update={"particles": 100_000_000})
    return load(PROGRAMS / f"{name}.json", config.model_copy(update={"limits": limits}))


@dataclass
class Door:
    """The way to another region: two slots each way, so that writing never meets reading.

    A region writes to a slot again two ticks later. By then the other has answered twice, so it
    has read what was there.
    """

    signal: Connection
    outbox: Any  # shared arrays of numbers
    inbox: Any
    told: set[int] = field(default_factory=set)  # my kinds that the other region knows
    their_kinds: dict[int, Protein] = field(default_factory=dict)
    mine: Whole = field(default_factory=lambda: np.zeros(0, dtype=np.int64))  # theirs to mine

    def slot(self, tick: int, *, incoming: bool) -> Whole:
        box = self.inbox if incoming else self.outbox
        both: Whole = np.frombuffer(box, dtype=np.int64).reshape(2, 2, -1)
        found: Whole = both[tick % 2]
        return found


class Region(FastCompartment):
    """The places from `first` up to `end` of a compartment, counted from 0 here."""

    def become(
        self,
        whole: FastCompartment,
        bounds: Sequence[int],
        which: int,
        doors: dict[int, Door],
        seed: int,
    ) -> None:
        self.__dict__.update(whole.__dict__)
        self.everywhere = whole.places
        self.bounds = np.array(bounds)
        self.first, self.end = bounds[which], bounds[which + 1]
        self.doors = doors
        self.tick = 0
        self.sent = 0
        self.waited = 0.0
        self.numbering = self._proteins
        mine = (self._place >= self.first) & (self._place < self.end)
        self._kind, self._place = self._kind[mine], self._place[mine] - self.first
        self.places = self.end - self.first
        self._neighbours = self._neighbours[self.first : self.end]
        self._rng = Random(f"{seed}, region {which}")
        self._numbers = np.random.default_rng([seed, which])

    def _move(self) -> None:
        there: Whole
        if self._space is None:
            there = self._numbers.integers(self.everywhere, size=self.total)
        else:
            chance = self._moves.whole()[self._kind]
            way = (self._numbers.random(self.total) * 1000).astype(np.int64)
            way //= np.maximum(chance, 1)
            way[chance == 0] = self.everywhere
            there = self._neighbours[self._place, np.minimum(way, self._neighbours.shape[1] - 1)]
        outside = (there < self.first) | (there >= self.end)
        leaving = np.flatnonzero(outside)
        kinds, places = self._kind[leaving], there[leaving]
        owners = np.searchsorted(self.bounds, places, side="right") - 1
        if not self.doors.keys() >= set(np.unique(owners).tolist()):
            raise RuntimeError("a particle left for a region that isn't next door")
        fresh = self._proteins is not self.numbering  # the engine has started afresh
        self.numbering = self._proteins
        for other, door in self.doors.items():
            chosen = owners == other
            self._send(door, kinds[chosen], places[chosen], fresh=fresh)
        self.sent += len(leaving)
        found_kinds, found_places = [self._kind[~outside]], [there[~outside]]
        for door in self.doors.values():
            arrived, where = self._receive(door, fresh=fresh)
            found_kinds.append(arrived)
            found_places.append(where)
        self._kind = np.concatenate(found_kinds)
        self._place = np.concatenate(found_places) - self.first
        self.tick += 1

    def _send(self, door: Door, kinds: Whole, places: Whole, *, fresh: bool) -> None:
        if fresh:
            door.told.clear()
        new = set(np.unique(kinds).tolist()) - door.told
        door.told |= new
        slot = door.slot(self.tick, incoming=False)
        slot[0, : len(kinds)] = kinds
        slot[1, : len(kinds)] = places
        door.signal.send((len(kinds), fresh, {kind: self._proteins[kind] for kind in new}))

    def _receive(self, door: Door, *, fresh: bool) -> tuple[Whole, Whole]:
        start = time.perf_counter()
        copies, afresh, new = door.signal.recv()
        self.waited += time.perf_counter() - start
        if afresh:
            door.their_kinds = {}
        door.their_kinds |= new
        if new or afresh or fresh:
            learn = door.their_kinds if afresh or fresh else new
            mine = np.full(max(door.their_kinds, default=-1) + 1, -1, dtype=np.int64)
            if not (afresh or fresh):
                mine[: len(door.mine)] = door.mine
            for theirs, protein in learn.items():
                mine[theirs] = self._number(protein)
            door.mine = mine
        slot = door.slot(self.tick, incoming=True)
        return door.mine[slot[0, :copies]], slot[1, :copies].copy()


@dataclass(frozen=True)
class Report:
    seconds: float
    waited: float
    worked: float  # seconds of processor time
    sent: int
    before: int
    after: int
    counts: Mapping[str, int]  # of each label at the end, and of reactions


def measure(compartment: FastCompartment, ticks: int) -> tuple[float, Counter[str]]:
    reactions: Counter[str] = Counter()
    start = time.perf_counter()
    for _ in range(ticks):
        reactions += compartment.advance()
    return time.perf_counter() - start, reactions


def summed(compartment: FastCompartment, reactions: Counter[str]) -> Counter[str]:
    found = Counter({f"{name} reactions": n for name, n in reactions.items()})
    kinds = np.bincount(compartment._kind, minlength=len(compartment._proteins)).tolist()
    for protein, copies in zip(compartment._proteins, kinds, strict=True):
        text = str(protein)
        found[text if len(protein.children) < 2 else f"{protein.head}(...)"] += copies
    return +found


@dataclass(frozen=True)
class Job:
    name: str
    times: int
    regions: int
    ticks: int
    seed: int = 1
    separate: bool = False  # each process has a whole copy to itself


def work(
    job: Job, which: int, doors: dict[int, Door], ready: Barrier, reports: Queue[Report]
) -> None:
    whole = simulation_of(job.name, job.times, job.seed).compartment
    assert isinstance(whole, FastCompartment)
    compartment = whole
    if job.regions > 1 and not job.separate:
        assert not whole._inside
        assert not whole.light
        row = whole._space.layout.width if whole._space is not None else 1  # which stays whole
        bounds = [whole.places // row * n // job.regions * row for n in range(job.regions + 1)]
        compartment = region = Region.__new__(Region)
        region.become(whole, bounds, which, doors, job.seed)
    before = compartment.total
    ready.wait()
    start = time.process_time()
    seconds, reactions = measure(compartment, job.ticks)
    worked = time.process_time() - start
    waited, sent = (region.waited, region.sent) if compartment is not whole else (0.0, 0)
    counts = summed(compartment, reactions)
    reports.put(Report(seconds, waited, worked, sent, before, compartment.total, counts))


def run(job: Job) -> list[Report]:
    """The unsplit engine if there is one region."""
    context = mp.get_context("spawn")
    ready = context.Barrier(job.regions)
    reports: Queue[Report] = context.Queue()
    doors: list[dict[int, Door]] = [{} for _ in range(job.regions)]
    if job.regions > 1 and not job.separate:
        simulation = simulation_of(job.name, job.times, job.seed)
        in_space = simulation.config.space is not None
        room = 4 * (2 * simulation.store.total // job.regions)  # two slots of kinds and places
        for a in range(job.regions):
            for b in range(a + 1, a + 2 if in_space else job.regions):
                if b < job.regions:
                    ends = context.Pipe()
                    boxes = [context.RawArray(c_int64, room) for _ in range(2)]
                    doors[a][b] = Door(ends[0], boxes[0], boxes[1])
                    doors[b][a] = Door(ends[1], boxes[1], boxes[0])
    workers = [
        context.Process(target=work, args=(job, n, doors[n], ready, reports), daemon=True)
        for n in range(job.regions)
    ]
    for worker in workers:
        worker.start()
    found: list[Report] = []
    while len(found) < len(workers):
        try:
            found.append(reports.get(timeout=1))
        except Empty:
            if any(worker.exitcode for worker in workers):
                for worker in workers:
                    worker.terminate()
                raise RuntimeError(f"a region of {job} failed") from None
    for worker in workers:
        worker.join()
    return found


SPEEDS = (  # the program, how many times its size, ticks, and whether it grows with the regions
    ("bz_waves", 1, 240, False),
    ("bz_waves", 8, 60, False),
    ("nand", 16, 60, False),
    ("tsp", 16, 30, False),
    ("bz_waves", 1, 120, True),
    ("nand", 4, 60, True),
)


def speeds() -> None:
    print("                     regions  particles  ms per tick  speedup  waiting  crossing")
    for name, times, ticks, grows in SPEEDS:
        alone = 0.0
        for regions in (1, 4, 12):
            job = Job(name, times * regions if grows else times, regions, ticks)
            found = min((run(job) for _ in range(2)), key=lambda r: max(p.seconds for p in r))
            spent = 1000 * max(r.seconds for r in found) / ticks
            alone = alone or spent
            particles = sum(r.before for r in found)
            speedup = alone / spent * (regions if grows else 1)
            print(
                f"{name:<9} {'growing' if grows else 'same size':<10} {regions:>7}  "
                f"{particles:>9,}  {spent:>11.2f}  {speedup:>7.1f}  "
                f"{statistics.mean(r.waited / r.seconds for r in found):>7.0%}  "
                f"{sum(r.sent for r in found) / particles / ticks:>8.1%}",
                flush=True,
            )


def copies() -> None:
    """How much a computer slows down when its cores are busy with unrelated runs."""
    for name, times, ticks in (("bz_waves", 1, 100), ("nand", 4, 40)):
        for processes in (1, 4, 12):
            found = run(Job(name, times, processes, ticks, separate=True))
            spent = 1000 * statistics.mean(r.seconds for r in found) / ticks
            print(
                f"{name:<9} {processes:>3} separate copies  {spent:>6.2f} ms per tick", flush=True
            )


CHECKS = (("bz_waves", 160), ("nand", 200), ("tsp", 60), ("nand_nor", 200), ("fibonacci", 150))


def check(runs: int = 30) -> None:
    """Compare whole runs with split ones, in standard errors of the difference."""
    for name, ticks in CHECKS:
        totals: list[list[Counter[str]]] = []
        for regions in (1, 4):
            jobs = [Job(name, 1, regions, ticks, seed + 1000 * regions) for seed in range(runs)]
            with ThreadPoolExecutor(20 // regions) as pool:
                reports = list(pool.map(run, jobs))
            if name == "bz_waves":  # every one of its rules keeps the number of particles
                assert all(sum(r.before - r.after for r in found) == 0 for found in reports)
            totals.append([sum((Counter(r.counts) for r in f), Counter[str]()) for f in reports])
        apart = []
        for what in {key for counts in totals[0] + totals[1] for key in counts}:
            one, many = ([counts[what] for counts in group] for group in totals)
            error = math.hypot(*(statistics.stdev(v) / math.sqrt(runs) for v in (one, many)))
            gap = statistics.fmean(many) - statistics.fmean(one)
            if error and max(statistics.fmean(one), statistics.fmean(many)) >= 1:
                apart.append((gap / error, what, statistics.fmean(one), statistics.fmean(many)))
        spread = math.sqrt(statistics.fmean(z * z for z, *_ in apart))
        worst = max(apart, key=lambda item: abs(item[0]))
        print(
            f"{name:<10} spread {spread:.2f} over {len(apart)} measurements; furthest apart: "
            f"{worst[1]}, {worst[2]:.1f} whole and {worst[3]:.1f} split ({worst[0]:+.1f})",
            flush=True,
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif sys.argv[1:] == ["copies"]:
        copies()
    else:
        speeds()
