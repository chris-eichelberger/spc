# SPC: Simulated Protein Computing

Computation by large populations of small, tree-shaped programs ("enzymes") that bind, transform and
release data particles, loosely inspired by how proteins interact in a cell.

This is a Python rewrite of a Java research project (2004–2010). It can run simulations in a single
compartment; diffusion between compartments is still to come. [PLAN.md](PLAN.md) has the review of the
original and the phased plan.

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

Use `--seed`, `--ticks` and `--out` to override the seed, the length and where results go.

- [docs/configuration.md](docs/configuration.md): how to describe a run in JSON
- [docs/language.md](docs/language.md): how to write enzymes
- [docs/changes-since-2009.md](docs/changes-since-2009.md): how this differs from the Java version
- `programs/`: example programs. NAND, Fibonacci, TSP and predation are ready to run; the
  oscillator has enzymes but no configuration yet.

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
