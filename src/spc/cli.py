"""Command-line entry point."""

import argparse
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from spc import __version__
from spc.config import Config, ConfigError, parse_config, read_text, with_setting
from spc.runner import FINISHED, INTERRUPTED, load, new_folder, run_to_folder
from spc.sweep import Average, Sweep, Vary, sweep_to_folder


def _whole_number(text: str) -> int:
    if not (text.isascii() and text.isdigit()):
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number")
    return int(text)


def _at_least(least: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        number = _whole_number(text)
        if number < least:
            raise argparse.ArgumentTypeError(f"should be at least {least}")
        return number

    return parse


def _setting(text: str) -> tuple[str, int]:
    if not (found := re.fullmatch(r"(\w+)=(-?[0-9]+)", text)):
        raise argparse.ArgumentTypeError(f"{text!r} should look like name=5")
    return found[1], int(found[2])


def _vary(text: str) -> Vary:
    """`name=1,2,5` or `name=0:100:10`, which includes both ends."""
    name, _, listed = text.partition("=")
    if found := re.fullmatch(r"(-?[0-9]+):(-?[0-9]+):([0-9]+)", listed):
        start, stop, step = map(int, found.groups())
        values = tuple(range(start, stop + 1, step)) if step else ()
    elif re.fullmatch(r"-?[0-9]+(,-?[0-9]+)*", listed):
        values = tuple(map(int, listed.split(",")))
    else:
        values = ()
    if not name or not values:
        raise argparse.ArgumentTypeError(
            f"{text!r} should look like name=1,2,5 or name=0:100:10 (start, stop, step)"
        )
    if len(set(values)) < len(values):
        raise argparse.ArgumentTypeError(f"{text!r} gives the same value twice")
    return Vary(name, values)


def _shown(measurement: int | None) -> str:
    return "-" if measurement is None else f"{measurement:,}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spc", description="Simulated Protein Computing")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(title="commands", dest="command")

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("config", type=Path, help="configuration file, such as programs/nand.json")
    shared.add_argument("--seed", type=_whole_number, help="use this seed instead of the file's")
    shared.add_argument(
        "--engine", choices=("fast", "reference"), help="which engine to use (fast)"
    )
    shared.add_argument("--ticks", type=_whole_number, help="run for this long instead")
    shared.add_argument(
        "--set", type=_setting, action="append", default=[], metavar="NAME=VALUE",
        help="change a constant, or places; can be repeated",
    )  # fmt: skip
    shared.add_argument(
        "--out", type=Path, default=Path("runs"), help="where to make the results folder (runs/)"
    )
    shared.add_argument("--plot", action="store_true", help="also draw the results")
    run = commands.add_parser("run", parents=[shared], help="run a simulation and save its results")
    run.set_defaults(action=run_command)

    sweep = commands.add_parser(
        "sweep", parents=[shared], help="repeat a run with many seeds, and average the results"
    )
    sweep.add_argument(
        "--runs", type=_at_least(2), default=20, help="how many, for each value (20)"
    )
    sweep.add_argument(
        "--vary", type=_vary, metavar="NAME=VALUES",
        help="also try several values of a constant, or of places: 1,2,5 or 0:100:10",
    )  # fmt: skip
    sweep.add_argument(
        "--jobs", type=_at_least(1), default=max(1, (os.process_cpu_count() or 1) - 1),
        help="how many runs at once (one fewer than the processors)",
    )  # fmt: skip
    sweep.set_defaults(action=sweep_command)

    plot = commands.add_parser("plot", help="draw the results of a run or a sweep")
    plot.add_argument(
        "config", type=Path, metavar="folder", help="results folder, such as runs/nand-001"
    )
    plot.add_argument(
        "--show", action="append", default=[], metavar="NAME",
        help="draw this measurement, instead of everything observed; can be repeated",
    )  # fmt: skip
    plot.add_argument(
        "--over-time", action="store_true",
        help="for a sweep over several values, draw whole runs, not just how they ended",
    )  # fmt: skip
    plot.add_argument(
        "--out", type=Path, help="the file to make: .png, .svg or .pdf (plot.png in the folder)"
    )
    plot.set_defaults(action=plot_command)
    return parser


def _load_config(args: argparse.Namespace) -> Config:
    config = parse_config(read_text(args.config))
    changes = {"seed": args.seed, "ticks": args.ticks, "engine": args.engine}
    config = config.model_copy(update={k: v for k, v in changes.items() if v is not None})
    for name, value in args.set:
        config = with_setting(config, name, value)
    return config


def _run_name(path: Path) -> str:
    # When repeating a saved run, its folder has the better name.
    return path.resolve().parent.name if path.stem == "config" else path.stem


def _warn_if_cut_short(cut_short: Mapping[str, int], tries: int) -> None:
    if cut_short:
        counts = ", ".join(f"{name} {count:,}" for name, count in cut_short.items())
        print(
            f"spc: some enzymes gave up looking after {tries:,} tries, so reactions "
            f"may have been missed ({counts}). To let them look further, raise limits.tries.",
            file=sys.stderr,
        )


