"""Command-line entry point."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from spc import __version__
from spc.config import Config, ConfigError, parse_config, read_text
from spc.runner import FINISHED, INTERRUPTED, load, new_folder, run_to_folder


def _whole_number(text: str) -> int:
    if not (text.isascii() and text.isdigit()):
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number")
    return int(text)


def _shown(measurement: int | None) -> str:
    return "-" if measurement is None else f"{measurement:,}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spc", description="Simulated Protein Computing")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(title="commands", dest="command")

    run = commands.add_parser("run", help="run a simulation and save its results")
    run.add_argument("config", type=Path, help="configuration file, such as programs/nand.json")
    run.add_argument("--seed", type=_whole_number, help="use this seed instead of the file's")
    run.add_argument("--ticks", type=_whole_number, help="run for this long instead")
    run.add_argument(
        "--out", type=Path, default=Path("runs"), help="where to make the results folder (runs/)"
    )
    return parser


def run_command(args: argparse.Namespace) -> int:
    config: Config = parse_config(read_text(args.config))
    changes = {"seed": args.seed, "ticks": args.ticks}
    config = config.model_copy(update={k: v for k, v in changes.items() if v is not None})
    simulation = load(args.config, config)
    name = args.config.stem
    if name == "config":  # repeating a saved run
        name = args.config.resolve().parent.name
    folder = new_folder(args.out, name)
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
    if cut_short := summary["searches_cut_short"]:
        counts = ", ".join(f"{name} {count:,}" for name, count in cut_short.items())
        print(
            f"spc: some enzymes gave up looking after {config.limits.tries:,} tries, so reactions "
            f"may have been missed ({counts}). To let them look further, raise limits.tries.",
            file=sys.stderr,
        )
    if summary["stopped"] == FINISHED:
        return 0
    print(f"spc: stopped early: {summary['stopped']}", file=sys.stderr)
    return 130 if summary["stopped"] == INTERRUPTED else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return run_command(args)
    except ConfigError as problem:
        text = str(problem).replace("\n", "\n  ")
        print(f"spc: {args.config}: {text}", file=sys.stderr)
    except OSError as problem:
        print(f"spc: {problem}", file=sys.stderr)
    return 2
