# Run configuration

A run is described by a JSON file, which names a file of enzymes written in the
[`.spc` language](language.md).

```json
{
  "enzymes": "nand_chain.spc",
  "seed": 1,
  "ticks": 200,
  "window": 100,
  "constants": { "data": 150 },
  "infuse": [
    { "copies": "$data", "particles": ["wire(0, 0)", "wire(0, 1)"] },
    { "copies": 50, "particles": ["nand(0, 1)"] }
  ],
  "observe": [
    { "name": "stage 1", "count": "wire(1, _)" }
  ]
}
```

| Setting | Meaning |
|---|---|
| `enzymes` | The `.spc` file, relative to this one. |
| `ticks` | How long to run. |
| `window` | How many particles are sampled each tick. |
| `infuse` | What is present at the start: this many `copies` of each of the `particles`. |
| `seed` | Optional. The same seed gives the same results. Without one, a seed is chosen and saved. |
| `constants` | Optional. Integers used as `$name` in the enzymes, `copies`, `particles` and `observe`. |
| `observe` | Optional. What to measure, described below. |
| `observe_every` | Optional. Measure only every so many ticks. The start and end are always measured. |
| `limits` | Optional, described below. |

Unknown settings, wrong types and mistakes in particles or patterns are reported before the run starts.

## What to measure

Each entry in `observe` has a name and one measurement:

```json
"observe": [
  { "name": "tours", "count": "tour(...)" },
  { "name": "shortest tour", "minimum": "tour(length, ...)" },
  { "name": "wolf energy", "sum": "wolf(energy)" }
]
```

- `count` is how many particles fit the pattern.
- `minimum` is the smallest value found in one place, and `sum` is all the values there added up. The pattern
  gives a name to that place, and to nothing else. Values that aren't integers are ignored. While nothing fits there is no minimum, so it is blank in
  `series.csv`, `null` in `summary.json` and `-` on screen.

## What happens in a tick

1. Up to `window` particles are drawn at random, without replacement.
2. Each enzyme among them gets one turn, in the order drawn, and can bind only what is in the window. It
   starts looking from a random place there. An enzyme that another enzyme has already bound loses its turn.
3. All the changes are applied together, so new particles can take part from the next tick.

## Limits

Enzymes can copy themselves, so a mistake can grow without end. A run stops with a message, keeping its
results so far, if it would exceed the first or second of these limits:

```json
"limits": { "particles": 1000000, "size": 1000, "tries": 10000 }
```

These are the defaults. `particles` is the total present; `size` is the number of labels and integers in
one particle. Particles also cannot nest more than 50 deep.

`tries` doesn't stop the run. It is how many particles one enzyme may test against its patterns, in one
tick, before giving up. Rules with several patterns that depend on each other can have a huge number of
combinations to try. If any enzyme reaches this limit, reactions may have been missed, so `spc run` says so
and `summary.json` counts them under `searches_cut_short`.

If a limit is reached partway through a tick, the final counts in `summary.json` include the part of that
tick already applied. `series.csv` holds only complete ticks.
