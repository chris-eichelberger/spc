"""Draws the results saved by `spc run` and `spc sweep`. Described in `docs/plots.md`."""

import csv
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import matplotlib as mpl
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from matplotlib.typing import RcKeyType
from pydantic import TypeAdapter, ValidationError

from spc.config import Config, ConfigError, parse_config, read_text
from spc.runner import FINISHED, Summary
from spc.sweep import SweepSummary

INK, QUIET, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
# In this order, neighbours can be told apart by colour-blind readers too.
COLOURS = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
)  # fmt: skip
LOW_TO_HIGH = LinearSegmentedColormap.from_list("low to high", ["#84b9f3", "#257de0", "#0e3d7e"])
STYLE: dict[RcKeyType, object] = {
    "text.parse_math": False,  # so that names can contain $
    "font.size": 9,
    "text.color": INK,
    "axes.labelcolor": QUIET,
    "xtick.labelcolor": QUIET,
    "ytick.labelcolor": QUIET,
    "svg.fonttype": "none",
}
NAME_SPACING = 12  # points between names at the ends of lines, or a legend is used instead
FORMATS = (".png", ".svg", ".pdf")


@dataclass(frozen=True)
class Line:
    """Points to join. NaN marks a gap, where there was nothing to measure."""

    name: str
    x: Sequence[float]
    y: Sequence[float]
    low: Sequence[float] = ()
    high: Sequence[float] = ()


@dataclass(frozen=True)
class Panel:
    """Lines that share a unit, and so can share an axis."""

    title: str
    unit: str
    lines: list[Line]
    legend: str = ""  # the setting whose values the lines stand for, if any


@dataclass(frozen=True)
class Picture:
    title: str
    notes: list[str]
    x_label: str
    panels: list[Panel]
    tested: bool = False  # each point is a value that was tried, not a moment in a run


@dataclass(frozen=True)
class _Point:
    """One measurement at one tick, for one value of whatever was varied."""

    value: int | None
    tick: int
    y: float
    low: float = math.nan
    high: float = math.nan
    runs: int = 1

    def scaled(self, by: float) -> _Point:
        return _Point(self.value, self.tick, self.y * by, self.low * by, self.high * by, self.runs)


type _Points = dict[str, list[_Point]]  # by measurement


def read_picture(folder: Path, show: Sequence[str] = (), over_time: bool = False) -> Picture:
    """Work out what to draw. `show` names measurements; otherwise it's everything observed.

    A sweep over several values shows the averages at the end, unless `over_time`.
    """
    if not (folder / "config.json").is_file():
        raise ConfigError("not a results folder, as made by spc run or spc sweep")
    config = parse_config(read_text(folder / "config.json"))
    if (folder / "sweep.json").is_file():
        return _sweep_picture(folder, config, show, over_time)
    summary = _read_json(folder / "summary.json", TypeAdapter(Summary))
    rows = _read_csv(folder / "series.csv")
    names = _choose(config, [n for n in rows[0] if n != "tick"], show)
    points = {n: [_Point(None, int(r["tick"]), _number(r[n])) for r in rows] for n in names}
    notes = [f"One run, seed {summary['seed']}"]
    if summary["stopped"] != FINISHED:
        notes.append(f"Stopped early: {summary['stopped']}")
    return Picture(folder.resolve().name, notes, "tick", _time_panels(config, points, None))


def _sweep_picture(folder: Path, config: Config, show: Sequence[str], over_time: bool) -> Picture:
    summary = _read_json(folder / "sweep.json", TypeAdapter(SweepSummary))
    vary = summary["vary"]
    at_end = vary is not None and not over_time
    rows = _read_csv(folder / ("ends.csv" if at_end else "series.csv"))
    names = _choose(config, list(dict.fromkeys(row["measurement"] for row in rows)), show)
    key = vary if vary in (None, "places") else f"${vary}"
    points: _Points = {name: [] for name in names}
    last: dict[int | None, int] = {}  # the last tick that every run reached, for each value
    for row in rows:
        value = int(row[key]) if key else None
        tick = int(row["tick"])
        last[value] = max(tick, last.get(value, 0))
        if row["measurement"] in points:
            mean, low, high = (_number(row[column]) for column in ("mean", "low", "high"))
            points[row["measurement"]].append(
                _Point(value, tick, mean, low, high, int(row["runs"]))
            )

    each = f" for each {vary}" if vary else ""
    marks = "Bars (hidden if smaller than the dots)" if at_end else "Shading"
    notes = [
        f"Average of {summary['runs']} runs{each}. "
        f"{marks}: {summary['confidence']:.0%} range for the average, not for single runs"
    ]
    if missing := [v for v in summary["values"] if v not in last]:
        notes.append(f"Not finished, so not shown: {vary} = {', '.join(map(str, missing))}")
    if early := summary["stopped_early"]:
        reach = f"tick {min(last.values()):,}"
        if len(set(last.values())) > 1:
            reach = f"ticks {min(last.values()):,} to {max(last.values()):,}, depending on {vary}"
        notes.append(f"{early} runs hit a limit, so averages end at {reach}")
    if partial := [n for n in names if any(p.runs < summary["runs"] for p in points[n])]:
        notes.append(f"Some averages leave out runs with nothing to measure: {', '.join(partial)}")

    title = folder.resolve().name
    if not at_end:
        return Picture(title, notes, "tick", _time_panels(config, points, vary))
    if len(set(last.values())) == 1:
        notes.insert(0, f"At tick {max(last.values()):,}")
    values = sorted(v for v in last if v is not None)
    lines = {name: _line(name, values, {p.value: p for p in points[name]}) for name in names}
    panels = _group(config, lines, "reactions in total")
    return Picture(title, notes, vary or "", panels, tested=True)


