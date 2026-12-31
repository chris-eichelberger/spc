# Sweeps

One run shows what happened once. A sweep repeats it with different seeds and averages the results:

```bash
uv run spc sweep programs/predation.json --runs 20
```

It can also try several values of one constant, or of `places` or `sample`:

```bash
uv run spc sweep programs/nand_cofactor.json --vary cofactor=0:2000:500
uv run spc sweep programs/fibonacci.json --vary places=3,5,10
```

| Option | Meaning |
|---|---|
| `--runs` | Runs for each value, at least 2. The default is 20. |
| `--vary` | `name=1,2,5`, or `name=0:100:10` for start, stop and step, with both ends included. |
| `--set` | Change a constant, `places` or `sample` for every run, as in `--set enzyme=500`. Also works with `spc run`. |
| `--jobs` | How many to run at once. Results don't depend on it. |
| `--seed`, `--ticks`, `--out` | As for `spc run`. The seed is the first one; each run takes the next. |

## Results

| File | Contents |
|---|---|
| `runs.csv` | One line per run: its seed, how it ended, its last measurements and its total reactions |
| `series.csv` | Averages at every tick |
| `ends.csv` | Averages at the end, with reactions counted over the whole run |
| `sweep.json` | What was varied, seeds and timing |
| `config.json`, `enzymes.spc` | What was run |

In `series.csv` and `ends.csv` each line is one measurement at one tick:

- `mean` is the average, and `runs` is how many runs had a value to average. A `minimum` is blank when nothing
  fits, so its average covers only runs where something did.
- `low` to `high` is the 95% range for the average, by Student's t.
- `spread` is the standard deviation between runs, and `smallest` and `largest` are the extremes.

To look closely at one run, repeat it with its seed and value from `runs.csv`:

```bash
uv run spc run runs/nand_cofactor-sweep-001/config.json --seed 42 --set cofactor=1000
```

## Reading the ranges

- **The range is about the average, not about single runs.** It narrows as runs are added; `spread` does not. To
  say where one run may fall, use `spread`, `smallest` and `largest`.
- **Expect some misses.** About 1 range in 20 won't hold the true average. Neighbouring ticks come from the same
  runs, so they tend to miss together.
- **An average can hide what every run does.** Runs that swing out of step, as in predation, average to a
  gentler swing than any of them has.
- **It assumes the average is roughly bell-shaped.** That is doubtful with few runs when most give the same
  value and a few are very different. Look at `runs.csv` in that case.
- **If a run reaches a limit and stops early,** the averages for that value go no further than the ticks all its runs
  completed. Going on without it would describe only the runs that stayed small.
