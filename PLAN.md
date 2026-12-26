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

A plain count per species is smaller, exact and faster here. Lossy storage could still pay off if the
number of distinct species explodes, so it stays on the research list, not in the core.

**What this means for the published claims**

- The NAND equilibrium is sound. I re-derived it independently of the code.
- Reaction *rates* will change once 2–4 are fixed. Redo the kinetics curves before citing them.
- The paper models chained NAND as first-order decay, but each reaction binds two inputs. Re-derive it.
- Fibonacci(5) never settled on its answer: at t=10,000 there were 1,262 copies of F(5) and 5,254 of F(4).
  That is a program-design problem worth revisiting.

## 3. Keep, change, drop

| Keep | Change | Drop |
|---|---|---|
| Enzymes as tree programs | XML → JSON | All XML, the `spcpp_*` macros, XML tree viewers |
| `MATCH`, `EMIT`, `DENATURE`, `$1` | n-gram tree → count per species | `TwoStageHash`, `Tree`, `Expression`, other utilities |
| The operator set | Matching → exact by default, explicit wildcards | `NOTYET` (patterns become their own syntax) |
| The shorthand notation | Compile-time debug flags → tracing and logs | Swing GUI, Java 3D, Batik, Ant |
| Tick: infuse, react, diffuse, observe | Global randomness → one seed per run | Tag/back-substitution of declared enzymes |
| Named enzymes; assays | One `Monitor` class per program → generic observers | Perl generators and log scrapers |
| **Saved outputs, as test data** | Channels: specified, then rebuilt | `*~` backups, old release archives |

`reference/` stays untouched as an archive.

## 4. File formats

**JSON for all configuration.** JSON has no comments or multi-line strings, so an enzyme embedded in it
would be harder to read than the XML was. So enzyme code goes in small plain-text `.spc` files, using
your existing shorthand, and JSON refers to them by name.

`nand_chain.json`

```json
{
  "enzymes": "nand_chain.spc",
  "seed": 1,
  "ticks": 200,
  "window": 100,
  "params": { "data": 150, "enzyme": 50 },
  "compartments": ["main"],
  "infuse": [
    { "into": "main", "copies": "$data",   "species": ["A(0)", "A(1)"] },
    { "into": "main", "copies": "$enzyme", "species": ["nand_ab", "nand_bc"] }
  ],
  "observe": [
    { "name": "A", "count": "A(_)" },
    { "name": "B", "count": "B(_)" },
    { "name": "C", "count": "C(_)" }
  ]
}
```

`nand_chain.spc`

```text
# Bind two A values, replace one of them (chosen at random) with a B.
enzyme nand_ab:
  IF( AND( MATCH(A(int)) MATCH(A(int)) )
      COMPLEX(
        EMIT( B( NOT( AND( GETCHILD($1 0) GETCHILD($2 0) ) ) ) )
        IF( RANDOM  DENATURE($1)  DENATURE($2) ) ) )
```

The exact `.spc` syntax is settled in Phase 1. `A(0)` is shorthand for your `COMPLEX(NOOP:A VALUE)`.

- `$name` substitution is the only templating. Anything needing loops or arithmetic (an n-city TSP, an
  n-stage chain) is a short Python function that builds the same configuration.
- Files are checked on load, with errors that name the offending field.
- Each run writes a folder: resolved `config.json`, `summary.json` (seed, version, timing) and
  `series.csv`. CSV suits large tables and opens anywhere.
- XML is not supported. The six old programs are ported once, by hand.

## 5. Design

```text
src/spc/
  protein.py     immutable, hashable trees
  language.py    parser and printer for .spc
  matching.py    patterns and binding
  operators.py   one small function per operator
  engine.py      a compartment and its tick
  space.py       compartments, diffusion, membranes   (Phase 4)
  config.py      JSON loading and validation
  observe.py     assays and time series
  cli.py         spc run | sweep | plot
programs/        ported experiments (.json + .spc)
tests/
```

