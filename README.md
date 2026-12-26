# SPC: Simulated Protein Computing

Computation by large populations of small, tree-shaped programs ("enzymes") that bind, transform and
release data particles, loosely inspired by how proteins interact in a cell.

This is a Python rewrite of a Java research project (2004–2010). It is at an early stage: only a stub
command exists so far, plus the enzyme language as a library. See [PLAN.md](PLAN.md) for the review of
the original and the phased plan, [docs/language.md](docs/language.md) for the enzyme language, and
`programs/` for the enzymes of the original experiments.

## Development

Requires [uv](https://docs.astral.sh/uv/), which installs Python 3.14 if needed.

```bash
uv sync                  # create the environment
uv run spc --help        # run the command
uv run pytest            # test
uv run ruff check        # lint
uv run ruff format       # format
```

The original Java project is expected in `reference/`, which is not versioned. Only
`spikes/fib5_replay.py` needs it.

## Licence

GNU General Public License, version 3 or later; see [LICENSE](LICENSE). Derived from SPC, copyright
(C) 2004–2009 Christopher N. Eichelberger and the University of North Carolina at Charlotte.
