# SPC in Python: review and phased plan

Written 2026-12-26, from a review of `reference/` (Java, 2004–2010).

**Recommendation:** rewrite, don't translate. Keep the language, the idea of enzymes as programs, and
the saved experiments. Replace the storage, matching bookkeeping, XML and GUI. Get one compartment
provably correct first, then build the part that was never demonstrated: many local contexts in parallel.

## Where things stand (2026-12-30)

Phases 0 to 3 are done. Every program runs and is checked against theory, and the fixed-size window has
been replaced by a fixed volume. `spc sweep` repeats runs and averages them, and `spc plot` draws either.
[docs/results-since-2009.md](docs/results-since-2009.md) compares old and corrected results.
[docs/research-notes.md](docs/research-notes.md) records sources, choices and dead ends for the full documentation later. Add to it with each feature.

Phase 4 is done too. An enzyme can stay bound to its substrate. A run can be made to conserve mass, a fixed amount per element, and
energy, as tension in springs that reactions spend and light rewinds. NAND, Fibonacci, TSP, predation and the BZ reaction conserve mass,
and predation conserves energy and gives Lotka-Volterra cycles. The [recommendation](#phase-4-conservation-of-mass-and-energy-done)
says when to use each.

Phase 5, space, is done. Places can keep their contents, on a line, in hexagons or in stacked layers, and particles diffuse between
them as theory predicts. Membranes let only some of them through, and channels in them can be opened and closed by reactions. Two
cells, and NAND against NOR, behave as derived. TSP still finds its answer with its enzymes split across regions, but takes about 20
times as long. There is [guidance](docs/configuration.md#how-big-a-place-should-be) on how big a place should be.

Phase 6, scale, is done too. The engine has been profiled, and a trial ran regions in parallel nearly 10 times as fast on 12 cores.
There is now a fast engine, 2 to 90 times as fast, which agrees with the readable one and with exact chances. Split over 12 cores
it gains another 3 to 8 times, so running regions in parallel can wait until a single run is too slow. A population too large to hold can be
[sampled](#storage-for-larger-populations). Phase 7 is research, to pick by interest.
The protein clock is paused, with [notes on resuming it](docs/research-notes.md#where-to-resume).

## 1. What the project was

A cell is divided into compartments. Each holds a mix of inert data proteins (`VALUE(#2 #0)` is 5) and
enzymes, which are small tree-shaped programs. Each tick, a compartment draws a random window of
particles. Every enzyme in the window may bind others (`MATCH`), compute, then `EMIT` and `DENATURE`
particles. Leftovers diffuse to neighbours. There is no CPU, no main memory and no single "true" value
of a variable: you read a result by assaying the population.

The August 2010 proposal promised to demonstrate two things:

| Claim | State in 2010 |
|---|---|
| **Completeness**: it can compute anything | Good evidence. A single NAND settles at the predicted 0.62 / 0.38 split, and NAND chains run in order. |
| **Separability**: work spreads across space | **Not demonstrated.** All six programs in `scripts/` use exactly one compartment. |

Other saved experiments: recursive Fibonacci(5), TSP with 4 and 5 cities, wolf/sheep/grass predation, an
oscillator, and enzyme-kinetics curves. The TSP-5 run works: 193 of its 202 finished tours fall in the
best-quality bin, and its shortest, 1458, is the true optimum (I checked by brute force). The last code,
from June 2010 (`ProteinShape`), was the start of shape-dependent diffusion.

## 2. What I found in the engine

Java isn't installed here, so nothing below comes from running the original. Findings 1–4 were **tested**
by replaying Fibonacci(5) in Python against your saved run
([`spikes/fib5_replay.py`](spikes/fib5_replay.py)). With 1–4 reproduced, the replay stays within about
1.5 standard deviations of the saved run for all six species compared, up to t=1000. Removing finding 1
or 2 alone breaks the agreement badly. The rest come from **reading** the code.

| # | Finding | Basis | Effect |
|---|---|---|---|
| 1 | Integer masks match by bit prefix. "Bind the integer 2" also binds 3, since `VALUE(#1)` is a prefix of `VALUE(#1 #0)`. | Tested | Fibonacci built F(4) from F(1)+F(3). That gives 3, the right answer, only because F(1)=F(2). |
| 2 | A bound particle is removed from the window twice (`evaluate__MATCH`, then `smartRemoveFromContext`). | Tested | Reactions run slower than intended. |
| 3 | The window is sampled with replacement. | Tested with 4 | Scarce species are overdrawn; the saved data contains counts of `-1`. Monitors ignored them, so animals and paths that had gone still seemed to be there. |
| 4 | A failed multi-part binding still holds what it had bound, and a used particle can return to the window. | Tested with 3 | Distorts reaction rates. |
| 5 | With mobility below 1, a diffusing particle is always added to the neighbour but only sometimes removed from the source. | Read | Diffusion creates mass. |
| 6 | A compartment with fewer than 2 neighbours never diffuses. | Read | A two-compartment system can't exchange anything. |
| 7 | A compartment's total count is set by the first species added and never updated. | Read | Wrong diffusion amounts and window caps. |
| 8 | `getRandomNumber` rounds, so the first and last choices get half weight. | Read | Biased diffusion direction. |
| 9 | Docs and code disagree: `DIVIDE` and `SQRT` round rather than truncate; `NOT` is logical, not bitwise. | Read | Needs one written definition. |

**The n-gram storage wasn't compressing anything.** Every saved program sets `tree_depth` to 50 or 100,
longer than nearly all its particles, so storage was effectively exact. On a test population of 5,000 TSP
tours (325 distinct):

| Tree depth | Tree nodes | Sampled particles that really exist |
|---:|---:|---:|
| 7 (the default) | 3,262 | 0% |
| 15 | 27,360 | 10% |
| 20 | 52,576 | 80% |
| 50 | 6,759 | 100% |
| *plain count per species* | *325 entries* | *100%* |

A plain count per species is smaller and exact here. But 325 species is a toy case, so I also tested
populations where almost every particle is distinct ([`spikes/ngram_storage.py`](spikes/ngram_storage.py),
12-city tours, 100,000 particles):

| Tree depth | Tree size vs. storing everything | Sampled tours that are valid |
|---:|---:|---:|
| 3 | 0.03× | 0% |
| 5 | 0.31× | 0% |
| 7 | 1.29× | 7% |
| 9 | 2.04× | 95% |

At every depth tried, the tree was either smaller than the data and useless, or usable and larger than
the data. Random tours are a hard case; populations with more repeated structure would compress better.
Section 5 describes the storage plan that follows from this.

**What this means for the original claims**

- The NAND equilibrium is sound. I re-derived it independently of the code.
- Reaction *rates* will change once 2–4 are fixed. The redone kinetics curves are in section 6, Phase 3; don't cite the
  old constants.
- The original documentation models chained NAND as first-order decay, but each reaction binds two inputs. Re-derive it.
- Fibonacci(5) never settled on its answer: at t=10,000 there were 1,262 copies of F(5) and 5,254 of F(4).
  That is a program-design problem worth revisiting.

## 3. Keep, change, drop

| Keep | Change | Drop |
|---|---|---|
| Enzymes as programs that are also particles | Tree programs → short rules; XML → JSON | All XML, the `spcpp_*` macros, XML tree viewers |
| Bind, emit, destroy | n-gram tree → swappable storage, exact counts first | `TwoStageHash`, `Tree`, `Expression`, other utilities |
| The operators the programs use | Matching → exact by default, explicit wildcards | `NOTYET` (patterns become their own syntax) |
| Plain-text enzymes | Compile-time debug flags → tracing and logs | Swing GUI, Java 3D, Batik, Ant |
| Tick: infuse, react, diffuse, observe | Global randomness → one seed per run | Tag/back-substitution of declared enzymes |
| Named enzymes; assays | One `Monitor` class per program → generic observers | Perl generators and log scrapers |
| **Saved outputs, as test data** | Channels: specified, then rebuilt | `*~` backups, old release archives |

`reference/` stays untouched as an archive.

## 4. File formats

**JSON for all configuration.** JSON has no comments or multi-line strings, so an enzyme embedded in it
would be harder to read than the XML was. So enzyme code goes in small plain-text `.spc` files, using
a small rule language, and JSON refers to them by name.

`nand_chain.json`

```json
{
  "enzymes": "nand_chain.spc",
  "seed": 1,
  "ticks": 100,
  "places": 5,
  "constants": { "data": 150, "enzyme": 50 },
  "infuse": [
    { "copies": "$data", "particles": ["wire(0, 0)", "wire(0, 1)"] },
    { "copies": "$enzyme", "particles": ["nand(0, 1)", "nand(1, 2)"] }
  ],
  "observe": [
    { "name": "stage 0", "count": "wire(0, _)" },
    { "name": "stage 1", "count": "wire(1, _)" },
    { "name": "stage 2", "count": "wire(2, _)" }
  ]
}
```

`nand_chain.spc`

```text
# Combine two signals from one stage, and replace either with the result at the next.
enzyme nand(from, to):
  consume one  wire(from, x)  wire(from, y)
  emit         wire(to, not (x and y))
```

[`docs/language.md`](docs/language.md) defines the `.spc` language. An enzyme particle is its rule's name
and parameters, so an enzyme builds another by emitting it.

[`docs/configuration.md`](docs/configuration.md) describes the JSON. Phase 5 will add space to it.

- `$name` substitution is the only templating. Anything needing loops (an n-city distance table, an
  n-stage chain) is a short Python function that builds the same configuration.
- Files are checked on load, with errors that name the offending field.
- Each run writes a folder: resolved `config.json`, its `enzymes.spc`, `summary.json` (seed,
  version, timing) and `series.csv`, so it can be repeated from the folder alone. CSV suits large tables and opens anywhere.
- XML is not supported. The six old programs are ported once, by hand.

## 5. Design

```text
src/spc/
  protein.py     immutable, hashable trees
  rules.py       the parts of a rule, and how each is written
  language.py    parser for .spc
  reactions.py   patterns, binding and expressions
  storage.py     what a place holds: the interface and its versions
  engine.py      a compartment and its tick: the reference
  fast.py        the same, much faster
  mass.py        what particles weigh
  energy.py      what holds energy
  space.py       how places connect, and how particles move
  config.py      JSON loading and validation
  observe.py     measurements taken during a run
  runner.py      runs a configuration and saves the results
  bands.py       averages, and how far to trust them
  sweep.py       repeats a run over many seeds and values
  plot.py        draws the results of a run or a sweep
  cli.py         spc run, spc sweep and spc plot
programs/        ported experiments (.json + .spc)
tests/
```

- **A reaction is all or nothing.** It binds everything and commits, or releases everything.
- **Counts never go negative.** Conserving mass and energy is investigated in Phase 4.
- **Reproducible.** Same config and seed give the same output, including in parallel (one random stream
  per compartment).
- **Standards are enforced.** Ruff checks for Pythonic style and mypy, in strict mode, for complete type
  hints. Both run as part of `uv run pytest`.
- **Dependencies:** `pydantic` and `matplotlib`, and `numpy`; for development `pytest`,
  `hypothesis`, `ruff`, `mypy`.
  All managed by `uv`, with `requires-python = ">=3.14"`.

### Storage

Probabilistic storage remains a goal, for problems too large to hold exactly. The *possible* species may
be astronomically many, but the species *present* can never outnumber the particles, so exact storage goes
further than the N! blow-up of the early rule-based version suggests.

The reference engine only uses a small interface (add, remove, shuffle, count matches, total), so the
storage behind it can be swapped per run:

| Version | Loses | Phase |
|---|---|---|
| **Exact counts**: one entry and a count per species | Nothing | 2 |
| **Shared subtrees**: repeated parts stored once | Nothing | 6, measured and dropped |
| **Capped random sample**: fixed memory, each kept particle stands for many | Rare species; error can be estimated and shrinks as the cap rises | 6 |
| **N-grams / tree-aware statistics** | Links between distant parts; invents particles that never existed | 7, experiment |

Exact storage is the reference the others are measured against. Under a capped sample, mass can
only be conserved on average, so any strict check from Phase 4 applies to exact storage only.

## 6. Phases

Each phase ends in something runnable, and its exit test must pass before the next begins.

### Phase 0: Project setup
`git init`, `uv init --package`, lint and test commands, GPL-3.0 licence (a port of GPLv3 code, crediting
UNC Charlotte as the original does).
**Done when** `uv run pytest` and `uv run spc --help` work from a clean checkout.

### Phase 1: The language (done)
Particles, the `.spc` rule language, matching and reactions, with one written definition for each
operator, settling finding 9.
**Done when** the enzymes of all six programs are ported and survive a print/parse round trip, each
operator has tests, and a pattern for 2 does not bind 3.

### Phase 2: One compartment (done)
The storage interface with exact counts behind it, the tick loop, JSON configuration, observers and CLI.
Enzymes can now copy enzymes, so add limits on population and particle size that stop a runaway run with a
clear message. Record how often each enzyme reacts.
Also a test-only "2009 mode" that reproduces findings 1–4, so the general engine can be checked against
your saved data and not just my hard-coded replay.
**Done when**
- 2009 mode matches the saved Fibonacci(5) run across replicates;
- the corrected engine reaches 0.62 / 0.38 on NAND;
- on randomly generated programs, the population changes by exactly what reactions consume and emit;
- the engine touches storage only through the interface.

**Result:** all four hold. NAND averages 0.618 ones. With the 2009 quirks, every count agrees with your saved
run at every checkpoint from tick 5 to 1000. One more quirk turned up: asking for answer 2 could bind
answer 3, which `RECON` then used as F(3), a hidden shortcut to F(4) that gave the old runs most of theirs.

### Phase 3: Bring back the experiments (done)
All the programs now run. [docs/results-since-2009.md](docs/results-since-2009.md) says what each
showed in 2009, what it shows now, and which old results stand.

**Sweeps (done):** `spc sweep` repeats a run with many seeds and over values of one setting, giving averages with 95%
ranges ([docs/sweeps.md](docs/sweeps.md)). In tests, those ranges hold a known true average 95% of the time, for 3, 5
and 20 runs. For NAND with 8 amounts of cofactor, all 8 ranges held the number of reactions that theory predicts.

**Plots (done):** `spc plot` draws a run or a sweep, with 95% ranges for averages ([docs/plots.md](docs/plots.md)). Only
measurements with the same unit share an axis.

**Fibonacci (done):** redesigned so that every query ends as exactly one answer. A split leaves a sum that
waits for two answers, so each answer has exactly one use and none can be stranded. 100 copies of query(5)
settled in about 80 ticks on average, and within 220 in all of 60 runs. Phase 6 has what limits that.

**TSP (done):** five cities, the same ones as 2009. In 60 of 60 runs, all that remained were copies of the
shortest round trip, 2,013, within 33 ticks. In 2009 the answer was a path that doesn't return home, 1,458, and was also
right. More cities would use the same enzymes.

**Predation (done):** wolves and sheep live together. The sheep peak first, the wolves about 50 to 250 ticks later,
and then they keep swinging. None of 20 runs died out within 1,200 ticks. The fewest seen were 36 sheep and 13 wolves,
so a much longer run could still lose the wolves by chance. (Phase 4 has since replaced these rules.)
- *Enzymes must be plentiful.* With 10 of each, as in 2009, a fixed number of animals can eat, age or die per
  tick, however many there are. With 200 of most, two per place, each animal has a steady chance of acting.
- *Hunting sets the risk.* The 2009 chance of 25% leaves few sheep after the first crash. In 12 of 12 trials it killed
  one or both within 300 ticks. The run uses 10%, with 300 grass and 600 `grass_grows`.

**Oscillator (done, since replaced):** the 2009 version, made harmonic, matched theory, but each particle worked out its own swing, so it
wasn't chemistry. `programs/bz.json` replaces it with the Belousov-Zhabotinsky reaction, which was the original aim. Its
rhythm comes from particles reacting, it recovers from any start, and it stops when its fuel runs out.
[docs/results-since-2009.md](docs/results-since-2009.md#oscillator) has the measurements, and why a calculation from averages is 11% off.
- *Waves (done):* unstirred, on a sheet of hexagons, it rests until something sets off a round wave (`programs/bz_waves.json`,
  [measurements](docs/results-since-2009.md#waves)). Spirals haven't been tried, and need a larger sheet.
- *A second oscillator (done 2026-12-30):* KaiABC, a daily clock of three proteins (`programs/kai.json`, [measurements](docs/results-since-2009.md#a-protein-clock)). Rates are published, and
  energy springs serve as its ATP. It burns 14 ATP a day for each KaiC, near the measured 15.8, and runs down in the dark as derived. KaiC's second ATP-burning part is needed, as in life. But a cycle
  takes 35 hours, not 24, and the clock stops when ATP is short. The reason for the second is known: here ADP speeds up losing phosphate, which real ADP doesn't. In equations, a better KaiA cures
  it, but with KaiB binding at its measured rate, each KaiC must then trap about 4 KaiA, and in a ring of six there is room for only 2 each. Rings solve that. With energies
  taken from measurements of rings, not from the period, the equations predict about 28 hours (20 to 33), steady for 0.5 to 3 µM of KaiA. Most go on with 50% ATP, but few with 25%, where real clocks do. How soon KaiB joins and leaves is measured too, not assumed, and so is a slow step without KaiA, KaiC's second phosphate. **Tested 2026-12-30
  against clocks in test tubes, the rings fail in part:** they run with up to 4 µM of KaiA and stop at 6, as real ones do, but their waves are too deep, their period is a little long, and they don't fade with 0.5 µM, as real ones do, mainly because two slow rates without KaiA are left out ([comparison](docs/results-since-2009.md#rings-against-real-clocks)). The 2014 paper's own
  model does go on to 4, but its period was chosen and its waves are too deep as well. Rings out of step and rings that exchange KaiC [don't explain the depth](docs/results-since-2009.md#rings-against-real-clocks). Nor does KaiC stuck with a phosphate: real KaiC has too little of it. **Paused there:** a mostly regular rhythm is enough for now. The [research notes](docs/research-notes.md#where-to-resume) say what to try next, before putting rings into the program.

**Reaction rates (done): the simulation now behaves like real chemistry.** Until this phase a tick looked at one
window with a fixed number of particles, as in 2009. Adding enzyme pushed substrate out of the window, so more
enzyme could *slow* a reaction, and so could bystanders. Real reactions happen in a fixed *volume*, where more
enzyme means more collisions. So a compartment now has a number of `places` instead. In each tick every particle
lands in one at random and can react only with what is there. In reactions per tick, before and after:

| | Fixed window | Fixed volume |
|---|---|---|
| 500 / 1,000 / 2,000 enzymes, 200 substrate | 28 / 17 / 9 | 19 / 36 / 64 |
| 1,000 enzymes, 200 substrate, 2,000 bystanders | 6 | 36 |
| NAND with 1,000 / 2,000 / 8,000 cofactor | 44 / 36 / 16 | 247 / 350 / 413 |

The tests compare the engine with theory. Particles land independently, so the number of each kind in a place is
binomial, and every prediction follows from that and the rules. Nothing is fitted.
- *Simple reaction (`kinetics`).* In V places, E enzymes and S substrates give V·E[min(e, s)] reactions per
  tick. When both are scarce that is close to E·S/V, the law of mass action. When substrate is plentiful it
  is E.
- *Michaelis-Menten.* That equation comes from enzymes being busy while bound. With a bound complex that comes
  apart with chance r per tick, the top speed should be r·E and the constant r·V. This first needed helper
  enzymes to do the binding and releasing; Phase 4 added `hold` to say it directly.
- *NAND with a cofactor (`nand_cofactor`).* Each reaction changes the share of ones, a, by 1 - a - a² wires on
  average, so da/dt = (r/M)(1 - a - a²), for r reactions per tick among M wires. The rate rises with the
  cofactor and levels off.

Programs are written to be correct, not to resemble 2009. Old behaviour was imitated only in tests, to
check consistency, and that code is now deleted.
**Done when** each has a one-command run and plot, plus a short note on old versus corrected results.
2009 mode is then deleted. All of this holds.

### Phase 4: Conservation of mass and energy (done)
An original goal that was never coded: the original, incomplete documentation says the system "does not enforce conservation of
mass", though "it is recommended". Investigate it here, once the experiments show what real programs do and before
space adds more ways to gain or lose particles.

**Recommendation:**
- *Conserving is a choice for each program,* through `conserve_mass` and `conserve_energy`, checked on every reaction. Use both in any
  program that claims to model real biology. Correcting predation showed what goes unnoticed without them: 60% of
  its hunts created energy.
- *Computing is free by default.* A program about an algorithm need not pay, and paying fairly wouldn't change its answer. That is a
  convenience: physics sets [a small least cost](docs/research-notes.md#the-cost-of-computing) for forgetting a bit.
- *A rule that does charge for computing should charge for each switch, the same in both directions.* A one-sided cost makes the
  answer depend on the energy supply. Use one only if that is what you are studying. Real cells often do work that way.

The evidence is below: spare parts, energy in predation, and the cost of computing in NAND.

At the start of this phase a rule could create or destroy anything. Of the ported programs only NAND and the
oscillator kept their particle count constant; predation created particles from nothing, and
Fibonacci grew about fivefold before shrinking back.

**Enzymes that stay bound (done).** Real rates do depend on this. Without it, every enzyme can work once per
tick, and its speed is half its highest when substrate is about 0.7 per place, whatever the rule says. In real enzymes both
differ, because each stays occupied for its own length of time. So a rule can now say `hold`, with separate chances
to bind (b), to react (c) and to release (u) ([docs/language.md](docs/language.md#holding-on)).
- *Michaelis-Menten follows.* With r = c + (1 - c)u, the top speed is c·E and the constant r·V/b. An enzyme that
  blocks another raises the constant but not the top speed, as real competitive inhibitors do. In 5 cases of
  160 runs each, the number of bound enzymes was within 0.3% of the number derived from the rules, and speeds
  within 1.3%, about what chance allows.
- *It helps here too.* What is held is one particle that lists its parts, `bound(convert(), substrate())`, so binding and
  releasing lose nothing by design. Only a reaction can create or destroy.
- *Limit.* An enzyme binds everything it needs in one tick. Real ones often bind one thing after another; for
  now that takes a second enzyme that binds the first pair.

Questions to settle, each with a small experiment:
- **What is mass?** Decided: every element of a tree is a motif with a predefined primary structure, so it has a
  fixed mass. A particle weighs what its elements do. An integer is one element, whatever its value.
- **What does an enzyme weigh?** This follows: its elements are its rule's instructions, plus its parameters. So an
  enzyme that copies itself is no longer free.
- **What is energy?** Decided: tension in a spring, `energy(n)`, which has a fixed mass whatever it holds (below).
  Reactions spend it and light restores it, with predation as the first test.
- **How is it enforced?** Decided: every reaction is made to balance, by taking up or giving off spare parts
  (below). One that can't get enough fails.
- **Where does the balance go?** Into `spare()` particles, which also limit runaway growth.
- **What does it cost the programmer?** No change to any rule, but a supply to choose.

**Mass in NAND, Fibonacci and TSP (measured).** [`spikes/mass_comparison.py`](spikes/mass_comparison.py) counts each
kind of element that every reaction adds or removes. The original leaves one thing open: the NAND paper treats a
new value as the same protein transformed, but its integers were built from one node per set bit. So
there are two readings. Averages of 20 runs, data only, if every element weighs 1:

| | Start | Highest | End | Created | Destroyed | Reactions that balance |
|---|---:|---:|---:|---:|---:|---:|
| NAND, integer is one element | 6,000 | 6,000 | 6,000 | 0 | 0 | 100% |
| NAND, one per set bit | 7,000 | 7,282 | 7,233 | 53,496 | 53,263 | 24% |
| Fibonacci, integer is one element | 200 | 2,030 | 300 | 3,600 | 3,500 | 0% |
| Fibonacci, one per set bit | 400 | 3,281 | 700 | 5,400 | 5,100 | 0% |
| TSP, integer is one element | 6,500 | 7,592 | 4,296 | 2,000 | 4,204 | 0% |
| TSP, one per set bit | 15,500 | 21,518 | 12,387 | 9,275 | 12,388 | 0% |

With an integer as one element, what each reaction changes is fixed by its rule, and holds for any masses:
- *NAND* always balances.
- *Fibonacci* borrows. A split adds a sum, a query and two integers. A join removes a sum, an answer and three
  integers. If a query weighs as much as an answer plus an integer, these are equal, every easy answer balances
  too, and each query ends as an answer of its own mass. So a stock of spare parts would be used and fully returned.
- *TSP* can't balance alone. Each new city adds an integer, and `refine` destroys whole tours. It would need
  spare integers, and `refine` would have to give a tour's parts back.

With one element per set bit, the change depends on the values: `extend` alone has 13 kinds of change.

**Decided:** count an integer as one element, whatever its value. It must fit in 64 bits, so it is a register of
fixed size whose shape holds the value, and computing changes shape, not mass.

An enzyme then weighs 13 to 31 elements, against 3 for a wire. In NAND the 1,000 enzymes hold 17,000 and the 2,000 wires 6,000.
None of these programs builds enzymes, but one that does would need a large supply.

**Spare parts (built).** `spare()` is a free building block of mass 1, like the amino acids free in a cell. With
`conserve_mass` on, a reaction takes the spares it needs from its own place or fails, and gives off any left over
([docs/configuration.md](docs/configuration.md#conserving-mass)). In tests, random programs never change
their total mass, and an enzyme that copies itself stops when the spares run out.

Sixty runs for each supply. Fibonacci had up to 600 ticks and TSP up to 100:

| Fibonacci spares | Finished | Ticks | | TSP spares | Finished | Ticks |
|---:|---:|---:|---|---:|---:|---:|
| not conserving | 60 | 83 | | not conserving | 60 | 28 |
| 500 | 0 | | | 500 | 0 | |
| 1,000 | 40 | 201 | | 1,000 | 60 | 34 |
| 1,500 | 60 | 91 | | 1,500 | 60 | 28 |
| 3,500 | 60 | 86 | | 2,000 | 60 | 28 |

- *Enough spares cost no speed.* Fibonacci's times vary by about 30 ticks from run to run, so 83 and 86 are the same.
- *Too few can stop a program for good.* Work that is under way holds every spare, and nothing can finish and give them
  back, like a computer out of memory. With 500, all of 20 TSP runs and 13 of 20 Fibonacci runs were stuck like this. The
  other 7 could still react, but only if enough of the few spares left landed together.
- *Enough can be worked out.* Fibonacci can never borrow more than 100 queries x 7 splits x 5 = 3,500. TSP borrows at most
  500 paths x 4 = 2,000, and with 1,501 one path must always be able to finish. The programs use 3,500 and 2,000.
  Fibonacci gives all of it back. Losing tours in TSP become spares too.

*Simplifications.* All spares are alike, though real amino acids differ, and taking up many at once needs them all in one
place. Both are fair while spares are plentiful.

**Energy as tension (built).** `energy(n)` is a spring holding n units. Like an integer, it weighs the same
whatever n is, because winding a spring changes its shape and not its parts. Some proteins do store energy this way, such as
titin in muscle, though motor proteins seem not to ([sources](docs/research-notes.md#energy-springs)). So `sheep(energy(30))` and `sheep(energy(4))` both weigh 3, and differ only in energy.

Why not let every integer be energy? A plain integer is only a record: changing `query(5)` to `query(4)` releases
nothing. The label `energy` marks the numbers that must be paid for.

*The rules of the engine*, with `conserve_energy` on:
- *Count.* A particle's energy is the sum of every `energy(n)` in it, at any depth, including an enzyme's parameters.
  Energy named in an enzyme's rule doesn't count, as that is only its instructions.
- *Spend.* If a reaction's products hold less energy than it consumed, the difference leaves as heat.
- *Never create.* If they hold more, the reaction fails. A rule that needs energy must bind something that has it.
- *Never below zero.* A slack spring has nothing more to give, so a reaction that would make n negative fails.
- *Light* is the only way in. In each tick a fixed number of packets land in places at random, and each winds one free
  `energy(0)` there up to `energy(1)`, after the enzymes have acted. If there is none, the packet is wasted.

A free `energy(1)` is then a carrier, as ATP is, and `energy(0)` is the same carrier spent, as ADP is. Both weigh 2.

So at every tick, energy stored = energy at the start + light absorbed - heat, and `summary.json` reports all four. In
the long run a system can spend no more than its light supplies.

*Predation before this.* I added up the energy that each rule gained or lost. Three things were wrong:

| Rule | What happens | Fix |
|---|---|---|
| `grass_grows` | Adds a unit from nothing, 247 per tick. This is meant to be sunlight. | Take it from a carrier, which light rewinds |
| `wolf_prey` | A wolf gains 20 whatever the sheep held. 60% of hunts create energy, 44 units per tick; others destroy it. | The wolf gets what the sheep held |
| `wolf_prey` | A wolf at 0 that eats a sheep at 0 still pays 1, and could reach -1 | None needed: the reaction fails |

(Averages over 1,200 ticks: 4 runs for grass, 12 for hunting.) Everything else already balanced, once each unit of `_dmr` was
counted as heat.

*Predation with energy: a steady state, not cycles.* With those fixes, and lambs born with 30 units rather than 4 so that they made
better meals, both species survived 20 of 20 runs. But they settled at about 130 sheep and 210 wolves. Real predators and prey
rise and fall in turn, as the Lotka-Volterra equations describe. Each rate there grows with the numbers of those taking part, so
I measured how each rate really varied, in 16 runs:

| | Lotka-Volterra | Measured |
|---|---|---|
| Sheep eating | sheep | sheep^-0.06: the same total however many sheep |
| Sheep births | sheep | sheep^0.46 |
| Kills | sheep x wolves | sheep^0.70 x wolves^0.86 |
| Wolf births | sheep x wolves | sheep^0.46 x wolves^1.69 |
| Wolf deaths | wolves | wolves^1.21 x sheep^-0.37 |

- *Sheep ate all the grass that light could grow.* So they shared a fixed supply, and could never boom when wolves were few.
- *Breeding took two parents,* so wolf births depended on wolves meeting more than on sheep caught.
- *The places were crowded.* With 2 of each enzyme and several animals per place, the enzymes were the scarce part, so
  a tick handled much the same number of animals however many there were.

No setting cures the first two, as they are in the rules.

*Lotka's reactions.* Lotka first wrote his model as chemistry, which is what this engine does. So predation is now
grass + sheep -> 2 sheep; sheep + wolf -> 2 wolves, or 1 wolf and soil, equally often; wolf -> soil. Light turns soil back into
grass. Bodies are reused, so mass balances without spares, and each step holds less energy: grass 3, sheep 2, wolf 1. There is
plenty of grass, and 2,000 places keep the animals sparse.

*Theory and practice.* In each place, whichever is scarcest of enzyme, sheep, wolves or grass sets the number of reactions. Applying
that tick by tick gives the average behaviour, with nothing fitted:

| | Derived | Measured, 16 runs of 1,000 ticks |
|---|---:|---:|
| Average sheep, wolves | 552, 250 | 549, 254 |
| Length of a cycle | 194 ticks | about 195 |
| Wolves behind sheep | 49 ticks | 40 to 50 ticks |

Reactions run 2 to 4% slower than derived, because an animal can take part in only one per tick and two enzymes sometimes want the
same one.
- *Every run keeps cycling,* and both species survived 20 of 20 runs of 3,000 ticks. The fewest were 54 sheep and 21 wolves.
- *The size of the swings wanders,* from about 400 to 700 sheep in calm spells to between 54 and 2,066 in the wildest run. In
  Lotka-Volterra nothing pulls a swing back to a set size, so chance moves it, and in a small enough population
  or a long enough run a species will die out. The rules alone would slowly damp the swings, by about 1.5% a cycle.
- *What was given up.* Animals no longer store energy, age or starve one by one. A wolf has a fixed chance of dying, as in the
  equations, and a kill that feeds no pup is what the living pack burns. Hunger could be put back, but it adds delays that
  the equations don't have.
- *What was chosen.* The amounts of each enzyme were chosen to put the balance near 2 sheep to a wolf, with cycles of some hundreds of ticks.

*What is tested:* random programs, with and without mass conserved, always end with start + light - heat, and only light
ever adds energy. The light absorbed in a tick matches theory: in each place, the packets or the slack springs decide,
whichever are scarcer.

*Limits:*
- A real spring breaks if wound too far, and a real protein holds little. Here n may be any 64-bit number, so a rule must
  set its own limit.
- Spending is one-way. Real reactions also run backwards, at rates that depend on their energies. Tension gives each
  particle the energy that would need, so it could be added later.

**What if computing costs energy? (measured in NAND)** NAND and the others change plain integers for free, while real cells pay to
switch a signal. [`spikes/nand_energy_cost.py`](spikes/nand_energy_cost.py) tries three ways to pay one unit from an `energy(1)`.
Theory first. If making a 1 and making a 0 cost the same, scarce energy slows both alike, and the balance stays at 1 - a = a²,
0.618 ones. If only making a 1 costs, scarce energy slows that alone, and the balance moves towards zeros. The speed follows from
the scarcest item in each place, with as much paid as light absorbed. For a one-sided cost, every order of turns in a place is worked out.
Averages of 18 runs, with nothing fitted:

| What pays | Light | Ones, found | Derived | Reactions per tick, found | Derived |
|---|---:|---:|---:|---:|---:|
| Nothing | | 0.618 | 0.618 | 699 | 699 |
| Every reaction | 50 | 0.620 | 0.618 | 50 | 50 |
| | 600 | 0.618 | 0.618 | 520 | 520 |
| | 2,000 | 0.618 | 0.618 | 637 | 637 |
| Every switch | 50 | 0.619 | 0.618 | 65 | 65 |
| | 600 | 0.618 | 0.618 | 601 | 601 |
| | 2,000 | 0.618 | 0.618 | 654 | 654 |
| Only setting a 1 | 10 | 0.192 | 0.192 | 9.2 | 9.2 |
| | 150 | 0.458 | 0.457 | 51.9 | 52.0 |
| | 600 | 0.490 | 0.490 | 59.5 | 59.6 |

(The last three have 3,000 places, not 300, so their speeds can't be compared with the others.)
- *A fair cost limits the speed, not the answer.*
- *Paying per switch wastes nothing.* About 24% of reactions put back the same value, and charging for those buys nothing.
- *A one-sided cost changes the answer,* even in bright light, as long as some enzymes find no energy.
- *A gap, explained 2026-12-30.* With a one-sided cost, 1% more ones and 2% more reactions were found than first derived at the brightest. That
  derivation gave each pair of wires one try per tick. But an enzyme whose `when` fails lets go, and another may try the same wires. Working out every
  order of turns closes the gap, on both engines. Competition between setting and resetting, the first suspect, hardly matters.
- Only NAND was tried. It settles to a balance; a program that must finish, like Fibonacci, may differ.

**Done when** there is a written recommendation backed by those rewrites, and either a per-program
conservation setting that is checked on every reaction, or a documented reason not to have one.

### Phase 5: Space (the missing half of the original idea) (done)
The original aim: each location reacts by its own local concentrations, those spread by diffusion, and a global
result emerges with no global memory or control. Places already react locally, but they forget. Every particle is
scattered anywhere in each tick, so no concentration can build up and position carries no information.

**One model, not two.** Rather than add compartments as a layer above places, let places keep their contents and
connect them to each other. A tick is then: each place reacts by itself, and particles move along connections.

| Idea | In this model |
|---|---|
| Well mixed (today) | Every place is connected to every other, and everything moves in each tick |
| Diffusion | A chance per tick of crossing each connection, set per species; 0 means fixed in place |
| Membrane | Connections that only some species can cross |
| Channel | A particle beside a membrane that lets chosen particles through while it is open |
| Compartment or cell | A group of well-mixed places inside a membrane |

**Movement is random, and the gradient emerges.** The 2009 engine compared neighbours, then moved up to 3% of a
compartment's particles down the difference. That needs each place to know its neighbours' contents, and it created
mass (finding 5). If each particle moves independently, more leave the fuller side simply because more are
there. The average flow is the same as diffusion down a gradient, and nothing is created or lost. Giving
each connection the same chance in both directions makes the resting state uniform, whatever the layout.

**Steps** (all done)
1. Places that persist, with connections laid out as a line, a sheet, stacked layers, or all to all. All to all must reproduce
   today's results, so every current program and test carries over.
2. Movement per species, then membranes, then channels.
3. Starting contents and measurements by region, since "how many" now also needs "where".
4. Programs: your two-cell sketch (A→B on the left, B→A on the right), and the competing NAND and NOR from
   `nand.tex`: 100 compartments, all empty but two.

**Checks, with every prediction derived first**
- *Pure diffusion:* the expected contents of every place follow exactly from the connections and chances. No
  particle is ever gained or lost.
- *A gradient that lasts:* particles made at one end and decaying everywhere should settle into an exponential
  curve, whose length follows from the movement and decay chances.
- *Fast movement* must approach the well-mixed rates of Phase 3. *Slow movement* should make reactions
  slower, limited by how soon particles meet, as in real cells.

**Measured so far** ([docs/configuration.md](docs/configuration.md#places-that-keep-their-contents) says how to use it):
- *Well-mixed programs are unchanged.* All nine give exactly the same results as before, number for number. Well mixed is a
  special case with one store, as particles that forget where they were need no more.
- *Diffusion follows from the connections,* on a line, in hexagons and in layers, from the middle and from a corner.
- *A lasting gradient has the shape derived.* If each particle decays with chance q and takes each connection with chance p, it
  thins out by a factor r per place, where r + 1/r = 2 + q/(p(1 - q)).
- *Two cells stay different* (`programs/two_cells.json`). With 20 enzymes in every place, 2.27 of 100 A should be on the side that uses
  it up if counts varied as Poisson, and 2.35 were: 4% more. *Explained 2026-12-30.* Where enzymes run out of A, its count varies more than
  Poisson, by 19% at the border, so more turns find none. Following the chance of every count in each place gives 2.34. The other 1% is because places next
  door rise and fall together: with only that link cut, a simulation of the rules alone gives 2.34 too ([`spikes/place_size.py`](spikes/place_size.py)).
  When enzymes react without ever running out, Poisson is right, and theory and simulation agree (2.02). With the enzymes placed at random, as in the
  program itself, it is 2.41, and the rules alone give the same.
- *NAND and NOR hold their own ground* (`programs/nand_nor.json`). Wires spread exactly as diffusion says, and each side settles where
  reactions balance movement, as derived ([measurements](docs/results-since-2009.md#nand-against-nor)). If the enzymes wander too, it is a draw.
- *TSP works with its enzymes split across regions* (`programs/tsp_split.json`). It always finds the shortest trip, but takes 1,186 ticks instead of 53.
  Movement alone accounts for 922, as derived ([measurements](docs/results-since-2009.md#enzymes-in-separate-regions)).
- *Slow movement slows reactions.* With 400 places, where A is used up on meeting B and later comes back, reactions per tick were:

| Spreading speed | Hexagons | Layers |
|---|---:|---:|
| 0.005 | 0.91 | 1.00 |
| 0.02 | 1.58 | 1.71 |
| 0.08 | 2.56 | 2.76 |
| Fastest allowed: 0.25, 0.21 | 3.12 | 3.22 |
| Well mixed | 3.38 | 3.38 |

  Speed is the diffusion constant, in places per tick. Even the fastest movement falls short of well mixed, as an A
  that comes back is still near the same B. When a meeting succeeds only one time in ten, movement has time to mix them, and
  both come within 5%.

**Membranes (done).** A membrane is the boundary around a region, with a chance of passing for each label
([docs/configuration.md](docs/configuration.md#membranes)). It has no thickness, but a region one place thick with a membrane around it
can stand for one that has, and that holds proteins of its own.
- *It never pumps.* The chance is the same both ways, so what can pass ends up equally spread. Crossing follows exactly from the
  chances, including through one membrane inside another.
- *A cell can still collect things* (`programs/cell.json`). Glucose drifts in, and hexokinase inside turns it into a form that can't
  leave, as in real cells. The glucose left, out of 300, against values derived from the rules, in 240 runs:

| Tick | 100 | 300 | 500 | 1,000 | 1,500 |
|---|---:|---:|---:|---:|---:|
| Derived | 192.1 | 96.2 | 48.1 | 8.5 | 1.5 |
| Measured | 192.7 | 97.5 | 49.3 | 8.5 | 1.5 |

  The small gap in the middle is real, about 1 in 300. The derivation treats the contents of each place as independent.

**Channels (done, in [docs/configuration.md](docs/configuration.md#channels)).** `nand.tex` wants filters on what enters and leaves a cell, that respond to "changes in the
near-membrane environments". The 2009 code reads settings for them, but the step that would move particles was never written.

*The idea:* a real channel is a protein in the membrane, so make it a particle beside one. Whether it is open depends on its
form, which ordinary rules change. The language needs nothing new. This one is open while it holds a signal:

```
enzyme channel():
  keep     signal()
  when     chance($bind, 1000)
  hold
  when     chance($release, 1000)
  release
```

The membrane's settings say which form is open, and what it lets through:

```json
"regions": { "cell": { "x": [4, 7], "y": [4, 7] }, "surface": { "just_outside": "cell" } },
"membranes": [
  {
    "around": "cell",
    "passes_per_1000": { "others": 0 },
    "channels": [
      { "open": "bound(channel(), signal())", "passes_per_1000": { "others": 0, "ion": 250 } }
    ]
  }
]
```

- *Where:* a channel serves the connections that cross the membrane from its own place, and does nothing elsewhere. Its movement chance should be
  0, or it drifts away. `just_outside` and `just_inside` are new kinds of region, for placing channels along a membrane.
- *Which side it senses:* its own, as it only meets what is in its place. This replaces the inner and outer locks of 2009.
- *How much passes:* each open channel at either end of a connection is another chance to get through. With a chance m through the
  membrane and c through each of n open channels, a particle passes with chance 1 - (1 - m)(1 - c)^n.
- *When:* channels that are open at the start of a tick count for its movement. One that opens in a tick has its effect in the next.
- *Other kinds need only rules or a different `open`.* If `channel()` itself is the open form, whatever binds it blocks it. An enzyme could
  also open it by changing it, as by adding a phosphate.
- *Always both ways.* The 2009 settings had separate lists for in and out. One that passes only inwards would build up a difference for
  nothing, which real channels can't. That takes a pump, which spends energy: a later step, and a use for `conserve_energy`.
- *Left out:* a real channel passes few particles at once, so it can be full. Here each particle has its own chance.

*Tried* in a throwaway script before building, with a cell of 16 places, 2 channels in each of the 18 places around it, and signals that stay outside. After
the channels settled, 512 ions were added outside. Derived from the rules, then measured in 16 runs:

| Signals | Share of channels open | Ions inside after 50 ticks | After 400 (even spread is 56.9) |
|---:|---:|---:|---:|
| 0 | 0, 0 | 0, 0 | 0, 0 |
| 20 | 0.215, 0.203 | 35.3, 33.2 | 56.9, 57.8 |
| 60 | 0.463, 0.455 | 46.9, 44.2 | 56.9, 60.3 |
| 200 | 0.691, 0.694 | 50.6, 50.6 | 56.9, 59.8 |
| 600 | 0.748, 0.749 | 51.1, 51.6 | 56.9, 52.9 |

- The standard error of the ion counts is 1.3 to 2.4, so all are within about two of the values derived.
- With channels fixed open, the contents of every place fitted the exact prediction in all 32 runs.
- More signals open more channels, but never more than 3 in 4 here, as a channel also lets go (300 / (300 + 100)).

*Checked once built* (`programs/channel.json`: acetylcholine from a nerve opens channels that let sodium into a muscle cell):
- With channels fixed open, in a membrane that also leaks, the contents of every place fit the exact prediction. An even spread stays even.
- Without the enzyme that breaks the signal down, the channels open as often as derived. Sodium in the cell was up to 4% less than
  derived at first, and the same later. The derivation uses the average number of open channels, while real ones open and close at random.
  Worked out from the openings that really happened, the sodium agrees.
- With that enzyme, the channels shut for good, and the sodium stays though it is not evenly spread.

**Why hexagons and stacked layers (decided).** Particles in a cell spread equally in all directions, but on a grid they favour
its axes. I grew a patch from one point, with slow movement (0.01) and 10% growth per tick, and compared its longest and shortest
radius ([`spikes/roundness.py`](spikes/roundness.py)):

| Arrangement | Neighbours | Out of round, derived | Found |
|---|---:|---:|---:|
| Squares | 4 | 7.9% | 7.6% |
| Hexagons | 6 | 0.3% | 0.3% |
| Cubes | 6 | 11.6% | 10.6% |
| Layers of hexagons, close-packed | 12 | 3.2% | 2.9% |
| Body-centred cubic, two movement rates | 14 | 0.7% | 0.6% |

- *Derived* is the shape that a patch tends to as it grows for ever, from the speed of its front in every direction
  ([a published theorem](docs/research-notes.md#space)). *Found* is at a
  radius of 60 places on a sheet and 18 in 3D. Cubes are the furthest from their limit, and still getting closer to it.
- With movement three times faster, all are rounder: cubes 6.1% and layers 1.8%, derived.
- *Remeasured 2026-12-30.* The first figures (8.2%, 0.7%, 12.6%, 3.7% and 1.3%) came from a throwaway script, which still gives them. It looked in only two or three
  directions, and didn't allow for a patch's slow start. The order is the same, so the choice stands.
- The body-centred one is rounder than layers, but needs two kinds of connection. In the others every neighbour is equally far away, so one chance is enough.
- A layer is itself a sheet of hexagons, so a membrane can be a flat layer inside a cell.
- Cells in real sheets average [close to six neighbours](https://www.frontiersin.org/articles/10.3389/fphy.2022.898160/full), and the
  cell simulator [Spatiocyte](https://arxiv.org/pdf/1605.03726) uses a close-packed arrangement with 12.
- *Reaction rates hardly depend on the shape, but do depend on the dimensions.* At the same speed, squares and hexagons agree to
  within 2 points in 100, while 3D arrangements react faster than 2D ones, as in the table before this one.

**To settle on the way**
- *How big is a place? (settled)* Narrower than what you want to see, with only a few of each scarce particle, and with reactions that
  succeed rarely enough per meeting ([guidance](docs/configuration.md#how-big-a-place-should-be), [`spikes/place_size.py`](spikes/place_size.py)).
  - *Results do change when places shrink,* if a reaction always succeeds: particles that part soon meet again. One enzyme on a sheet, with a chance
    of 1 in 2, took 86 ticks to catch a particle, and 107 with places four times narrower. Derived: 87 and 111.
  - *That can be corrected.* Raising the chance to 0.756, as derived, brought it back to 89.
  - *`two_cells` has places about as wide as they can be.* The A left on the side that uses it up, out of 100, at the same physical size:

    | Places | 10 | 20 (as in the program) | 40 | 100 |
    |---|---:|---:|---:|---:|
    | Derived | 1.52 | 2.34 | 2.42 | 2.36 |
    | The rules alone, without the engine (0.001 to 0.003) | 1.51 | 2.35 | 2.45 | |
    | Measured (standard error 0.01 to 0.04) | 1.51 | 2.35 | 2.45 | 2.35 |

    The total is steady from 20 places up, but at 20 nearly all of that A is in the one place at the border, so its gradient can't be seen.
    An earlier derivation, which took counts to be Poisson, was up to 5% too low.
  - *Not checked:* the other programs in space. Steps that need three or four particles at once, as in the BZ waves, change much more with
    place size, so their settings hold only for the size they use.
- *What does it cost programs? (partly answered)* Splitting TSP's three steps across regions costs time to cross between them, which grows as the
  square of the distance. Reactions of three scarce particles, as in Fibonacci, haven't been tried in space and may be far slower.
- *Storage:* contents are now held per place, so many small stores replace one large one. Check whether exact
  counts are still the right form, and what the capped sample of Phase 6 should then cap.

**Done when** those checks pass and Fibonacci or TSP reaches its answer with its enzymes split across regions.
It also prepares Phase 6: only particles that cross between regions need communication, where today
every particle may go anywhere.

### Phase 6: Scale (done)
Profiled first (2026-12-28), which changed the order. Steps, most useful first:

1. *Skip work that can't matter, and look up what has been worked out before (done).* This is the fast engine below. The interpreter stays, as the
   reference it must agree with.
2. *Turn rules into Python code* when a program is loaded. Now of little use, as each result is worked out only once.
3. *Run regions of places in parallel,* in processes ([measured](#regions-on-the-fast-engine), not built in). The number of regions belongs in the configuration, with a seed for each, so that results don't
   depend on how many cores there are. Compare free-threaded Python 3.14 too, which needs a separate Python to be installed.

Dropped, as they would gain little: *an index of which species bind which site,* because places already group particles by label, and searching is a small
part of the time; and *firing many identical reactions at once,* because most programs have only 1 to 5 copies of each kind in a place. Rust
isn't needed yet.

**Where the time goes**
- *No single part dominates.* Each particle costs about 1 to 9 µs per tick in most programs, however many there are: 16 times the particles
  took about 16 times as long, or less.
- *Most of it is wasted.* In all programs but `nand` and `nand_cofactor`, fewer than 5% of particles take part in a reaction in a tick. In the BZ
  waves, 99% of turns fail, mostly on a small `chance` checked after the search.
- *Interpreting is slow.* One `nand` reaction takes 25 µs. Written by hand as compiled code might look, it takes 3.5.
- *Skipping helps some.* A trial of step 2 made two cells 4.7 times as fast, and five others 1.7 to 2 times. The other nine changed by about 10%
  or less, up or down. The trial's results weren't checked, only its speed.

**The fast engine (built 2026-12-28)** ([`fast.py`](src/spc/fast.py)). Every kind of particle gets a number, and two NumPy arrays hold the kind and the
place of each particle. Movement, and passing over enzymes that can't react, are then whole-array operations. The rest take turns one by one,
and what a reaction makes is worked out once by the reference's own interpreter, then looked up. It does everything the reference does, and is
now the default. On one core, over up to 400 ticks, in ms per tick:

| Program | Particles | Reference | Fast | Times as fast |
|---|---:|---:|---:|---:|
| `kinetics` | 2,000 | 11.7 | 0.14 | 86 |
| `bz_waves` | 114,500 | 454 | 17 | 26 |
| `predation` | 9,900 | 40 | 1.7 | 24 |
| `nand_cofactor` | 3,200 | 20 | 1.3 | 16 |
| `nand_nor` | 4,000 | 8.3 | 0.56 | 15 |
| `fibonacci` | 2,700 | 3.5 | 0.29 | 12 |
| `tsp_split` | 3,400 | 20 | 2.7 | 7.6 |
| `nand` | 3,000 | 36 | 8.3 | 4.4 |
| | 48,000 | 610 | 175 | 3.5 |
| `tsp` | 3,300 | 9.0 | 2.1 | 4.3 |
| | 52,700 | 337 | 143 | 2.4 |

- The other six programs run 3 to 24 times as fast. It gains least where most turns must be taken, as in `nand` and `tsp`.
- A trial first reported 69 times for `bz_waves`. That was over its calm opening ticks only.
- Conditions such as `x == 1 and chance(1, 3)` were worked out afresh in every turn. Since 2026-12-30 the first part is settled in advance, which made
  `kai` 16 times as fast.
- Arrow was considered too, but its arrays are made to be read, not changed in every tick.
- The fast engine keeps its own exact counts and ignores the [storage interface](#storage), so the [capped sample](#storage-for-larger-populations) is built into it directly.

**Do the engines agree?** Neither was taken to be right. [`tests/exact.py`](tests/exact.py) is a third calculation, written from the language guide,
that lists every order of turns and every choice for a few particles, so it can say which engine is wrong. It uses no code of theirs for matching,
expressions, choosing or balancing. It does share the parser and what particles weigh.
- *One tick:* 15 cases covering each feature, and 2,000 random programs, matched the exact chances on both engines. So did four ticks in a row, and crossing
  nested membranes and channels.
- *Whole programs:* all 15 agree within chance. Fibonacci seemed to differ by 3 standard errors in 400 runs, but not in 3,000 new ones.
- *The fast engine was wrong once.* It crashed on an enzyme that holds its particles and has a `consume one`. Fixed.
- *Both were wrong once, in the same way.* When an enzyme gave up at `limits.tries`, equal enzymes in its place were denied a turn, as if they must fail
  too. But another might have been luckier. Where 3 enzymes with 1 try each should react 58% of the time, they did 24%. Fixed in both. No program reaches
  this limit, so no result changes.
- *The check can fail.* Put back the bias described below, or count kinds instead of particles, and it is noticed.

**First evidence for separability** ([`spikes/strips.py`](spikes/strips.py)). The BZ sheet was cut into strips, one per process, on a computer with 12 cores. Each
strip sends its neighbours only the particles that cross, and nothing else is shared.

| Strips | Same sheet (114,000 particles): speedup | Crossing per tick | Sheet that grows with the strips: ms per tick |
|---:|---:|---:|---:|
| 1 | 1 | 0% | 100 |
| 4 | 3.5 | 3% | 123 |
| 12 | 9.8 | 12% | 121 |
| 20 | 10.9 | 20% | 186 |

- With 12 times the sheet on 12 cores, a tick took 1.2 times as long. Past 12, strips share cores, so little more is gained.
- *The chemistry is the same.* In 10 runs each, 7,787 cerium had burst after 60 ticks with 12 strips, and 7,624 in one process (standard errors
  160 and 146).
- In a well-mixed volume every process must talk to every other. That turned out to matter less than expected, as the next section shows.
- `spc sweep` already uses every core, one run on each. Strips help a single large run, not a sweep.

#### Regions on the fast engine

Measured 2026-12-30 with [`spikes/regions.py`](spikes/regions.py), on the same 12 cores. Particles that cross go through shared memory. The volume is cut into
regions, or grows with them. Speedup is in work per second, against the unsplit engine:

| Program | Particles | ms per tick, unsplit | 4 regions | 12 regions |
|---|---:|---:|---:|---:|
| `bz_waves` | 114,500 | 7.7 | 2.2 | 3.3 |
| | 916,000 | 59 | 2.2 | 3.5 |
| | 114,500 per region | 7.9 | 2.4 | 3.2 |
| `nand` | 48,000 | 101 | 3.4 | 6.2 |
| | 12,000 per region | 24 | 3.5 | 7.9 |
| `tsp` | 65,600 | 68 | 2.7 | 4.1 |

- *Well-mixed programs gain most,* although 92% of their particles change region in every tick. Handing over a particle is cheap beside an enzyme's turn, and
  `nand` and `tsp` spend most of their time on turns.
- *In `bz_waves` the limit is memory, not separability.* Regions wait only 10 to 15% of the time on large sheets, and about 1% of particles cross. But 12 separate
  copies that share nothing also slow each other down, 2.2 to 2.7 times, so 12 cores can do at most about 5 times the work. With `nand`, 12 copies slow
  by about 10%. Its arrays are small enough for the cores' own caches, so this points to memory. Smaller numbers in the arrays might help, untested.
- *Small runs have little to split.* Each region costs about 1 ms per tick however few particles it has.
- *The results are the same.* `nand`, `tsp`, `nand_nor` and `fibonacci`, in 30 runs each, agree within chance whole and in 4 regions. `bz_waves` seemed to differ by 2.3 standard errors,
  but not in 100 new runs each: 21,665 burst cerium whole and 21,795 split, with a standard error of about 280 each.
- *Not built in,* as sweeps already use every core and a single run is seldom slow now. It would still need membranes, light, limits on the whole population,
  and observers.

#### Storage for larger populations

Done 2026-12-30. The plan was to store shared subtrees once, then to add the capped random sample.

**Shared subtrees: dropped.** In TSP with 5 to 30 cities, after 20 to 40 ticks, trees take at most 15% of the memory, and sharing equal parts would save about half of
that. Most memory goes on remembered results, 50 to 76%, which already have a limit. New particles also reuse the parts they were made from.

**The capped sample: built,** as [`sample`](docs/configuration.md#sampling-a-large-volume) in the fast engine. It keeps a share of the particles and the same share
of the places, so concentrations don't change and rates follow without any correction. Measured with [`spikes/sampling.py`](spikes/sampling.py):

- *It holds its limit.* TSP with twelve cities and a cap of 20,000 took 5 MB at most, whether it stood for 40,000 particles or 400 million.
- *The error is as derived.* In NAND, the share of ones varies between runs by 0.43 to 0.46 divided by the square root of the particles kept, whether 249 or
  all 15,000. The averages were 0.617 to 0.620, against 0.618.
- *Rare things are lost, as derived.* A kind with n copies, of which a share s is kept, is lost with chance 1 - n x s, or never if that is below 0.

| Cap | Predation, 49,000 particles: both last 1,000 ticks | | Cap | TSP, eight cities, 21,000 particles: best tour found | Average tour, longer than the best by |
|---:|---:|---|---:|---:|---:|
| none | 36 of 36 | | none | 25 of 108 | 3.3% |
| 20,000 | 36 | | 10,000 | 11 | 5.7% |
| 10,000 | 36 | | 5,000 | 11 | 7.9% |
| 5,000 | 32 | | 2,500 | 2 | 10.7% |
| 2,500 | 20 | | 1,250 | 2 | 14.0% |
| 1,250 | 7 | | 600 | 1 | 22.1% |

So a sample suits averages, not a search for one rare best answer. Even the whole TSP run finds the best of eight cities only a quarter of the time in 60 ticks.

**It is a smaller volume, nothing more.** For a well-mixed run whose size is known, fewer places and copies do the same. So in a well-mixed volume, more
particles add precision and rarer events, but not new behaviour. Places that keep their contents can't be sampled this way.

**Done when** there is a measured scaling curve: work per second against places and cores. That is
the first real evidence for or against separability. The capped sample must also hold its memory limit,
with its error against exact storage measured at several caps, including how often it loses a rare best
answer. Both hold: the curves are above, under regions, and the cap is measured here.

**Measured earlier.** Three things limited how fast programs settle:

1. *Taking the first fit (fixed).* `join()` bound the first sum it met and gave up if that sum's answers were
   missing, even when another sum was ready. Enzymes now try other particles until every pattern fits.
2. *Everyone trying the same thing (fixed).* Equal enzymes all searched in the same order, so if the first
   choice fitted but its `when` was false, they all picked it again and all failed. Each was then made to start from a
   random particle in its place, and TSP settled about four times sooner. That was only half right. Going round from one start for every
   pattern still favoured some particles, so enzymes that failed often repeated each other. Since 2026-12-28 each pattern picks evenly from all that is
   free, as the language guide says. TSP settles in 28 ticks instead of 33, and no other program changed measurably. A trial of the fast engine exposed it.
3. *Meeting (inherent).* The last sum and its two answers must land in one of V places together, which takes
   about V² ticks. Fibonacci(5) with 100 queries settles in about 39, 83, 308 and 1,208 ticks with 3, 5, 10 and 20
   places: close to 3V². The number of queries hardly matters: 200 in 10 places take 284, and 300 in 5
   places take 99.

Every tick now moves every particle, so it costs time in proportion to the population, not to a window. In return,
far more reactions happen in each tick, and places are independent within a tick, so they can run in
parallel, as measured above.

About the search:
- Equal particles are tried only once, and equal enzymes don't repeat a failed search in the same place and tick.
- A false `when` is never retried: that would change the odds of `chance`.
- The worst case is severe: three linked patterns, nothing alike and no match take about n³ tries among n
  particles in a place. So an enzyme stops after `limits.tries` (10,000) and the run reports it.

### Phase 7: Research, pick by interest
- Gillespie-style event timing, compared with places and fixed ticks. At most one reaction per enzyme per tick is
  what still limits speed when substrate is plentiful.
- Shape- and size-dependent diffusion, where the 2010 work stopped.
- N-grams and tree-aware statistics, both as storage for very large, repetitive populations and as a
  source of mutation, since they produce plausible new particles.
- Evolving enzymes instead of writing them by hand. This may need enzymes that hold an editable rule,
  since today they can only choose the parameters of a rule that already exists.
- A visual viewer for spatial runs.

## 7. Risks

- **Performance.** Pure Python may be slow for large programs. Phases 2–3 only need the 2009 scale (up to
  a few thousand particles); Phase 6 handles the rest.
- **A capped sample can drop rare species**, perhaps the best tour. Options include protecting chosen
  species from thinning.
- **Corrected results may be less flattering.** Better to learn that in Phase 3 than after Phase 6.
- **Thin test data.** Most saved outputs are single runs, and some may predate the final version of their
  program. The Fibonacci run is the only one I've validated.

## 8. Decisions for you

Still open; I've assumed the first option.

- **Goal:** a research platform for testing the parallelism claim. *Or* a teaching tool or demo, which
  would move visualisation up to Phase 3.

**Decided 2026-12-27:** the language can say that an enzyme stays bound (`hold`), because real reaction rates depend on it.

**Decided 2026-12-27:** space is one model: places that keep their contents, connected to each other. The
well-mixed volume is the special case where everything can go anywhere. There is no separate compartment layer.

**Decided 2026-12-26:** where possible and realistic, the simulation should behave as real protein interactions do.
If it does the opposite, the simulation changes. Hence `places`, not a window. Theory and practice should agree for
sound reasons: predictions are derived from the rules, never fitted.

**Decided 2026-12-26:** the language and example programs are correct on their own terms, with no
allowances for past mistakes. The 2009 behaviour was imitated only in tests, to check consistency, until Phase 3 was done.

**Decided 2026-12-26:** enzymes are short named rules, not tree programs. They can build each other by
emitting a rule's name with parameters; editing a rule's structure is left out for now.

**Decided 2026-12-26:** enzyme code lives in plain-text `.spc` files; all configuration is JSON.

**Decided 2026-12-26:** storage is swappable: exact counts first, then a capped random sample. N-grams
stay an experiment.
