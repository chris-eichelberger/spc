# Old and corrected results

What each program showed in 2009, what the corrected version shows, and what can still be relied on. The 2009 numbers
come from the saved output in `reference/`, usually a single run. The new ones come from the commands shown, and
predictions follow from the rules, with nothing fitted. [changes-since-2009.md](changes-since-2009.md) lists what
changed in the language and the simulator.

"The original documentation" below means the project's incomplete notes and drafts. The longest of them was never finished,
submitted or reviewed, so treat its claims as working notes, not as established results.

| Program | Does the 2009 result stand? |
|---|---|
| [NAND](#nand) | **Yes.** It settles at 0.618 ones |
| [NAND chain](#nand-chain) | **Partly.** The stages run in order, but not by the original equations |
| [NAND with a cofactor](#nand-with-a-cofactor) | **Partly.** More cofactor speeds it up, but too much never slows it |
| [NAND against NOR](#nand-against-nor) | **No result to compare.** It was only an idea, and now works as derived |
| [Reaction rates](#reaction-rates) | **No.** Don't cite the figure or its constants |
| [Fibonacci](#fibonacci) | **No.** It never settled on its answer |
| [Travelling salesman](#travelling-salesman) | **Mostly.** It found the shortest path; some leftovers were never there |
| [Predation](#predation) | **No.** Both species died out, though the counts say 7 of each survived |
| [Oscillator](#oscillator) | **No result to compare.** It wasn't chemistry, and is now replaced by a real reaction |

## Particles that were not there

Two saved runs, predation and TSP, end with particles that had already gone. The 2009 engine could use up the same
particle twice, which left a count of -1. Two things followed:

- The monitors ignored negative counts. One sheep at +1 and another at -1 were reported as one sheep, not none.
- The sampler picked a kind of particle by its net count. Once the sheep came to zero in total, none was ever
  picked again.

So a run could freeze with survivors on display that could never eat, age or be eaten. Counts can no longer go
negative.

## NAND

**2009:** a mix of zeros and ones settles where reactions make as many ones as they destroy. The share of ones, a,
satisfies 1 - a - a² = 0, so it is 0.618. A saved run averages 0.615 after tick 100.

**Now:** 0.618, averaged over ticks 51 to 200 of 20 runs.

**Verdict:** sound. The balance doesn't depend on how fast reactions go, so the engine's faults didn't move it.

```bash
uv run spc sweep programs/nand.json --plot
```

## NAND chain

**2009:** wires at stage 0 become wires at stage 1, then stage 2. The original documentation says this matches a first-order
decay, dA/dt = -kA. Its curve doesn't fit its own data: at tick 10 it has 360 wires at stage 0, and the run has 489.

**Now:** stage 0 falls in nearly a straight line, about 50 wires per tick, because the 50 enzymes of that stage
are all busy. It slows only when wires are scarce. The prediction is the number of enzymes or pairs of wires in each
place, whichever is less. Averages of 20 runs stay within 2 wires of it, out of 300, for the first 100 ticks:

| Tick | Stage 0, 1, 2 | Predicted |
|---:|---|---|
| 2 | 200, 76, 24 | 200, 77, 24 |
| 4 | 101, 100, 99 | 101, 100, 99 |
| 8 | 10, 39, 251 | 10, 40, 251 |
| 20 | 1, 2, 297 | 1, 1, 297 |

One wire stays at each of the first two stages, since a lone wire has no partner.

**Verdict:** the claim that serial steps run in order holds. The equations don't: each reaction needs two wires and
an enzyme, so it isn't first-order.

```bash
uv run spc sweep programs/nand_chain.json --plot
```

## NAND with a cofactor

**2009:** without cofactor nothing happens, and more makes it settle sooner. Above about 65% cofactor the rate
constant fell again. The paper took that as a correct model of a rate-limiting cofactor.

**Now:** the rate rises with the cofactor and levels off. Reactions in 60 ticks, averages of 20 runs:

| Cofactor | 0 | 1,000 | 8,000 |
|---|---:|---:|---:|
| Reactions | 0 | 14,831 | 24,899 |
| Predicted | 0 | 14,857 | 24,869 |

All 8 amounts tried had the prediction inside their 95% range.

**Verdict:** the rise is real. The fall was caused by the fixed window: extra cofactor pushed wires and enzymes out of it.
The original curve, 0.618 - 0.118·e^(-kt), is a good approximation but not the exact solution, and its k came out
about 3% low. The original rates can't be traced to any archived version of the program.

```bash
uv run spc sweep programs/nand_cofactor.json --ticks 60 --vary cofactor=0,100,250,500,1000,2000,4000,8000 --plot
```

## NAND against NOR

**2009:** an idea in the original documentation, with no results: a cell of 100 compartments, all empty except two, one with NAND and one
with NOR. It was meant to show diffusion, and each function transforming what the other made.

**Now:** `programs/nand_nor.json` does this on a sheet of 10 by 10 hexagons. Each of the two places starts with 2,000 wires, half of them ones, and
20 enzymes that stay there.
- *The wires spread as if there were no enzymes.* A reaction replaces a wire where it was, so only movement changes how many there are.
- *Neither wins.* Each keeps its own surroundings near the value it settles at alone, 0.618 or 0.382, with a slope between them.
  With fewer enzymes, movement mixes the wires faster than they react, and the two sides grow alike.

Share of ones once settled, averaged over 80 runs with 20 enzymes and 40 runs with the others. Standard errors are 0.0025 or less:

| Enzymes of each kind | NAND's place | Derived | NAND's half | Derived | NOR's half | Derived | NOR's place | Derived |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.526 | 0.525 | 0.509 | 0.508 | 0.492 | 0.492 | 0.476 | 0.475 |
| 3 | 0.558 | 0.557 | 0.520 | 0.519 | 0.480 | 0.481 | 0.445 | 0.443 |
| 8 | 0.595 | 0.593 | 0.533 | 0.531 | 0.468 | 0.469 | 0.406 | 0.407 |
| 20 | 0.618 | 0.619 | 0.539 | 0.540 | 0.459 | 0.460 | 0.381 | 0.381 |

- *If the enzymes wander too, it ends in a draw.* The two halves are 0.538 and 0.462 after 20 ticks, and 0.498 and 0.500 after 500. When x is the share
  of ones, each NAND reaction adds 1 - x - x² ones on average and each NOR adds (1 - x)² - x. Together that is 2 - 4x, which is 0 at one half.
- *Well mixed, their numbers decide.* The balance moves smoothly between the two values:

| NAND, as a share of the enzymes | 0% | 10% | 25% | 50% | 75% | 90% | 100% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ones | 0.382 | 0.404 | 0.438 | 0.500 | 0.561 | 0.596 | 0.617 |
| Derived | 0.382 | 0.404 | 0.438 | 0.500 | 0.562 | 0.596 | 0.618 |

**Verdict:** the idea was sound. The derivation treats the wires in one place as independent of each other, which is close enough here.

```bash
uv run spc sweep programs/nand_nor.json --plot
uv run spc sweep programs/nand_nor.json --set enzyme_drift=100 --plot
```

## Reaction rates

**2009:** 1,000 enzymes met different amounts of substrate for 11 ticks. The original curve resembles
Michaelis-Menten, with a top speed of 318 per second and a constant of 4,111. The original documentation doubted those
constants itself.

**Now:** the same experiment, counting reactions in 11 ticks:

| Substrate | 100 | 1,000 | 1,300 | 3,000 | 7,000 |
|---|---:|---:|---:|---:|---:|
| 2009 | 78 | 368 | 378 | 273 | 137 |
| Now | 90 | 877 | 1,138 | 2,555 | 5,504 |
| Predicted | 89 | 878 | 1,137 | 2,555 | 5,492 |

Totals now keep rising. They can't pass 11,000, one reaction for each enzyme in each tick. The sizes of the two rows
aren't comparable, because 2009 looked at 100 particles per tick; their shapes are.

**Verdict:** don't cite it.
- Reactions were divided by the seconds the *computer* took, which fell from 10.4 to 1.9 as substrate rose. That moved
  the peak from 1,300 to 3,000.
- The fall after the peak, mentioned in a footnote, was the window again. In real life more substrate doesn't do
  that to a simple enzyme.
- The comparison with acetylcholinesterase, about 39,000 times faster, rests on the same seconds.
- This program can't show Michaelis-Menten kinetics, because its enzymes are never busy: each reacts at once. With
  `hold`, enzymes stay bound for a while, and the engine does follow that equation, with its predicted constants.
  `programs/michaelis_menten.json` runs it.

```bash
uv run spc sweep programs/kinetics.json --ticks 11 --vary substrate=100,1000,1300,3000,7000 --plot
```

## Fibonacci

**2009:** 1,000 queries for F(5) ended, after 10,000 ticks, as 1,262 copies of F(5), but also 5,254 of F(4), 1,338 of
F(2) and 148 of F(0).

**Now:** 100 queries end as exactly 100 copies of F(5) = 5, and nothing else. In 60 runs, the average passed 95 copies
by tick 21, and the slowest run finished at tick 214.

**Verdict:** the values were right, but the run never settled, for two reasons:
- Joining two answers used up only one of them, so spare answers piled up.
- Asking for answer 2 could also bind answer 3. That gave the old runs most of their F(4), from F(1) + F(3). It
  is right only because F(1) = F(2).

Now each split leaves a sum waiting for exactly two answers, so none are left over.

```bash
uv run spc sweep programs/fibonacci.json --runs 60 --plot
```

## Travelling salesman

**2009:** five cities, looking for the shortest path that doesn't return. It found 1,458, which is the true optimum. After
3,000 ticks it reported 202 paths, 193 in the best group, and 12 unfinished.

**Now:** the same cities, looking for the shortest round trip, which is 2,013. In all 60 runs a shortest trip was found
by tick 12. By tick 33 nothing else was left: no unfinished paths, and only shortest trips.

**Verdict:** the answer was right. The 12 unfinished paths almost certainly weren't there: their counts stopped changing
at tick 2670, though plenty of enzymes were left to extend them. The 9 longer paths may be the same. The two
lengths, 1,458 and 2,013, answer different questions and shouldn't be compared.

```bash
uv run spc sweep programs/tsp.json --runs 60 --plot
```

### Enzymes in separate regions

`programs/tsp_split.json` gives each job its own region on a sheet of 12 by 5 hexagons: paths are built on the left, closed in the middle, and compared
on the right. The rules and contents are the same, and paths, tours, distances and spares move freely.
- *It still finds the answer.* In all 40 runs, only shortest trips were left. On average 41.5 were (standard error 1.2). Every order of cities is
  equally likely and 10 of the 120 are shortest, so 41.7 of the 500 were expected.
- *It takes about 20 times as long.* Nearly all of that is waiting for the last long tours to wander into the region that compares them.

Ticks until only shortest trips were left, with standard errors:

| Enzymes | Spares, and of each distance | Measured | Derived |
|---|---|---:|---:|
| Everywhere on the sheet | 2,000 and 50 | 53 (1) | |
| Split | 2,000 and 50 | 1,186 (25) | 1,129 |
| Split, more materials | 6,000 and 150 | 1,078 (38) | 1,031 |
| Split, if every enzyme worked at once | | | 922 |

So movement alone takes 922 ticks. Meeting partners, and waiting for materials to drift to where they are used, add the rest. The derivation uses
average amounts, while a real place sometimes runs out, which may be why the engine is slightly slower in both cases.

**What it means:** each region needs to know only about its neighbours, which is what running regions in parallel requires. The price is
the time to cross them. For diffusion, that grows as the square of the distance, so regions should be small, or hold every enzyme.

```bash
uv run spc sweep programs/tsp_split.json --plot
uv run python spikes/tsp_split.py
```

## Predation

**2009:** the saved 20,000-tick run ends with 200 grass, 7 sheep and 7 wolves, unchanged from tick 1832. It looks like a steady
balance, but **both species had died out.** The log lists every birth and death, and they add up to no sheep at tick 434 and no
wolves at tick 1832, the very ticks at which each count stuck at 7.

**Now:** wolves and sheep rise and fall in turn, as the Lotka-Volterra equations describe, and the wolves follow the sheep by about
a quarter of a cycle. A cycle takes about 195 ticks; the rules imply 194. In 20 runs of 3,000 ticks, about 15 cycles, neither
species died out. The fewest seen were 54 sheep and 21 wolves.

**Verdict:** the 2009 run shows a collapse, not a balance. Tuning could keep both species alive, but only at steady numbers, so
the rules were replaced:
- *Sheep and wolves breed by eating.* In 2009 two of a kind had to meet, so a small group could hardly grow.
- *Rates follow numbers.* With 10 of each enzyme, a fixed number of animals could act per tick, however many there were.
  Now there are 2,000 places, so animals are sparse and each has much the same chance of eating or being eaten.
- *Grass is plentiful,* so sheep are held back by wolves, not by food.
- *Nothing comes from nothing.* In 2009 grass grew from nothing, and a wolf gained 20 units whatever its sheep held. Now
  bodies are reused, and all energy comes from light.

The amounts were chosen to give cycles. Their length, their averages and the wolves' delay then follow from the rules.

```bash
uv run spc run programs/predation.json
uv run spc plot runs/predation-001 --show sheep --show wolves
```

## Oscillator

**2009:** no saved run was found. It was meant to swing like the Belousov-Zhabotinsky (BZ) reaction, but the swing was
arithmetic inside each particle, which held its own time, position and velocity. The particles never affected each other. The force
also grew with the square of the displacement, so it wasn't harmonic either.

**Now:** `programs/bz.json` has the steps of the accepted explanation of the BZ reaction, and the rhythm comes from
particles reacting with each other. Bromous acid makes more of itself in a burst, which changes the colour of the cerium. The cerium
then slowly releases bromide, which ends the burst and holds back the next until it is used up.
- *It keeps time.* With 200 places, a burst comes every 413 ticks (standard error 4), give or take 26.
- *It recovers.* Whatever the mixture starts as, the bursts settle to the same usual size. Single bursts vary
  by chance, some reaching little more than half of the cerium.
- *It needs the right supply.* With 16 pumps instead of 4 it sticks in one state. With 1 the bursts fade.
- *A closed beaker runs down.* Without pumps it stops once the bromate is gone: after 1, 2 or 4 bursts with 5, 20 or 40 bromate per place.

**Against theory:** a separate simulation of the same rules, sharing no code with the engine, gives 411 (standard error 2). A calculation from
averages gives 455. It treats the particles in a place as independent, which they aren't once some have reacted in that tick. That
should matter less when reactions are slower, and it does: it is 11% too long at this speed, 4% at half of it and 2% at a quarter.

**Verdict:** nothing to cite from the 2009 program. The mathematics written beside it, that such counts are binomial and
peak at p·t, is right. A corrected harmonic version agreed with it, and is last in commit `3b479e2`.

**Left out:** the carbon chemistry; that each burst step really changes two cerium, not one; and how much bromide each reset
gives, which varies in reality.

```bash
uv run spc sweep programs/bz.json --plot
uv run spc run programs/bz.json --set pumps=0 --set bromate=4000 --ticks 4000
```

### Waves

When the real reaction isn't stirred, it makes waves. So does `programs/bz_waves.json`, on a sheet of 60 by 60 hexagons. The steps are the same,
but each burst changes two cerium, as it really does. That returns more bromide, so the mixture rests until something sets it off.
- *A round wave spreads from the trigger.* Its radius after 100 ticks is 18 to 19 places in each of six directions, averaged over 10 runs.
- *The middle goes dark again* while the front is still lit, as the start of a ring.
- *It never turns back.* No part of the sheet lit up twice in 240 ticks, even where two waves met. Ordinary waves would pass through each other.
- *Some start by chance.* An untriggered sheet usually stays dark for a while, but a wave can start on its own, as in a real dish. One had by tick 76
  in 10 of 54 sheets.

**Against theory:** the speed should go with the square root of how fast particles move. Speeds are in places per tick, with standard errors:

| Movement per 1,000 | Engine | Separate simulation |
|---|---:|---:|
| 160 | 0.141 (0.004) | 0.143 (0.002) |
| 80 | 0.107 (0.006) | 0.109 (0.002) |
| Ratio (theory: 0.71) | 0.76 | 0.77 |

**Enzymes must be plentiful here.** With a third as many, each always working, some places had no brake for a while. Waves then
started by themselves, and their speed no longer depended on movement. The real reaction has no enzymes, so that was false.
Ratios are still slightly high, probably for the same reason: with even more enzymes, the separate simulation gives 0.69.

**Not done:** spirals, which form when a wave is broken. They would need a larger sheet, as a wave is about as wide as this one.

```bash
uv run spc run programs/bz_waves.json
uv run python spikes/bz_waves_map.py
```

## A protein clock

New since 2009. Cyanobacteria tell the time of day with three proteins, KaiA, KaiB and KaiC, which keep time even in a test tube.
`programs/kai.json` has 1,000 KaiC. Each gains and loses phosphate at two sites in a fixed order. KaiA drives this forwards. Late in the cycle
KaiB traps KaiA on KaiC, which holds back those behind until the rest have finished, so they start again together.

**The rates are published, not fitted here.** They come from [Rust and others, 2007](https://pubmed.ncbi.nlm.nih.gov/17916691/), who fitted them to
experiments, as reprinted in [Table S1 of a 2025 paper](https://arxiv.org/abs/2507.20750). Solving their equations gives about the periods that paper reports:

| Hours in a cycle | Reported | Their equations | Equations for this program |
|---|---:|---:|---:|
| As they are | 21 | 20.7 | 24.2 |
| First two steps at 0.56 of their speed | 30 | 30.4 | stops |
| First two steps at 1.5 times | 17 | 17.8 | 21.3 |
| KaiA has half its effect at 0.35 µM, not 0.43 | 24 | 23.9 | 27.0 |
| At 0.60 µM | 18 | 18.1 | 21.5 |

**Energy adds up.** Mass and energy are both conserved in every reaction. Each site is a spring, wound when it has a phosphate, and so is KaiC's own ATP.
- Adding a phosphate moves a unit from ATP to the site. Taking it off puts the unit back on ADP, which
  [real KaiC is reported to do](https://www.osti.gov/scitech/biblio/1038276-dephosphorylation-core-clock-protein-kaic-cyanobacterial-kaiabc-circadian-oscillator-proceeds-via-atp-synthase-mechanism). Neither costs anything.
- KaiC also burns ATP, which is lost as heat. KaiA then makes it swap the ADP for ATP from the water, and light rewinds what is spent.
- The published rates allow this. Without KaiA, they add no phosphate at all, so none is ever added for free.

**KaiA has no formula here.** Swapping and burning lead to the published formula for its effect, but with a delay, which is why the last column is longer. Also, two fitted
rates fall just below zero with much KaiA. No reaction can do that, so here they stop at zero.

**One choice was free:** the chance that a KaiC swaps when it meets KaiA, set at 0.5. It decides both the delay and the cost:

| Chance of swapping | 2 | 1 | 0.5 | 0.25 | 0.18 | 0.1 |
|---|---:|---:|---:|---:|---:|---:|
| Hours in a cycle | 22.3 | 23.0 | 24.2 | 26.1 | 27.4 | stops |
| ATP burned by a KaiC in a day | 43 | 22 | 11 | 5.6 | 4.2 | 2.5 |

(A chance of 2 stands for meeting twice as often.) So this clock can't be both quick and cheap, and below about 4 ATP a day it stops.

**It keeps time.** The engine gives 25.5 hours (standard error 0.2), and single cycles vary by 3. KaiC burns 10.9 ATP a day. A simulation of the rules that shares no code with
the engine gives 25.7 (0.3) and 10.9. *Being near 24 is luck, not evidence:* the free choice moves it, and about 1 hour comes from the length of a tick, as a protein that has
reacted sits out the rest of its tick.

**It needs the right amounts,** as the equations say. Swings are in the share of KaiC with any phosphate:

| KaiA, µM (with 3.4 KaiC, 3.5 KaiB) | Equations: swing | Hours | ATP a day | Engine: swing | Hours | ATP a day |
|---:|---:|---:|---:|---:|---:|---:|
| 0.6 | stops | | 4.6 | 0.10 | 21 | 4.7 |
| 0.8 | stops | | 6.0 | 0.14 | 19 | 6.3 |
| 1.0 | 0.21 | 17.6 | 7.5 | 0.20 | 21.2 | 7.9 |
| 1.3 (as in the program) | 0.34 | 24.2 | 11.1 | 0.30 | 25.7 | 10.6 |
| 1.5 | 0.36 | 33.1 | 15.1 | 0.28 | 36 | 15.4 |
| 1.8 | stops | | 28.0 | 0.03 | | 26.7 |
| 2.6 | stops | | 34.1 | 0.03 | | 32.3 |

- *With too much KaiA* it can't all be trapped, so nearly every KaiC keeps its phosphate. The same happens with little KaiB (0.5 µM) or none.
- *With too little* the equations swing a few times and settle. Here chance keeps setting them off again, so there is an irregular wobble.

**It runs down in the dark.** With 30 ATP for each KaiC and no light, it swings once more and then fades. The share with a phosphate follows the equations:

| Hours | 6 | 18 | 24 | 30 | 42 | 54 | 66 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Engine (standard error 0.003 to 0.010) | 0.60 | 0.47 | 0.42 | 0.46 | 0.41 | 0.36 | 0.31 |
| Equations | 0.60 | 0.44 | 0.41 | 0.46 | 0.42 | 0.37 | 0.31 |

**Where it falls short of the real clock:**
- *It wastes ATP.* Measured totals, as quoted in [a 2016 model](https://arxiv.org/abs/1612.02715), are 15.8 ATP a day for each KaiC with KaiA and KaiB, 18.1 with KaiA alone, and 14.5 with neither. Here they are 11, 29 and
  almost none. Real KaiC has a second part that burns ATP all the time, which isn't modelled, so what is left for this part is even less than the totals.
- *It is too sensitive to ATP.* The equations stop when under about 80% of the ATP and ADP in the water is ATP, and the period shortens on the way, from 24.2 hours to 22.5 at 85%.
  [The real clock](https://rustlab.uchicago.edu/pdfs/phong2012.pdf) is reported to keep its period and keep going.
- Both suggest that KaiA does more than swap ATP, or that the second part of KaiC matters. That swapping is all of KaiA's effect is my reading, not a published claim.
- *Rings of six KaiC* are left out. Here each acts on any neighbour in its place, and they don't stay together.
- *Not compared:* which amounts work in a test tube, as I couldn't read the papers that measured it.

```bash
uv run spc run programs/kai.json
uv run spc run programs/kai.json --set light=0 --set atp=30000
uv run python spikes/kai_clock.py
```

## How far to trust the 2009 numbers

Java wasn't available, so the original was never run again. Its faults were found by reading the code and by imitating
it on the new engine. The imitation matched the saved Fibonacci run at every checkpoint from tick 5 to 1,000, and the saved
reaction counts to within 6%. Without the faults, it was far from the saved Fibonacci run.
Having served its purpose, the imitation was deleted; it is in git history at `ebd8164`, as `tests/java2009.py`.