def run_command(args: argparse.Namespace) -> int:
    config = _load_config(args)
    simulation = load(args.config, config)
    folder = new_folder(args.out, _run_name(args.config))
    summary = run_to_folder(simulation, folder)

    fired = sum(summary["reactions"].values())
    print(
        f"{summary['ticks']:,} ticks, {fired:,} reactions, {summary['seconds']:.1f} s, "
        f"seed {summary['seed']}"
    )
    rows = [(n, v["first"], v["last"]) for n, v in summary["observed"].items()]
    if rows:
        width = max(len("observed"), *(len(name) for name, _, _ in rows))
        print(f"\n{'observed':<{width}}  {'first':>10}  {'last':>10}")
        for name, first, last in rows:
            print(f"{name:<{width}}  {_shown(first):>10}  {_shown(last):>10}")
    print(f"\nSaved in {folder}")
    if args.plot:
        _plot(folder)
    if sample := summary["sample"]:
        print(
            f"\nThese are estimates from a sample: {sample['particles']:,} particles in "
            f"{sample['places']:,} places, each standing for {sample['each_stands_for']:,.3g}."
        )
    _warn_if_cut_short(summary["searches_cut_short"], config.limits.tries)
    if summary["stopped"] == FINISHED:
        return 0
    print(f"spc: stopped early: {summary['stopped']}", file=sys.stderr)
    return 130 if summary["stopped"] == INTERRUPTED else 1


def sweep_command(args: argparse.Namespace) -> int:
    config = _load_config(args)
    vary: Vary | None = args.vary
    if vary and vary.name in dict(args.set):
        raise ConfigError(f"{vary.name} is in both --set and --vary")
    sweep = Sweep(config, read_text(args.config.parent / config.enzymes), args.runs, vary)
    folder = new_folder(args.out, f"{_run_name(args.config)}-sweep")

    def progress(done: int) -> None:
        if sys.stderr.isatty():
            end = "\n" if done == len(sweep.jobs) else ""
            print(f"\r{done:,} of {len(sweep.jobs):,} runs", end=end, file=sys.stderr, flush=True)

    summary, at_end = sweep_to_folder(sweep, folder, args.jobs, progress)
    if summary["stopped"] == INTERRUPTED:
        print(f"\nspc: interrupted, so {folder} has only the runs that finished", file=sys.stderr)
        return 130
    each = f" for each of {len(vary.values)} values of {vary.name}" if vary else ""
    seeds = f"{summary['first_seed']} to {summary['first_seed'] + len(sweep.jobs) - 1}"
    print(f"{args.runs} runs{each}, {summary['seconds']:.1f} s, seeds {seeds}")
    _print_ends([a for a in at_end if a.measurement in sweep.measured], vary)
    print(f"\nSaved in {folder}")
    if args.plot:
        _plot(folder)
    _warn_if_cut_short(summary["searches_cut_short"], config.limits.tries)
    if early := summary["stopped_early"]:
        print(
            f"spc: {early} of {len(sweep.jobs)} runs reached a limit and stopped early (see "
            "runs.csv), so averages go no further than the ticks that every run completed",
            file=sys.stderr,
        )
        return 1
    return 0


def plot_command(args: argparse.Namespace) -> int:
    _plot(args.config, args.out, args.show, args.over_time)
    return 0


def _plot(
    folder: Path, out: Path | None = None, show: Sequence[str] = (), over_time: bool = False
) -> None:
    from spc import plot  # matplotlib is slow to load, so only when it's needed

    path = out or folder / ("plot-over-time.png" if over_time else "plot.png")
    plot.save(plot.read_picture(folder, show, over_time), path)
    print(f"Drawn in {path}")


def _print_ends(averages: Sequence[Average], vary: Vary | None) -> None:
    """The final averages, each with the range that probably holds the true one."""
    if not averages:
        return
    heading = [*([vary.name] if vary else []), "at the end", "average", "95% range"]
    rows = []
    for a in averages:
        low, high = a.band.low, a.band.high
        reach = "-" if low is None or high is None else f"{low:,.1f} to {high:,.1f}"
        key = [f"{a.value:,}"] if a.value is not None else []
        rows.append([*key, a.measurement, f"{a.band.mean:,.1f}", reach])
    widths = [max(map(len, column)) for column in zip(heading, *rows, strict=True)]
    print()
    for row in (heading, *rows):
        cells = [f"{cell:>{width}}" for cell, width in zip(row, widths, strict=True)]
        name = len(cells) - 3
        cells[name] = f"{row[name]:<{widths[name]}}"
        print("  ".join(cells))


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        action: Callable[[argparse.Namespace], int] = args.action
        return action(args)
    except ConfigError as problem:
        text = str(problem).replace("\n", "\n  ")
        print(f"spc: {args.config}: {text}", file=sys.stderr)
    except OSError as problem:
        print(f"spc: {problem}", file=sys.stderr)
    return 2