def _time_panels(config: Config, points: _Points, vary: str | None) -> list[Panel]:
    """One line for each measurement or, when a setting varied, for each of its values."""
    ticks: dict[int | None, list[int]] = {}
    for p in (p for found in points.values() for p in found):
        ticks.setdefault(p.value, []).append(p.tick)
    lines: dict[str, list[Line]] = {}
    for name, found in points.items():
        lines[name] = []
        for value in sorted(ticks, key=lambda v: v or 0):
            moments = sorted(set(ticks[value]))
            at = {p.tick: p for p in found if p.value == value}
            if _kind(config, name) == "reactions":
                # They were counted since the previous row, so the first row has none.
                at = {b: at[b].scaled(1 / (b - a)) for a, b in pairwise(moments) if b in at}
            lines[name].append(_line(name if value is None else f"{value:,}", moments, at))
    if vary is None:
        return _group(config, {n: line for n, [line] in lines.items()}, "reactions per tick")
    return [
        Panel(name, _unit(config, name, "reactions per tick"), found, legend=vary)
        for name, found in lines.items()
    ]


def _line(name: str, xs: Sequence[int], at: dict[int, _Point] | dict[int | None, _Point]) -> Line:
    nothing = _Point(None, 0, math.nan)
    found = [dict(at).get(x, nothing) for x in xs]
    return Line(name, xs, [p.y for p in found], [p.low for p in found], [p.high for p in found])


def _group(config: Config, lines: dict[str, Line], reactions: str) -> list[Panel]:
    """Counts share a panel, and so do reactions. A sum or a minimum has a unit of its own."""
    panels: list[Panel] = []
    shared: dict[str, list[Line]] = {}
    for name, line in lines.items():
        kind, unit = _kind(config, name), _unit(config, name, reactions)
        alike = sum(_kind(config, other) == kind for other in lines)
        if kind in ("sum", "minimum") or alike == 1 or alike > len(COLOURS):
            panels.append(Panel(name, unit, [line]))
        elif kind in shared:
            shared[kind].append(line)
        else:
            shared[kind] = [line]
            panels.append(Panel("", unit, shared[kind]))
    return panels


def _kind(config: Config, name: str) -> str:
    for item in config.observe:
        if item.name == name:
            return "sum" if item.sum else "minimum" if item.minimum else "count"
    return "count" if name == "particles" else "reactions"


def _unit(config: Config, name: str, reactions: str) -> str:
    units = {"count": "particles", "sum": "sum", "minimum": "minimum", "reactions": reactions}
    return units[_kind(config, name)]


def _choose(config: Config, known: Sequence[str], show: Sequence[str]) -> list[str]:
    for name in show:
        if name not in known:
            raise ConfigError(f"there is no {name!r} to show; choose from {', '.join(known)}")
    observed = [item.name for item in config.observe if item.name in known]
    return list(dict.fromkeys(show)) or observed or ["particles"]


def _number(text: str) -> float:
    return float(text) if text else math.nan


def _read_csv(path: Path) -> list[dict[str, str]]:
    rows = list(csv.DictReader(read_text(path).splitlines()))
    if not rows:
        raise ConfigError(f"{path.name} has no results in it")
    return rows


def _read_json[T](path: Path, kind: TypeAdapter[T]) -> T:
    try:
        return kind.validate_json(read_text(path))
    except ValidationError:
        raise ConfigError(f"{path.name} is damaged, or from another version of spc") from None


def draw(picture: Picture) -> Figure:
    columns = 1 if len(picture.panels) <= 3 else 2
    rows = math.ceil(len(picture.panels) / columns)
    with mpl.rc_context(STYLE):
        figure = Figure(figsize=(7.5 if columns == 1 else 12, 1 + 2.6 * rows), layout="constrained")
        figure.suptitle(picture.title, x=0.01, ha="left", fontsize=12, fontweight="bold")
        grid = figure.subplots(rows, columns, squeeze=False)
        spaces = list(grid.flat)
        xs = [x for panel in picture.panels for line in panel.lines for x in line.x]
        margin = 0.02 * (max(xs) - min(xs)) or 1
        for axes in spaces[len(picture.panels) :]:
            axes.remove()
        for axes, panel in zip(spaces, picture.panels, strict=False):
            _draw_panel(axes, panel, picture)
            axes.set_xlim(min(xs) - margin, max(xs) + margin)  # so that panels line up
        for axes in spaces[max(0, len(picture.panels) - columns) : len(picture.panels)]:
            axes.set_xlabel(picture.x_label)
        figure.supxlabel("\n".join(picture.notes), x=0.01, ha="left", fontsize=8, color=QUIET)
        figure.draw_without_rendering()  # settles the layout, to see which names would collide
        for axes, panel in zip(spaces, picture.panels, strict=False):
            _name_lines(axes, panel)
    return figure


