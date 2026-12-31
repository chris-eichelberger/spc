# Run configuration

A run is described by a JSON file, which names a file of enzymes written in the
[`.spc` language](language.md).

```json
{
  "enzymes": "nand_chain.spc",
  "seed": 1,
  "ticks": 200,
  "places": 10,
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
| `places` | The volume, as a number of places where particles can meet. See [below](#what-happens-in-a-tick). |
| `infuse` | What is present at the start: this many `copies` of each of the `particles`. |
| `seed` | Optional. The same seed gives the same results. Without one, a seed is chosen and saved. |
| `constants` | Optional. Integers used as `$name` in the enzymes, `copies`, `particles` and `observe`. |
| `observe` | Optional. What to measure, described below. |
| `observe_every` | Optional. Measure only every so many ticks. The start and end are always measured. |
| `conserve_mass`, `masses` | Optional. [No reaction can create or destroy mass](#conserving-mass). |
| `conserve_energy`, `light` | Optional. [Only light can add energy](#conserving-energy). |
| `space` | Optional. [Places that keep their contents](#places-that-keep-their-contents), and how particles move between them. |
| `limits` | Optional, described below. |
| `sample` | Optional. The most particles to keep. [Each then stands for many](#sampling-a-large-volume). |
| `engine` | Optional: `fast`, the default, or `reference`. See [below](#two-engines). |

Unknown settings, wrong types and mistakes in particles or patterns are reported before the run starts.

## What to measure

Each entry in `observe` has a name and one measurement:

```json
"observe": [
  { "name": "tours", "count": "tour(...)" },
  { "name": "shortest tour", "minimum": "tour(length, ...)" },
  { "name": "wolf energy", "sum": "wolf(energy(e))" }
]
```

- `count` is how many particles fit the pattern.
- `minimum` is the smallest value found in one place, and `sum` is all the values there added up. The pattern
  gives a name to that place, and to nothing else. Values that aren't integers are ignored. While nothing fits there is no minimum, so it is blank in
  `series.csv`, `null` in `summary.json` and `-` on screen.

## What happens in a tick

1. Every particle lands in one of the `places` at random, wherever it was before. With `space`, it moves to a
   neighbouring place or stays.
2. Each enzyme gets one turn, in random order, and can bind only what is in the same place. If several
   particles there would do, it picks at random. An enzyme that another has already bound loses its turn.
3. All the changes are applied together, so new particles can take part from the next tick.

### Choosing the number of places

As in a real solution, reactions speed up when there is more to react, and slow down when the same
particles are spread over a larger volume. With E enzymes and S substrates in V places:

- When both are scarce (well under one per place), about E·S/V react per tick. This is the law of mass action.
- When substrate is plentiful, nearly every enzyme finds some, so about E react per tick. Enzymes that
  [hold on](language.md#holding-on) to their substrate are slower, by as much as their rule says.
- Particles that take no part make no difference.

A reaction that needs three scarce particles is much slower, as all three must land in one place: a given three
do so once in V² ticks. Fewer places make programs with such reactions finish sooner. To make a run larger at
the same speed, multiply `places` and every `copies` by the same number; only the last few particles to
react will then take longer to meet.

### Sampling a large volume

With `"sample": 100000`, a run never keeps more than that many particles from one tick to the next, however many there should be. When there are
more, it keeps a random share of the particles and the same share of the `places`, which leaves the sample about half full.

This works because particles are as crowded as before, so they react as often. The places that are kept stand for the ones that aren't. Counts, sums and
reactions are multiplied to give estimates for the whole volume, and `summary.json` says how many particles each one stands for.

- *Error.* It falls as one over the square root of the particles kept: four times the sample halves it. To check a program, compare a few values:
  [`spc sweep`](sweeps.md) can vary `sample`.
- *Rare particles get lost.* If each particle stands for 100, a kind with 5 copies is lost 95% of the time. A lost kind can't come back unless a reaction
  makes it. So a `minimum` may miss the best answer, and a population that is sometimes small may die out when it shouldn't.
- *A sample is a smaller volume,* and nothing more. If you know from the start how large a run will be, fewer `places` and `copies` do the same.
  It helps when a population grows by an unknown amount, and it gives results for the volume you meant.
- *Mass and energy* balance in every reaction, but totals are estimates, so they balance only on average.
- It needs the fast engine and a well-mixed volume, not `space`. `limits.particles` still applies, to the particles that are kept.

## Places that keep their contents

Normally everything is well mixed: particles forget where they were, and position means nothing. With `space`, places keep
their contents and connect to their neighbours, so one part of the volume can differ from another.

```json
"places": 20,
"space": {
  "layout": "line",
  "moves_per_1000": { "others": "$drift", "a_to_b": 0, "b_to_a": 0 },
  "regions": { "left": { "x": [0, 9] }, "right": { "x": [10, 19] } }
},
"infuse": [ { "copies": 200, "particles": ["a_to_b()"], "region": "left" } ],
"observe": [ { "name": "A on the left", "count": "A()", "region": "left" } ]
```

- `layout` says how places connect. `places` is always the total.

  | Layout | Sizes to give | Neighbours | Suits |
  |---|---|---:|---|
  | `line` | none | 2 | Gradients, and the simplest tests |
  | `hexagons` | `width` | 6 | A membrane, or a sheet of cells |
  | `layers` | `width` and `height` | 12 | The inside of a cell |

  Layers are hexagon sheets stacked as closely as oranges in a crate, so each place also touches 3 above and 3 below. All neighbours are
  equally far away, and particles spread almost equally in every direction. On a square grid they would favour its axes.
- `moves_per_1000` is the chance, in each tick, that a particle takes any one of its connections, out of 1,000. Give one
  for each label that differs, and one for all the `others`; 0 keeps a particle where it is. An enzyme's label is its name. A
  particle takes at most one connection in a tick, so the most is 500 on a line, 166 in hexagons and 83 in layers. With more
  connections, the same chance spreads particles faster: for places of the same volume, about 2.5 times as fast in layers as
  in a grid of cubes, and in hexagons 1.7 times as fast as in a grid of squares.
- `regions` names blocks of places by their first and last column `x`, row `y` and layer `z`, counted from 0. Leave one out to
  include all of it. `{ "just_outside": "cell" }` is the places that touch the region `cell` from outside, and `just_inside` those
  of its own that touch the outside. List `cell` first.
- `region` in `infuse` puts each copy in a place of that region at random; without it, anywhere. In `observe`, it
  measures only there.

Movement is random and equally likely both ways, so more particles leave the fuller side simply because more are there. That is
diffusion, and nothing is gained or lost. A bound enzyme moves as slowly as its slowest part. Light still lands anywhere.

`programs/two_cells.json` is a small example. Reactions among scarce particles are slower than when well mixed, because
the particles must first find each other.

### How big a place should be

A place is where particles can meet, so its size is part of the model. Two rules keep it from deciding the result:

1. **Not too big.** Nothing inside a place has a position, so a place must be narrower than whatever you want to see, such as a gradient or the front of
   a wave. It should also hold only a few of each scarce particle. An enzyme takes one at a time, so in a crowded place the rest wait.
2. **Not too small, if reactions nearly always succeed.** Two particles that part are likely to meet again soon, and smaller places make that more
   common. If a reaction succeeds with a small chance at each meeting, this hardly matters.

*How small a chance is enough?* Two particles need, on average, `places x (1 / chance + repeats)` ticks to react. Without `repeats` there is
no effect of movement. If only one of the two moves, at the speeds given:

| Layout | `moves_per_1000` | Places | `repeats` |
|---|---:|---:|---:|
| `hexagons` | 160 | 36 | 0.41 |
| | | 144 | 0.70 |
| | | 576 | 1.08 |
| | | 2,304 | 1.48 |
| `layers` | 80 | 64 to 1,728 | about 0.3 |

So with a chance of 1 in 10, movement slows a reaction by 4% to 15% on these sheets, and by 3% in layers. With a chance of 1, it slows it by 41% to 148%.
On a sheet the effect keeps growing as places shrink. In layers it settles.

*To check a program,* make places m times narrower and see whether the results hold. To describe the same thing:

| | `line` | `hexagons` | `layers` |
|---|---|---|---|
| Places, for the same `copies` | x m | x m² | x m³ |
| Ticks, with the same `moves_per_1000` | x m² | x m² | x m² |
| Chance that two particles react when they meet | / m | the same | x m |
| Chance that one particle changes by itself | / m² | / m² | / m² |

- In layers the chance grows as places shrink, and can't pass 1. So a reaction has a smallest possible place, as real molecules have a size.
- To cancel the effect of repeat meetings as well, choose the new chance so that `1 / chance + repeats` is what it would be with the old `repeats`.
- This is for enzymes that mostly wait for something to arrive. Busy ones are limited by their number, and the table then makes them faster. Use
  [`hold`](language.md#holding-on) to give an enzyme a top speed of its own.

`spikes/place_size.py` derives these numbers and compares them with the engine.

### Membranes

A membrane is the boundary around a region. It says what can cross:

```json
"regions": { "cell": { "x": [4, 7], "y": [4, 7] } },
"membranes": [
  { "around": "cell", "passes_per_1000": { "others": 0, "glucose": 200 } }
]
```

- `passes_per_1000` is the chance that a particle trying to cross gets through, out of 1,000. The rest stay where they were.
  So a particle must also be able to move: its chance of crossing a connection in a tick is the two multiplied.
- The chance is the same in both directions, so a membrane slows particles down but never pumps them. Left alone, whatever can pass
  ends up equally spread on both sides.
- Membranes can be nested, like a nucleus in a cell. A connection that crosses two needs both to let the particle through.
- An enzyme and what it holds cross together, with the lowest chance of any part.
- Reactions happen within a place, so none reaches across a membrane.
- Edges of the volume are walls. A region against an edge needs no membrane there.

`programs/cell.json` is an example: glucose can cross, but an enzyme inside turns it into something that can't, so
the cell collects nearly all of it.

### Channels

A channel is a particle beside a membrane that lets chosen particles through while it is open:

```json
"regions": { "cell": { "y": [6, 11] }, "surface": { "just_outside": "cell" } },
"membranes": [
  {
    "around": "cell",
    "passes_per_1000": { "others": 0 },
    "channels": [
      { "open": "bound(receptor(), acetylcholine())", "passes_per_1000": { "others": 0, "sodium": 250 } }
    ]
  }
]
```

- `open` is a pattern for the particles that are open channels. Ordinary rules make and unmake them. This one is open
  while an enzyme, `receptor()`, [holds](language.md#holding-on) a signal. With `"open": "receptor()"`, whatever binds it would shut it instead.
- A channel lets particles in and out of its own place, across the membrane. Put it in a region `just_outside` or `just_inside`, and give it
  a movement chance of 0 or it will drift away. Away from the membrane it does nothing.
- It meets only what is in its place, so the side you put it on is the side it senses.
- `passes_per_1000` is the chance of getting through each open channel, for a particle that the membrane itself turned back.
  With a chance m through the membrane, and c through each of n open channels at either end, it is 1 - (1 - m)(1 - c)^n.
- Channels open at the start of a tick count for its movement.
- The chances are the same in both directions, so channels don't pump either. There is no limit to how many particles pass at once.

`programs/channel.json` is an example: a nerve signal opens channels that let sodium into a muscle cell, until an enzyme breaks
the signal down.

## Conserving mass

```json
"conserve_mass": true,
"masses": { "query": 2 },
"infuse": [ { "copies": 3500, "particles": ["spare()"] } ]
```

With `conserve_mass`, no reaction can create or destroy mass. It is off unless you ask for it.

**What things weigh.** Every element of a particle has a fixed mass of 1: each label, and each integer whatever its
value. So `answer(5, 5)` weighs 3. `masses` gives a label another whole number. An enzyme weighs 1 for each
instruction in its rule (each keyword, operator, name, label and integer) and 1 for each element of its parameters.

**How reactions balance.** `spare()` is a free building block that weighs 1.
- A reaction whose products weigh more than what it consumes takes up the difference in spares. They must be
  in the same place, or it fails as if a particle were missing.
- If its products weigh less, it gives off the difference as spares.

So rules need no changes. Spares are ordinary particles: supply them with `infuse`, count them with `observe`,
and bind them in a rule if you like. `summary.json` reports the total mass at the start and end.

**How many to supply.** Too few can stop a program for good, when every spare is tied up in unfinished work. The
most a program could ever have borrowed at once is always enough. To see what fewer do:

```bash
uv run spc sweep programs/fibonacci.json --vary spare=500,1000,1500,2000,3500
```

## Conserving energy

```json
"conserve_energy": true,
"light": 300,
"infuse": [ { "copies": 1000, "particles": ["energy(1)"] } ]
```

With `conserve_energy`, no reaction can create energy. It is off unless you ask for it, and works with or without
`conserve_mass`.

**What holds energy.** `energy(n)` is a spring holding n units, alone or inside another particle: `sheep(energy(30))`
holds 30. Winding a spring changes its shape and not its parts, so it weighs the same whatever n is. Plain integers are
only records and hold nothing. `n` must be an integer, 0 or more.

**How reactions balance.**
- If the products hold less energy than what was consumed, the difference is lost as heat.
- If they would hold more, or any spring would go below 0, the reaction fails.

**Light** is the only way in. In each tick this many packets land in places at random. After the enzymes there have had
their turns, each packet winds one free `energy(0)` up to `energy(1)`. Packets that find none are wasted. Rules can then
use `energy(1)` for whatever needs energy, and give back `energy(0)`, much as cells use ATP and give back ADP. `light` can
be a constant, such as `"$light"`, so that a sweep can vary it.

`summary.json` reports the energy at the start and end, the light absorbed and the heat lost. Start + light - heat is
always the end.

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

## Two engines

`"engine": "fast"` and `"engine": "reference"` run the same rules with the same chances. The reference is written to be read. The fast one is 2 to 90
times as fast, and gains most where most enzymes find nothing to do. `--engine` on the command line overrides the setting.

- The same seed gives different runs on each, as they draw their random numbers in a different order. So compare averages, not single runs.
- To repeat a run saved before the fast engine existed, use `--engine reference` with the version of `spc` named in its `summary.json`.
- The fast engine doesn't start a search that can't succeed or whose `chance` has already failed, so it may report fewer `searches_cut_short`.

`tests/test_agreement.py` checks both against the exact chances of everything that could happen to a few particles, worked out separately from the
language guide. `spikes/compare_engines.py` compares them on every program.
