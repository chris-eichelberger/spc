"""Runs a configuration, and saves the results in a folder."""

import csv
import json
import platform
import random
import secrets
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import TypedDict

from spc import __version__
from spc.config import Config, ConfigError, read_text
from spc.engine import Compartment, LimitReached, Limits
from spc.language import ParseError, parse_particle, parse_pattern, parse_program
from spc.mass import Masses, labels
from spc.observe import CountObserver, MinimumObserver, Observer, SumObserver
from spc.rules import BOUND, Pattern
from spc.storage import ExactCounts, Storage

type Row = dict[str, int | None]  # None where there was nothing to measure


class Change(TypedDict):
    first: int | None
    last: int | None


class Summary(TypedDict):
    """What `summary.json` holds."""

    stopped: str
    ticks: int
    seconds: float
    seed: int | None
    particles: int
    mass: Change | None  # None if the run doesn't conserve mass
    reactions: dict[str, int]
    searches_cut_short: dict[str, int]
    observed: dict[str, Change]
    most_common: dict[str, int]
    spc_version: str
    python_version: str


OBSERVERS: Mapping[str, Callable[[str, Pattern], Observer]] = {
    "count": CountObserver,
    "minimum": MinimumObserver,
    "sum": SumObserver,
}

FINISHED = "finished"
INTERRUPTED = "interrupted"


class Simulation:
    """A configured run. The same configuration and seed always give the same results."""

    def __init__(
        self, config: Config, source: str, store: Callable[[], Storage] = ExactCounts
    ) -> None:
        if config.seed is None:
            config = config.model_copy(update={"seed": secrets.randbelow(2**32)})
        self.config = config
        self.source = source
        self.tick = 0
        self.reactions: Counter[str] = Counter()

        constants = config.constants
        try:
            self.rules = parse_program(source, constants)
        except ParseError as problem:
            raise ConfigError(f"{config.enzymes}: {problem}") from None
        masses = None
        if config.conserve_mass:
            try:
                masses = Masses(self.rules, config.masses)
            except ValueError as problem:
                raise ConfigError(f"masses: {problem}") from None
        self.compartment = Compartment(
            self.rules,
            store(),
            config.places,
            random.Random(config.seed),
            Limits(**config.limits.model_dump()),
            masses,
        )

        known = {label for rule in self.rules.values() for label in labels(rule)}
        for i, infusion in enumerate(config.infuse):
            copies = infusion.copies
            if isinstance(copies, str):
                if copies[1:] not in constants:
                    raise ConfigError(f"infuse[{i}].copies: no value was given for {copies}")
                copies = constants[copies[1:]]
                if copies < 0:
                    raise ConfigError(f"infuse[{i}].copies: cannot be negative, but is {copies}")
            for j, text in enumerate(infusion.particles):
                try:
                    particle = parse_particle(text, self.rules, constants)
                    known.update(str(part.head) for part in particle.walk())
                    self.compartment.add(particle, copies)
                except (ParseError, LimitReached) as problem:
                    raise ConfigError(f"infuse[{i}].particles[{j}]: {problem}") from None

        for label in config.masses:
            if label not in known:
                raise ConfigError(f"masses: no particle in this run is labelled {label}")

        self.observers: list[Observer] = []
        for i, item in enumerate(config.observe):
            [(kind, text)] = item.model_dump(exclude={"name"}, exclude_none=True).items()
            try:
                pattern = parse_pattern(text, self.rules, constants)
                self.observers.append(OBSERVERS[kind](item.name, pattern))
            except ValueError as problem:
                raise ConfigError(f"observe[{i}].{kind}: {problem}") from None
        self.columns = ["tick", *(o.name for o in self.observers), "particles"]
        self.columns += [f"{name} reactions" for name in self.rules]
        for name in self.columns:
            if self.columns.count(name) > 1:
                raise ConfigError(f"observe: {name!r} is the name of a built-in column")

    @property
    def store(self) -> Storage:
        return self.compartment.store

    @property
    def mass(self) -> int | None:
        """The mass of everything there is, or None if the run doesn't conserve mass."""
        masses = self.compartment.masses
        return None if masses is None else self.store.sum(masses.of)

    def rows(self) -> Iterator[Row]:
        """Run, yielding measurements at the start, at each interval, and at the end.

        Reactions are counted since the previous row. Binding and releasing are not reactions.
        """
        yield self._row(Counter())
        recent: Counter[str] = Counter()
        while self.tick < self.config.ticks:
            fired = Counter(
                str((acting.children[0] if acting.head == BOUND else acting).head)
                for acting, reaction in self.compartment.tick()
                if reaction.kind == "react"
            )
            self.tick += 1
            recent += fired
            self.reactions += fired
            if self.tick % self.config.observe_every == 0 or self.tick == self.config.ticks:
                yield self._row(recent)
                recent = Counter()

    def _row(self, recent: Counter[str]) -> Row:
        row: Row = {"tick": self.tick}
        row |= {o.name: o.measure(self.store) for o in self.observers}
        row["particles"] = self.store.total
        return row | {f"{name} reactions": recent[name] for name in self.rules}


def load(path: Path, config: Config) -> Simulation:
    """Set up the run described by the configuration file at `path`."""
    return Simulation(config, read_text(path.parent / config.enzymes))


def new_folder(parent: Path, name: str) -> Path:
    """Create the first unused folder of name-001, name-002, ..."""
    parent.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        folder = parent / f"{name}-{number:03}"
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            number += 1


def run_to_folder(simulation: Simulation, folder: Path) -> Summary:
    """Run, saving results as they arrive. Returns the summary.

    The folder also gets the configuration and enzymes, so the run can be repeated from it.
    """
    save_inputs(folder, simulation.config, simulation.source)
    first: Row = {}
    last: Row = {}
    mass = simulation.mass
    stopped = FINISHED
    start = time.perf_counter()
    with (folder / "series.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, simulation.columns, lineterminator="\n")
        writer.writeheader()
        try:
            for last in simulation.rows():
                first = first or last
                writer.writerow(last)
        except LimitReached as reason:
            stopped = f"tick {simulation.tick + 1}: {reason}"
        except KeyboardInterrupt:
            stopped = INTERRUPTED
    summary: Summary = {
        "stopped": stopped,
        "ticks": simulation.tick,
        "seconds": round(time.perf_counter() - start, 3),
        "seed": simulation.config.seed,
        "particles": simulation.store.total,
        "mass": None if mass is None else {"first": mass, "last": simulation.mass},
        "reactions": {name: simulation.reactions[name] for name in simulation.rules},
        "searches_cut_short": dict(simulation.compartment.cut_short),
        "observed": {
            o.name: {"first": first[o.name], "last": last[o.name]} for o in simulation.observers
        },
        "most_common": {str(p): n for p, n in simulation.store.largest(20)},
        "spc_version": __version__,
        "python_version": platform.python_version(),
    }
    write_json(folder / "summary.json", summary)
    return summary


def save_inputs(folder: Path, config: Config, source: str) -> None:
    config = config.model_copy(update={"enzymes": "enzymes.spc"})
    (folder / "enzymes.spc").write_text(source, encoding="utf-8")
    write_json(folder / "config.json", config.model_dump(exclude_none=True))


def write_json(path: Path, data: Mapping[str, object]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
