# SPC: Simulated Protein Computing

[![Code mostly written by Claude Code](https://img.shields.io/badge/code_mostly_written_by-Claude_Code-D97757?logo=claude&logoColor=white)](#who-wrote-this)

Computation by large populations of small, tree-shaped programs ("enzymes") that bind, transform and
release data particles, loosely inspired by how proteins interact in a cell.

This is a Python rewrite of a Java research project (2004–2010). It can run simulations that are
well mixed, or spread over connected places with diffusion, membranes and channels. [PLAN.md](PLAN.md) has the
review of the original and the phased plan.

## Who wrote this

Most of the code here, with its tests and documentation, was written by [Claude Code](https://claude.com/claude-code), an AI
coding tool. It is based on an earlier Java project written by a human, who also sets the goals of this version, influences its
design and decides what goes in.

## Running a simulation

```bash
uv run spc run programs/nand.json
```

That prints a short report and saves the results in a new folder, `runs/nand-001/`:

| File | Contents |
|---|---|
| `series.csv` | Measurements over time, and how often each enzyme reacted |
| `summary.json` | How the run ended, final counts and timing |
| `config.json`, `enzymes.spc` | Everything needed to repeat the run exactly |

There are [two engines](docs/configuration.md#two-engines) that behave alike: a fast one, used by default, and a readable reference.

Use `--seed`, `--ticks` and `--out` to override the seed, the length and where results go, and `--set name=value` to
change a constant. To repeat a run with many seeds, or over a range of values, and average the results:

```bash
uv run spc sweep programs/nand_cofactor.json --runs 20 --vary cofactor=0:2000:500
```

To draw the results of either, which makes `plot.png` in their folder:

```bash
uv run spc plot runs/nand-001
```

- [docs/configuration.md](docs/configuration.md): how to describe a run in JSON
- [docs/language.md](docs/language.md): how to write enzymes
- [docs/sweeps.md](docs/sweeps.md): repeated runs, and how to read their averages
- [docs/plots.md](docs/plots.md): what the plots show
- [docs/changes-since-2009.md](docs/changes-since-2009.md): how this differs from the Java version
- [docs/results-since-2009.md](docs/results-since-2009.md): which of the 2009 results still stand
- [docs/research-notes.md](docs/research-notes.md): sources, where numbers came from, and open questions
- `programs/`: example programs. NAND, NAND against NOR, Fibonacci, TSP, predation, the Belousov-Zhabotinsky
  reaction, which pulses when stirred and makes waves when not, the daily clock of cyanobacteria, two neighbouring cells, a cell that
  traps sugar, a channel opened by a nerve signal and three reaction-rate experiments, all ready to run.

## Development

Requires [uv](https://docs.astral.sh/uv/), which installs Python 3.14 if needed.

```bash
uv sync                  # create the environment
uv run pytest            # run every check: tests, style and type hints
uv run ruff check --fix  # fix style problems
uv run ruff format       # format
uv run mypy              # check type hints alone
```

Code must follow the Ruff rules in `pyproject.toml` and carry complete type hints that pass mypy's strict
mode. `uv run pytest` fails otherwise.

The original Java project is expected in `reference/`, which is not versioned. Only
`spikes/fib5_replay.py` needs it.

## Licence

GNU General Public License, version 3 or later; see [LICENSE](LICENSE). Derived from SPC, copyright
(C) 2004–2009 Christopher N. Eichelberger and the University of North Carolina at Charlotte.
