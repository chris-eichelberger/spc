"""Repeats a run with many seeds, and over several values of one setting, then averages."""

import csv
import secrets
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import TypedDict

from spc import __version__
from spc.bands import CONFIDENCE, Band, band
from spc.config import Config, with_setting
from spc.engine import LimitReached
from spc.runner import FINISHED, INTERRUPTED, Row, Simulation, save_inputs, write_json


@dataclass(frozen=True)
class Vary:
    """One setting, and the values to try."""

    name: str
    values: tuple[int, ...]


@dataclass(frozen=True)
class Run:
    """What came of one run."""

    value: int | None  # of the setting that varies, if any
    seed: int
    stopped: str
    rows: list[Row]
    reactions: dict[str, int]
    cut_short: dict[str, int]


@dataclass(frozen=True)
class Average:
    value: int | None
    tick: int
    measurement: str
    band: Band


class SweepSummary(TypedDict):
    """What `sweep.json` holds."""

    stopped: str
    vary: str | None
    values: list[int]
    runs: int  # for each value
    first_seed: int
    confidence: float
    seconds: float
    stopped_early: int
    searches_cut_short: dict[str, int]
    spc_version: str


class Sweep:
    """Checked when made, so mistakes are reported before anything runs."""

    def __init__(self, config: Config, source: str, runs: int, vary: Vary | None = None) -> None:
        first = secrets.randbelow(2**32) if config.seed is None else config.seed
        self.config = config.model_copy(update={"seed": first})
        self.source = source
        self.runs = runs
        self.vary = vary
        self.values: Sequence[int | None] = vary.values if vary else (None,)
        self.jobs: list[tuple[int | None, Config]] = []
        for value in self.values:
            changed = self.config
            if vary and value is not None:
                changed = with_setting(changed, vary.name, value)
            made = Simulation(changed, source)
            self.measured = {o.name for o in made.observers}
            # Every run has a seed of its own, so the averages for two values are independent.
            for _ in range(runs):
                seed = first + len(self.jobs)
                self.jobs.append((value, made.config.model_copy(update={"seed": seed})))

    def results(self, workers: int) -> Iterator[Run]:
        """Every run, in order. The results don't depend on the number of workers."""
        pool = ProcessPoolExecutor(min(workers, len(self.jobs)))
        try:
            yield from pool.map(_run, self.jobs, [self.source] * len(self.jobs))
        except BaseException:
            pool.terminate_workers()
            raise
        finally:
            pool.shutdown()


def _run(job: tuple[int | None, Config], source: str) -> Run:
    value, config = job
    assert config.seed is not None
    simulation = Simulation(config, source)
    rows: list[Row] = []
    stopped = FINISHED
    try:
        rows.extend(simulation.rows())
    except LimitReached as reason:
        stopped = f"tick {simulation.tick + 1}: {reason}"
    reactions = {name: simulation.reactions[name] for name in simulation.rules}
    cut_short = dict(simulation.compartment.cut_short)
    return Run(value, config.seed, stopped, rows, reactions, cut_short)


def averages(runs: Sequence[Run]) -> Iterator[Average]:
    """The average of every column at every tick, for runs that share a value.

    If a run stopped early, all the averages stop there too. Going on with the others would
    show only the runs that did not reach a limit, which are not typical.
    """
    for rows in zip(*(run.rows for run in runs), strict=False):
        tick = rows[0]["tick"]
        assert tick is not None
        for name in rows[0]:
            if name != "tick" and (found := [v for row in rows if (v := row[name]) is not None]):
                yield Average(runs[0].value, tick, name, band(found))


def ends(runs: Sequence[Run]) -> Iterator[Average]:
    """The averages at the last tick every run reached, with reactions counted from the start."""
    length = min(len(run.rows) for run in runs)
    last: list[Run] = []
    for run in runs:
        end = dict(run.rows[length - 1])
        for name in run.reactions:
            column = f"{name} reactions"
            end[column] = sum(row[column] or 0 for row in run.rows[:length])
        last.append(Run(run.value, run.seed, run.stopped, [end], {}, {}))
    return averages(last)


def sweep_to_folder(
    sweep: Sweep, folder: Path, workers: int, progress: Callable[[int], None] = lambda _: None
) -> tuple[SweepSummary, list[Average]]:
    """Run everything and save it. Returns the summary and the averages at the end."""
    save_inputs(folder, sweep.config, sweep.source)
    name = sweep.vary.name if sweep.vary else None
    key = [name if name == "places" else f"${name}"] if name else []
    band_columns = [field.name for field in fields(Band)]
    at_end: list[Average] = []
    stopped, early, done = FINISHED, 0, 0
    cut_short: dict[str, int] = {}
    start = time.perf_counter()
    with (
        (folder / "runs.csv").open("w", newline="", encoding="utf-8") as runs_file,
        (folder / "series.csv").open("w", newline="", encoding="utf-8") as series_file,
        (folder / "ends.csv").open("w", newline="", encoding="utf-8") as ends_file,
    ):
        runs_csv, series_csv, ends_csv = (
            csv.writer(file, lineterminator="\n") for file in (runs_file, series_file, ends_file)
        )
        for writer in (series_csv, ends_csv):
            writer.writerow([*key, "tick", "measurement", *band_columns])
        group: list[Run] = []
        try:
            for run in sweep.results(workers):
                end = run.rows[-1] | {f"{n} reactions": c for n, c in run.reactions.items()}
                if not done:
                    runs_csv.writerow([*key, "seed", "stopped", *end])
                runs_csv.writerow([*_key(name, run.value), run.seed, run.stopped, *end.values()])
                runs_file.flush()
                early += run.stopped != FINISHED
                for enzyme, count in run.cut_short.items():
                    cut_short[enzyme] = cut_short.get(enzyme, 0) + count
                done += 1
                progress(done)
                group.append(run)
                if len(group) == sweep.runs:
                    series_csv.writerows(_cells(name, a) for a in averages(group))
                    finals = list(ends(group))
                    ends_csv.writerows(_cells(name, a) for a in finals)
                    at_end += finals
                    group = []
        except KeyboardInterrupt:
            stopped = INTERRUPTED
    summary: SweepSummary = {
        "stopped": stopped,
        "vary": name,
        "values": list(sweep.vary.values) if sweep.vary else [],
        "runs": sweep.runs,
        "first_seed": sweep.jobs[0][1].seed or 0,
        "confidence": CONFIDENCE,
        "seconds": round(time.perf_counter() - start, 3),
        "stopped_early": early,
        "searches_cut_short": cut_short,
        "spc_version": __version__,
    }
    write_json(folder / "sweep.json", summary)
    return summary, at_end


def _key(name: str | None, value: int | None) -> list[int | None]:
    return [value] if name else []


def _cells(name: str | None, average: Average) -> list[object]:
    numbers = (round(n, 6) if isinstance(n, float) else n for n in astuple(average.band))
    return [*_key(name, average.value), average.tick, average.measurement, *numbers]
