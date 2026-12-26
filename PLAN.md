# SPC in Python: review and phased plan

Written 2026-12-26, from a review of `reference/` (Java, 2004–2010).

**Recommendation:** rewrite, don't translate. Keep the language, the idea of enzymes as programs, and
the saved experiments. Replace the storage, matching bookkeeping, XML and GUI. Get one compartment
provably correct first, then build the part that was never demonstrated: many compartments in parallel.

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
| 3 | The window is sampled with replacement. | Tested with 4 | Scarce species are overdrawn; the saved data contains counts of `-1`. |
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

**What this means for the published claims**

- The NAND equilibrium is sound. I re-derived it independently of the code.
- Reaction *rates* will change once 2–4 are fixed. The redone kinetics curves are in section 6, Phase 3; don't cite the
  old constants.
- The paper models chained NAND as first-order decay, but each reaction binds two inputs. Re-derive it.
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
  "ticks": 200,
  "window": 100,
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

[`docs/configuration.md`](docs/configuration.md) describes the JSON. Phase 5 will add compartments to it.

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
  storage.py     what a compartment holds: the interface and its versions
  engine.py      a compartment and its tick
  space.py       compartments, diffusion, membranes   (Phase 5)
  config.py      JSON loading and validation
  observe.py     measurements taken during a run
  runner.py      runs a configuration and saves the results
  cli.py         spc run   (sweep and plot in Phase 3)
