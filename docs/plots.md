# Plots

Draw the results of a run or a sweep from its folder:

```bash
uv run spc plot runs/predation-001
```

That makes `plot.png` in the same folder, replacing any earlier one. To run and draw in one step, add `--plot` to
`spc run` or `spc sweep`.

| Option | Meaning |
|---|---|
| `--show` | Draw this measurement instead of everything observed, as in `--show "nand reactions"`. Repeat it for more. Any measurement in the results will do, including `particles`. |
| `--over-time` | For a sweep over several values, draw whole runs, with a line for each value. Makes `plot-over-time.png`. |
| `--out` | Save somewhere else. The name should end in `.png`, `.svg` or `.pdf`. |

## What is drawn

| Results | Plot |
|---|---|
| A run | Each measurement over time |
| A sweep | The average over time, with its 95% range shaded |
| A sweep with `--vary` | The average at the end against the value, with its 95% range as a bar |

- **Only things with the same unit share an axis.** Counts of particles go together, and so do reactions. Each `sum` and
  `minimum` gets a panel of its own.
- **Reactions over time are per tick,** averaged since the previous row of `series.csv`. Against a varied value,
  they are totals for the whole run.
- **Gaps are left as gaps.** A `minimum` has no value when nothing fits, which is not the same as zero.
- **Counts, reactions and positive sums start at zero,** so heights can be compared. Minimums don't.
- **The text underneath** says when runs stopped early, when a sweep was interrupted, and when an average leaves
  out some runs.

The ranges are for the average, not for single runs, and an average can look calmer than every run in it. See
[sweeps.md](sweeps.md). With `--vary`, the lines between dots only guide the eye: nothing was measured there.
