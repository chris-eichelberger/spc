"""Runs a configuration, and saves the results in a folder."""

import csv
import json
import platform
import random
import secrets
import time
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import TypedDict

from spc import __version__
from spc.config import ChannelSettings, Config, ConfigError, Region, read_text
from spc.energy import ENERGY, energy_of
from spc.engine import Compartment, Engine, LimitReached, Limits
from spc.fast import FastCompartment
from spc.language import ParseError, parse_particle, parse_pattern, parse_program
from spc.mass import Masses, labels
from spc.observe import CountObserver, MinimumObserver, Observer, SumObserver, fits
from spc.rules import BOUND, Pattern
from spc.space import Chances, Channel, Connected, Layout, Membrane, Mixed, Space
from spc.storage import Contents, ExactCounts, Storage

type Row = dict[str, int | None]  # None where there was nothing to measure


class Change(TypedDict):
    first: int | None
    last: int | None


class EnergyChange(TypedDict):
    """What is held at the end is what was held at first, plus light, minus heat."""

    first: int
    last: int
    light: int  # absorbed
    heat: int


class Sample(TypedDict):
    """What was kept at the end, if the run was sampled. Amounts are then estimates."""

    particles: int
    places: int
    each_stands_for: float


class Summary(TypedDict):
    """What `summary.json` holds."""

    stopped: str
    ticks: int
    seconds: float
    seed: int | None
    particles: int
    sample: Sample | None
    mass: Change | None  # None if the run doesn't conserve mass
    energy: EnergyChange | None  # None if the run doesn't conserve energy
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
        if config.conserve_energy and ENERGY in self.rules:
            raise ConfigError(
                f"{config.enzymes}: energy is a spring, so no enzyme can have its name"
            )
        self.compartment = self._compartment(store, masses)

        known = {label for rule in self.rules.values() for label in labels(rule)}
        for i, infusion in enumerate(config.infuse):
            copies = self._amount(infusion.copies, f"infuse[{i}].copies")
            for j, text in enumerate(infusion.particles):
                try:
                    particle = parse_particle(text, self.rules, constants)
                    known.update(str(part.head) for part in particle.walk())
                    if config.conserve_energy:
                        energy_of(particle)  # fails if it makes no sense
                    self.compartment.add(particle, copies, self.regions.get(infusion.region or ""))
                except (LimitReached, ValueError) as problem:
                    raise ConfigError(f"infuse[{i}].particles[{j}]: {problem}") from None

        named = {"masses": set(config.masses)}
        if config.space:
            named["space.moves_per_1000"] = set(config.space.moves_per_1000)
            for i, membrane in enumerate(config.space.membranes):
                named[f"space.membranes[{i}]"] = set(membrane.passes_per_1000)
                for j, channel in enumerate(membrane.channels):
                    where = f"space.membranes[{i}].channels[{j}]"
                    named[where] = set(channel.passes_per_1000)
                    # A channel that can't exist would silently stay shut.
                    pattern = parse_pattern(channel.open, self.rules, constants)
                    named[f"{where}.open"] = set(labels(pattern)) - {BOUND}
        for setting, chosen in named.items():
            for label in sorted(chosen - ({"others"} if setting.startswith("space") else set())):
                if label not in known | self.rules.keys():
                    raise ConfigError(f"{setting}: no particle in this run is labelled {label}")

        self.observers: list[Observer] = []
        self._observed: dict[str, Contents] = {}  # where each one looks
        for i, item in enumerate(config.observe):
            [(kind, text)] = item.model_dump(exclude={"name", "region"}, exclude_none=True).items()
            try:
                pattern = parse_pattern(text, self.rules, constants)
                self.observers.append(OBSERVERS[kind](item.name, pattern))
                self._observed[item.name] = self._within(item.region)
            except ValueError as problem:
                raise ConfigError(f"observe[{i}].{kind}: {problem}") from None
        self.columns = ["tick", *(o.name for o in self.observers), "particles"]
        self.columns += [f"{name} reactions" for name in self.rules]
        for name in self.columns:
            if self.columns.count(name) > 1:
                raise ConfigError(f"observe: {name!r} is the name of a built-in column")

    def _compartment(self, store: Callable[[], Storage], masses: Masses | None) -> Engine:
        config = self.config
        space = self._space(store)
        limits = Limits(**config.limits.model_dump())
        light = self._amount(config.light, "light")
        energy = config.conserve_energy
        if config.engine == "fast":
            return FastCompartment(
                self.rules,
                space,
                config.seed,
                limits,
                masses,
                conserve_energy=energy,
                light=light,
                sample=config.sample,
            )
        rng = random.Random(config.seed)
        return Compartment(
            self.rules, space, rng, limits, masses, conserve_energy=energy, light=light
        )

    def _space(self, store: Callable[[], Storage]) -> Space:
        """Set up the places, and the regions that the configuration names."""
        self.regions: dict[str, Sequence[int]] = {}
        places, space = self.config.places, self.config.space
        if space is None:
            return Mixed(store(), places)
        width = space.width or places
        height = space.height or max(places // width, 1)
        layout = Layout(width, height, places // (width * height))
        if layout.places != places:
            raise ConfigError(f"space: {places} places can't be arranged with these sizes")
        for name, region in space.regions.items():
            try:
                self.regions[name] = self._region(layout, region)
            except ValueError as problem:
                raise ConfigError(f"space.regions.{name}: {problem}") from None
        moves = self._chances(space.moves_per_1000, "space.moves_per_1000")
        membranes = []
        for i, membrane in enumerate(space.membranes):
            where = f"space.membranes[{i}]"
            passes = self._chances(membrane.passes_per_1000, where)
            channels = [
                self._channel(channel, f"{where}.channels[{j}]")
                for j, channel in enumerate(membrane.channels)
            ]
            inside = frozenset(self.regions[membrane.around])
            membranes.append(Membrane(inside, passes, channels))
        try:
            return Connected(layout, moves, store, membranes)
        except ValueError as problem:
            raise ConfigError(f"space.moves_per_1000: {problem}") from None

    def _region(self, layout: Layout, region: Region) -> Sequence[int]:
        if region.just_inside is not None:
            found = layout.just_inside(self.regions[region.just_inside])
        elif region.just_outside is not None:
            found = layout.just_outside(self.regions[region.just_outside])
        else:
            x, y, z = (None if r is None else (r[0], r[1]) for r in (region.x, region.y, region.z))
            return layout.region(x, y, z)
        if not found:
            raise ValueError("has no places, as the other region fills the whole volume")
        return found

    def _channel(self, channel: ChannelSettings, setting: str) -> Channel:
        try:
            pattern = parse_pattern(channel.open, self.rules, self.config.constants)
        except ValueError as problem:
            raise ConfigError(f"{setting}.open: {problem}") from None
        return Channel(partial(fits, pattern), self._chances(channel.passes_per_1000, setting))

    def _chances(self, given: Mapping[str, int | str], setting: str) -> Chances:
        found = {label: self._amount(n, f"{setting}.{label}") for label, n in given.items()}
        for label, chance in found.items():
            if chance > 1000:
                raise ConfigError(f"{setting}.{label}: a chance out of 1,000 cannot be {chance}")
        return Chances(found.pop("others"), found)

    def _within(self, region: str | None) -> Contents:
        return self.store if region is None else self.compartment.within(self.regions[region])

    def _amount(self, amount: int | str, setting: str) -> int:
        """A number from the configuration, or the constant it names."""
        if isinstance(amount, int):
            return amount
        constants = self.config.constants
        if amount[1:] not in constants:
            raise ConfigError(f"{setting}: no value was given for {amount}")
        value = constants[amount[1:]]
        if value < 0:
            raise ConfigError(f"{setting}: cannot be negative, but is {value}")
        return value

    @property
    def store(self) -> Contents:
        return self.compartment.store

    @property
    def sample(self) -> Sample | None:
        kept = self.compartment
        if self.config.sample is None or not isinstance(kept, FastCompartment):
            return None
        return {
            "particles": kept.total,
            "places": kept.places,
            "each_stands_for": round(kept.scale, 3),
        }

    @property
    def mass(self) -> int | None:
        """The mass of everything there is, or None if the run doesn't conserve mass."""
        masses = self.compartment.masses
        return None if masses is None else self.store.sum(masses.of)

    @property
    def energy(self) -> int | None:
        """The energy of everything there is, or None if the run doesn't conserve energy."""
        return self.store.sum(energy_of) if self.compartment.conserve_energy else None

    def rows(self) -> Iterator[Row]:
        """Run, yielding measurements at the start, at each interval, and at the end.

        Reactions are counted since the previous row. Binding and releasing are not reactions.
        """
        yield self._row(Counter())
        recent: Counter[str] = Counter()
        while self.tick < self.config.ticks:
            fired = self.compartment.advance()
            self.tick += 1
            recent += fired
            self.reactions += fired
            if self.tick % self.config.observe_every == 0 or self.tick == self.config.ticks:
                yield self._row(recent)
                recent = Counter()

    def _row(self, recent: Counter[str]) -> Row:
        row: Row = {"tick": self.tick}
        row |= {o.name: o.measure(self._observed[o.name]) for o in self.observers}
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
    mass, energy = simulation.mass, simulation.energy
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
    energy_change: EnergyChange | None = None
    if energy is not None:
        energy_change = {
            "first": energy,
            "last": simulation.store.sum(energy_of),
            "light": simulation.compartment.absorbed,
            "heat": simulation.compartment.heat,
        }
    summary: Summary = {
        "stopped": stopped,
        "ticks": simulation.tick,
        "seconds": round(time.perf_counter() - start, 3),
        "seed": simulation.config.seed,
        "particles": simulation.store.total,
        "sample": simulation.sample,
        "mass": None if mass is None else {"first": mass, "last": simulation.mass},
        "energy": energy_change,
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