programs/        ported experiments (.json + .spc)
tests/
```

- **A reaction is all or nothing.** It binds everything and commits, or releases everything.
- **Counts never go negative.** Conserving mass and energy is investigated in Phase 4.
- **Reproducible.** Same config and seed give the same output, including in parallel (one random stream
  per compartment).
- **Standards are enforced.** Ruff checks for Pythonic style and mypy, in strict mode, for complete type
  hints. Both run as part of `uv run pytest`.
- **Dependencies:** `pydantic` now, `numpy` and `matplotlib` when first needed; for development `pytest`,
  `hypothesis`, `ruff`, `mypy`.
  All managed by `uv`, with `requires-python = ">=3.14"`.

### Storage

Probabilistic storage remains a goal, for problems too large to hold exactly. The *possible* species may
be astronomically many, but the species *present* can never outnumber the particles, so exact storage goes
further than the N! blow-up of the early rule-based version suggests.

The engine only uses a small interface (add, remove, sample a window, count matches, total), so the
storage behind it can be swapped per run:

| Version | Loses | Phase |
|---|---|---|
| **Exact counts**: one entry and a count per species | Nothing | 2 |
| **Shared subtrees**: repeated parts stored once | Nothing | 6 |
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

### Phase 3: Bring back the experiments
All the programs now run. Still to do: replicated runs with confidence bands, and plots.

**Fibonacci (done):** redesigned so that every query ends as exactly one answer. A split leaves a sum that
waits for two answers, so each answer has exactly one use and none can be stranded. 100 copies of query(5)
settle in about 230 ticks. Phase 6 has measurements of what limits that.

**TSP (done):** five cities, the same ones as 2009. In 100 of 100 runs, all that remained were copies of the
shortest round trip, 2,013, within 360 ticks. In 2009, 12 paths were unfinished and 9 of 202 tours were outside the best group
after 3,000 ticks, for trips that don't return home. More cities would use the same enzymes.

**Predation (done):** wolves and sheep live together. The sheep peak first, the wolves follow about 160 ticks
later, and the swings then shrink. None of 32 runs died out within 900 ticks, and the sheep never fell below 27.
- *Enzymes must outnumber the animals.* With 10 of each, as in 2009, a fixed number of animals can eat, age or
  die per tick, however many there are. Those settings, on the corrected engine, killed everything by tick
  820 in all 3 runs. With 200 of most, and 2,000 for grass, each animal has a steady chance of acting.
- *Hunting sets the risk.* The 2009 chance of 25% leaves few sheep after the first crash. At 18%, 1 run in 16
  died out within 4,000 ticks. The run uses 15%.

**Oscillator (done):** 100 oscillators, each with its own clock. If all of them fit in the window they step
together, and their average follows a cosine. With a window of 100 each steps in about 47% of ticks, so they
drift apart and the average fades, though no single one does. If the chance of a step is p, theory gives
(1 - p + p e^(-iw))^t. After 3,000 ticks the average swing is 0.863 of what it was; theory says 0.861.
Whole-number rounding slows small swings, so the run starts at 1,000,000 rather than the thousands of 2009.

**Kinetics (done):** what the 2009 experiments do and don't show.

*Speed against substrate (`kinetics`).* A window of W, drawn from E enzymes and S substrates, lets about
W·S/(E + S) react per tick while S < E, and W·E/(E + S) after that.
- *Our theory and engine should agree, and do.* The rule turns one substrate per enzyme per tick, so the count
  must be whichever is scarcer in the window. That follows from the rule, with nothing fitted.
- *It should not agree with Michaelis-Menten beyond the shape of the curve, and doesn't.* That equation comes from
  enzymes being busy while bound. Ours react at once; the curve comes only from sharing the window. So the
  "top speed" W is never approached (the peak is about W/2, at S = E), and when substrate is scarce, doubling
  the enzyme nearly halves the speed: 16.9 to 9.3 at S = 200. In a real enzyme it would double.
- *The published figure should not be cited.* It divided reactions by the seconds the computer took, which fell
  from 10.4 to 1.9 as S rose. That moved the peak from 1,300 to 3,000 substrate. The constants 318 and 4,111,
  and the comparison with acetylcholinesterase, rest on it.
- *The raw counts behind it are sound.* They are totals over 11 ticks, in `vmax.ods`. The engine with the 2009
  quirks reproduces them from the original settings. Without the quirks, totals are 15% lower at S = 100, 14 to 19%
  higher near S = E, and within 5% from S = 2,000 up.

*NAND with a cofactor (`nand_cofactor`).* Each reaction changes the share of ones, a, by 1 - a - a² wires on
average, so da/dt = (r/M)(1 - a - a²), for r reactions per tick among M wires.
- *The 2009 exponential is a fair approximation.* It isn't the exact solution, but fits it to 0.0004. The fitted k is
  about 3% below √5·r/M.
- *Our theory and engine should agree, and do,* within 0.0014 over 200 ticks (16 runs).
- *The 2009 rates are not explained.* The original settings (`spc_rate-limiting.xml`: 10,000 each of zeros, ones and
  enzymes, window 2,000) should give a rate that rises all the way to 100% cofactor. The saved rates are twice
  that at first, and peak near 65%. The emulated quirks don't account for it. If each reaction had changed two
  wires and used up four, it would fit within about 20%, but that is a guess made after seeing the data.

Programs are written to be correct, not to resemble 2009. Imitating old behaviour is only for checking
consistency, and stays in tests.
**Done when** each has a one-command run and plot, plus a short note on old versus corrected results.
2009 mode is then deleted.

### Phase 4: Conservation of mass and energy
An original goal that was never coded: the dissertation says the system "does not enforce conservation of
mass", though "it is recommended". Investigate it here, once the experiments show what real programs do and before
space adds more ways to gain or lose particles.

Today a rule can create or destroy anything. Of the ported programs only NAND and the
oscillator keep their particle count constant; predation creates particles from nothing, and
Fibonacci grows about fivefold before shrinking back.

Questions to settle, each with a small experiment:
- **What is mass?** Candidates: one per particle; the size of its tree; or a mass declared per label. By
  tree size, does the integer 1000 weigh more than 1?
- **What does an enzyme weigh?** It is stored as a name and parameters, but its rule may be large. Building
  one should cost something, or enzymes that copy themselves are free.
- **What is energy?** Perhaps a separate quantity that reactions spend, supplied from outside, like ATP.
  Predation already tracks energy by hand, so it is a natural first test.
- **How is it enforced?** Reject unbalanced rules when loaded; make an unbalanced reaction fail; or only
  measure and report. Conditions and `rest...` may make the first impossible for some rules.
- **Where does the balance go?** Perhaps rules draw on food particles and leave waste, which would also
  limit runaway growth without an arbitrary cap.
- **What does it cost the programmer?** Rewrite NAND, Fibonacci and TSP to conserve, and compare rule
  length, speed and accuracy with the originals.

**Done when** there is a written recommendation backed by those rewrites, and either a per-program
conservation setting that is checked on every reaction, or a documented reason not to have one.

### Phase 5: Space (the missing half of the thesis)
Compartment graphs, conserving diffusion with per-species mobility, membranes, and channels (an activator
pattern plus a pass-through pattern, as in your to-do list). The first program is your two-cell sketch:
A→B on the left, B→A on the right.
**Done when** pure diffusion matches the analytic solution, no mass is lost, and Fibonacci or TSP runs with
its enzymes split across compartments.

### Phase 6: Scale
Profile first. Then, in order: index which species can bind which site; fire many identical reactions at
once; run compartments in parallel, comparing free-threaded Python 3.14 with processes. Rust is a
fallback only if profiling demands it.

Also add the two larger-scale storage versions: shared subtrees, then the capped random sample.
**Done when** there is a measured scaling curve: work per second against compartments and cores. That is
the first real evidence for or against separability. The capped sample must also hold its memory limit,
with its error against exact storage measured at several caps, including how often it loses a rare best
answer.

**Measured so far** (`spikes/window_scaling.py`, Fibonacci(5), 8 runs each). Three things limit settling:

1. *Taking the first fit (fixed).* `join()` bound the first sum it met and gave up if that sum's answers were
   missing, even when another sum was ready. Enzymes now try other particles until every pattern fits. With
   100 queries and everything in the window, settling fell from about 87 ticks to 20, and from about 30 s to
   0.2 s.
2. *The window (still there).* With 100 queries, windows of 50, 100, 200 and 400 settle in about 930, 230,
   86 and 39 ticks. With the window fixed at 100, going from 100 to 300 queries takes 230 to 2,170 ticks. The
   slow part is the end: the last sum and its two answers must be drawn together, which takes about
   (population / window)³ ticks. Measurements match that within their error.

So the window must grow with the population. The search makes that affordable: 100, 200 and 400 queries with
matching windows all settle in 230 to 250 ticks, and take 0.3, 0.5 and 0.9 seconds.

3. *Everyone trying the same thing (fixed).* In a tick, equal enzymes all searched in the same order. If the
   first choice fitted but its `when` was false, they all picked it again and all failed. Each enzyme now
   starts looking from a random place in the window.

| Program | Before | Random start |
|---|---|---|
| TSP, window 100 / 200 / 400: ticks to settle | 2,624 / 2,374 / 2,340 | 666 / 315 / 162 |
| NAND: share of ones (theory 0.618) | 0.6185 ± 0.0004 | 0.6182 ± 0.0004 |
| NAND chain: ticks to finish | 100 ± 3 | 102 ± 4 |
| Fibonacci, window 100: ticks to settle | 244 ± 13 | 226 ± 8 |
| Predation: sheep after 60 ticks | 219.2 ± 0.4 | 221.9 ± 0.4 |
| Predation, fast-growing grass: sheep after 4,000 ticks | 522 ± 5 | 605 ± 6 |

Only programs whose `when` depends on the particles chosen are affected, as expected: NAND and Fibonacci's
`join()` have no `when`. Predation changes because weak sheep and short grass no longer block every copy of
an enzyme for the whole tick. A tick usually takes about 5 to 20% longer.

About the search:
- Equal particles are tried only once, and equal enzymes don't repeat a failed search in the same tick.
- A false `when` is never retried: that would change the odds of `chance`.
- The worst case is severe: three linked patterns, nothing alike and no match take about window³ tries. So an
  enzyme stops after `limits.tries` (10,000) and the run reports it. The programs measured needed at most 223.

### Phase 7: Research, pick by interest
- Fixed-size window versus Gillespie-style event timing. In our engine the window is the only cause of
  saturation in the kinetics curves (Phase 3).
- Enzymes that stay busy: a bound complex that takes time to release its product, as real ones do. That is
  what gives real enzymes their top speed.
- Shape- and size-dependent diffusion, where the 2010 work stopped.
- N-grams and tree-aware statistics, both as storage for very large, repetitive populations and as a
  source of mutation, since they produce plausible new particles.
- Evolving enzymes instead of writing them by hand. This may need enzymes that hold an editable rule,
  since today they can only choose the parameters of a rule that already exists.
- A visual viewer for spatial runs.

## 7. Risks

- **Performance.** Pure Python may be slow for large programs. Phases 2–3 only need the 2009 scale (about
  100–1,000 particles sampled per tick); Phase 6 handles the rest.
- **A capped sample can drop rare species**, perhaps the best tour. Options include protecting chosen
  species from thinning.
- **Corrected results may be less flattering.** Better to learn that in Phase 3 than after Phase 6.
- **Thin test data.** Most saved outputs are single runs, and some may predate the final version of their
  program. The Fibonacci run is the only one I've validated.

## 8. Decisions for you

Still open; I've assumed the first option.

- **Goal:** a research platform for testing the parallelism claim. *Or* a teaching tool or demo, which
  would move visualisation up to Phase 3.

**Decided 2026-12-26:** the language and example programs are correct on their own terms, with no
allowances for past mistakes. The 2009 behaviour is imitated only in tests, to check consistency.

**Decided 2026-12-26:** enzymes are short named rules, not tree programs. They can build each other by
emitting a rule's name with parameters; editing a rule's structure is left out for now.

**Decided 2026-12-26:** enzyme code lives in plain-text `.spc` files; all configuration is JSON.

**Decided 2026-12-26:** storage is swappable: exact counts first, then a capped random sample. N-grams
stay an experiment.
