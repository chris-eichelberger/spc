"""Command-line entry point. Subcommands arrive in Phase 2 (see PLAN.md)."""

import argparse
from collections.abc import Sequence

from spc import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spc", description="Simulated Protein Computing")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    parser.print_help()
    return 0