def save(picture: Picture, path: Path) -> None:
    if path.suffix.lower() not in FORMATS:
        raise ConfigError(f"cannot save {path.name}: the name should end in {', '.join(FORMATS)}")
    figure = draw(picture)
    with mpl.rc_context(STYLE):
        figure.savefig(path, dpi=160)


def _colours(panel: Panel) -> list[str | tuple[float, float, float, float]]:
    if not panel.legend:
        return list(COLOURS[: len(panel.lines)])
    # The values of a setting have an order, so they go from light to dark.
    top = max(1, len(panel.lines) - 1)
    return [LOW_TO_HIGH(i / top) for i in range(len(panel.lines))]


def _draw_panel(axes: Axes, panel: Panel, picture: Picture) -> None:
    for line, colour in zip(panel.lines, _colours(panel), strict=True):
        alone = [i for i in range(len(line.y)) if _is_alone(line.y, i)]
        axes.plot(
            line.x, line.y, color=colour, linewidth=2, solid_capstyle="round",
            solid_joinstyle="round", marker="o", markersize=7 if picture.tested else 4,
            markeredgecolor="white", markevery=None if picture.tested else alone,
            clip_on=False, zorder=3,
        )  # fmt: skip
        if picture.tested:
            axes.vlines(line.x, line.low, line.high, color=colour, linewidth=1.5)
        elif line.low:
            axes.fill_between(line.x, line.low, line.high, color=colour, alpha=0.15, linewidth=0)
    numbers = [n for line in panel.lines for n in (*line.y, *line.low) if not math.isnan(n)]
    if panel.unit != "minimum" and min(numbers, default=0) >= 0:
        axes.set_ylim(bottom=0)
        if not any(numbers):
            axes.set_ylim(top=1)
    if panel.title:
        axes.set_title(panel.title, loc="left", fontsize=10)
    axes.set_ylabel(panel.unit)
    axes.yaxis.set_major_formatter(lambda y, _: f"{y:,.10g}")
    axes.xaxis.set_major_formatter(lambda x, _: f"{x:,.10g}")
    axes.xaxis.set_major_locator(MaxNLocator(integer=True, steps=[1, 2, 5, 10]))
    axes.grid(axis="y", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.spines[["top", "right", "left"]].set_visible(False)
    axes.spines["bottom"].set_color(BASELINE)
    axes.tick_params(length=0)


def _is_alone(ys: Sequence[float], i: int) -> bool:
    """Whether a point has no neighbour to be joined to, so that a line would not show it."""
    beside = [*ys[max(0, i - 1) : i], *ys[i + 1 : i + 2]]
    return not math.isnan(ys[i]) and all(map(math.isnan, beside))


def _name_lines(axes: Axes, panel: Panel) -> None:
    """Name lines where they end or, if the names would collide, in a legend."""
    if len(panel.lines) == 1 and not panel.legend:
        return
    if not panel.legend and _ends_apart(axes, panel.lines):
        for line in panel.lines:
            axes.annotate(
                line.name, (line.x[-1], line.y[-1]), xytext=(8, 0),
                textcoords="offset points", va="center", annotation_clip=False,
            )  # fmt: skip
        return
    keys = list(zip(panel.lines, _colours(panel), strict=True))
    if len(keys) > len(COLOURS):  # a gradual scale: some of its steps are enough
        last = len(COLOURS) - 1
        keys = [keys[round(i * (len(keys) - 1) / last)] for i in range(last + 1)]
    legend = axes.legend(
        [Line2D([], [], color=colour, linewidth=2) for _, colour in keys],
        [line.name for line, _ in keys],
        title=panel.legend, loc="upper left", bbox_to_anchor=(1.01, 1), frameon=False,
    )  # fmt: skip
    legend.get_title().set_color(QUIET)


def _ends_apart(axes: Axes, lines: Sequence[Line]) -> bool:
    if any(math.isnan(line.y[-1]) for line in lines) or len({line.x[-1] for line in lines}) > 1:
        return False
    heights = sorted(_heights(axes, lines))
    return all(b - a >= NAME_SPACING for a, b in pairwise(heights))


def _heights(axes: Axes, lines: Sequence[Line]) -> Iterator[float]:
    """How high each line ends, in points."""
    for line in lines:
        yield axes.transData.transform((line.x[-1], line.y[-1]))[1] * 72 / axes.figure.dpi