- **Species, not particles.** Identical proteins are one entry with a count.
- **A reaction is all or nothing.** It binds everything and commits, or releases everything.
- **Counts never go negative**, and any program can be flagged as mass-conserving and checked every tick.
- **Reproducible.** Same config and seed give the same output, including in parallel (one random stream
  per compartment).
- **Dependencies:** `numpy`, `pydantic`, `matplotlib`; for development `pytest`, `hypothesis`, `ruff`.
  All managed by `uv`, with `requires-python = ">=3.14"`.

## 6. Phases

Each phase ends in something runnable, and its exit test must pass before the next begins.

### Phase 0: Project setup
`git init`, `uv init --package`, lint and test commands, GPL-3.0 licence (a port of GPLv3 code, crediting
UNC Charlotte as the original does).
**Done when** `uv run pytest` and `uv run spc --help` work from a clean checkout.

### Phase 1: The language
Protein trees, `.spc` parser, matcher, operators, and one written definition for each operator, settling
finding 9.
**Done when** all enzymes from the six programs parse and survive a print/parse round trip, each operator
has tests, and a mask for 2 does not bind 3.

### Phase 2: One compartment
The tick loop, JSON configuration, observers and CLI. Also a test-only "2009 mode" that reproduces
findings 1–4, so the general engine can be checked against your saved data and not just my hard-coded
replay.
**Done when**
- 2009 mode matches the saved Fibonacci(5) run across replicates;
- the corrected engine reaches 0.62 / 0.38 on NAND;
- conservation tests pass on randomly generated programs.

### Phase 3: Bring back the experiments
Port chained NAND, Fibonacci, TSP-4/5, predation, the oscillator and the kinetics curves. Add replicated
runs with confidence bands. Redesign Fibonacci so it settles on its answer.
**Done when** each has a one-command run and plot, plus a short note on old versus corrected results.
2009 mode is then deleted.

### Phase 4: Space (the missing half of the thesis)
Compartment graphs, conserving diffusion with per-species mobility, membranes, and channels (an activator
pattern plus a pass-through pattern, as in your to-do list). The first program is your two-cell sketch:
A→B on the left, B→A on the right.
**Done when** pure diffusion matches the analytic solution, no mass is lost, and Fibonacci or TSP runs with
its enzymes split across compartments.

### Phase 5: Scale
Profile first. Then, in order: index which species can bind which site; fire many identical reactions at
once; run compartments in parallel, comparing free-threaded Python 3.14 with processes. Rust is a
fallback only if profiling demands it.
**Done when** there is a measured scaling curve: work per second against compartments and cores. That is
the first real evidence for or against separability.

### Phase 6: Research, pick by interest
- Fixed-size window versus Gillespie-style event timing. The window caps reactions per tick, which may
  itself cause part of the saturation in the kinetics curves.
- Shape- and size-dependent diffusion, where the 2010 work stopped.
- Lossy storage, for problems whose species count really explodes.
- Evolving enzymes instead of writing them by hand.
- A visual viewer for spatial runs.

## 7. Risks

- **Performance.** Pure Python may be slow for large programs. Phases 2–3 only need the 2009 scale (about
  100–1,000 particles sampled per tick); Phase 5 handles the rest.
- **Corrected results may be less flattering.** Better to learn that in Phase 3 than after Phase 5.
- **Thin test data.** Most saved outputs are single runs, and some may predate the final version of their
  program. The Fibonacci run is the only one I've validated.

## 8. Decisions for you

Still open; I've assumed the first option each time.

1. **Goal:** a research platform for testing the parallelism claim. *Or* a teaching tool or demo, which
   would move visualisation up to Phase 3.
2. **Old results:** correct the semantics and document what changed. *Or* preserve the 2009 behaviour
   permanently, for example to support published figures.

**Decided 2026-12-26:** enzyme code lives in plain-text `.spc` files; all configuration is JSON.
