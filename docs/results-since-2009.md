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
KaiC binds KaiB and then traps KaiA, which holds back those behind until the rest have finished, so they start again together.

**It swings, but too slowly.** A cycle takes 35 hours, where the real clock takes about 24, and nothing was adjusted to hide that.

| | Equations | Engine (standard error) | Rules alone, with no engine code |
|---|---:|---:|---:|
| Hours in a cycle | 34.2 | 35.0 (0.6) | 35.1 (0.6) |
| ATP burned by a KaiC in a day | 14.2 | 14.1 (0.1) | 13.9 (0.1) |

**The rates are published, not fitted here.** They come from [Rust and others, 2007](https://pubmed.ncbi.nlm.nih.gov/17916691/), who fitted them to
experiments, as reprinted in [Table S1 of a 2025 paper](https://arxiv.org/abs/2507.20750). Solving their equations gives 20.7 hours, where that paper reports 21. It also gives about the
other periods they report: 30 when the first two steps go at 0.56 of their speed, 17 at 1.5 times, and 24 or 18 when KaiA has half its effect at 0.35 or 0.60 µM, not 0.43.

**KaiC has two parts that burn ATP.**
- *The first* gives its phosphate to the sites. KaiA makes it swap ADP for ATP from the water, which leads to the published formula for KaiA's effect, but with a delay.
- *The second*, called CI, burns about 10 ATP a day whatever else happens. KaiB can bind only just after it has, as [Phong and others, 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3549141/) found.
  KaiB binds once the second site has a phosphate, and keeps CI from burning more until it lets go.

**Energy adds up.** Mass and energy are conserved in every reaction. Each site is a spring, wound when it has a phosphate, and so is the ATP in each part. Adding a phosphate moves a unit from ATP to the site.
Taking it off puts the unit back on ADP, which [real KaiC is reported to do](https://www.osti.gov/scitech/biblio/1038276-dephosphorylation-core-clock-protein-kaic-cyanobacterial-kaiabc-circadian-oscillator-proceeds-via-atp-synthase-mechanism). Neither costs anything. Burned ATP is lost as heat, and light rewinds it.

**What the second part changed.** Before it was added, KaiB bound at once.

| | Without it | With it | Real clock |
|---|---|---|---|
| If the second part can't burn ATP | (keeps time) | stops, with most KaiC phosphorylated | the same |
| ATP a day with KaiA and KaiB | 11 | 14 | 15.8 |
| With KaiA alone | 29 | 26 | 18.1 |
| With KaiB alone | almost none | 10 | 8.9 |
| With neither | almost none | 10 | 14.5 |
| Hours in a cycle | 25.5 | 35.0 | about 24 |
| Stops when ATP in the water falls below | 80 to 85% | 80 to 85% | still going at the lowest tested |

The measured totals are from [Terauchi and others, 2007](https://doi.org/10.1073/pnas.0706292104), as quoted in [a 2016 model](https://arxiv.org/abs/1612.02715). The chance of swapping also changed, from 0.5 to 0.25, as explained below.
- *The cost is better.* It is near the measured total when the clock runs, and no longer almost nothing without KaiA. With KaiA alone it is still too high.
- *The period is worse.* Waiting for the second part adds a delay. The 2007 rates were fitted without one, so they may make up for it already. The 2013 paper uses the same rates,
  with KaiB binding more slowly still, and its own cycle takes 26.9 hours. See [below](#what-the-2013-model-adds).

**Why it is too sensitive to ATP.** The second part alone doesn't fix this. Solving the published formula in four ways shows why. Hours in a cycle:

| Share of ATP in the water | 1 | 0.9 | 0.8 | 0.7 | 0.6 |
|---|---:|---:|---:|---:|---:|
| No second part, ADP weakens all of KaiA's effect | 21.4 | 19.6 | 18.3 | stops | stops |
| No second part, ADP slows only adding phosphate | 21.4 | 21.4 | 21.9 | stops | stops |
| Second part, ADP weakens all of KaiA's effect | 29.4 | 25.7 | 23.2 | 22.8 | stops |
| Second part, ADP slows only adding phosphate | 29.4 | 29.3 | 29.8 | 31.1 | stops |

- *The second part* lets the clock survive with less ATP. *ADP slowing only the adding* keeps the period steady. The real clock needs both.
- The 2013 paper measured that ADP slows adding phosphate, but leaves its removal alone. In this program ADP also speeds up removal, because swapping ATP is all that KaiA does. So **that is wrong**, and KaiA must do
  something more to KaiC. KaiA is [reported to cause the swap](https://doi.org/10.1073/pnas.1319353111), but that this is all of its effect was my reading, not a published claim.
- None of the four lasts to 50% ATP, as the 2013 model does. That is because in it each KaiC traps more KaiA.

**Two choices were free.**

| Chance of swapping on meeting KaiA | 1 | 0.5 | 0.25 | 0.15 | 0.1 |
|---|---:|---:|---:|---:|---:|
| Hours in a cycle | 31.0 | 32.3 | 34.2 | 36.2 | 38.5 |
| ATP burned by a KaiC in a day | 34 | 21 | 14 | 11 | 10 |

- *The chance of swapping* was 0.5. With the second part, that would burn more than the measured 15.8, so it is now 0.25, although the period would have looked better left alone.
- *How soon the second part takes new ATP,* set at 5 an hour. It is only known to be quick. From 2 to 10 an hour, the period goes from 31 to 37 hours.

**It needs the right amounts.** Swings are in the share of KaiC with any phosphate:

| KaiA, µM (with 3.4 KaiC, 3.5 KaiB) | Equations: swing | Hours | ATP a day | Engine: swing | Hours | ATP a day |
|---:|---:|---:|---:|---:|---:|---:|
| 0.8 | 0.27 | 22.7 | 12.0 | 0.20 | 26 | 11.6 |
| 1.0 | 0.33 | 26.1 | 12.4 | 0.28 | 26 | 12.2 |
| 1.3 (as in the program) | 0.37 | 34.2 | 14.2 | 0.32 | 34 | 14.1 |
| 1.5 | stops | | 17.0 | 0.16 | 31 | 16.5 |
| 1.8 | stops | | 21.6 | 0.03 | | 20.7 |

- With too much KaiA it can't all be trapped, so nearly every KaiC keeps its phosphate. The same happens with little KaiB (0.5 µM).
- At 1.5 the equations settle, but chance keeps setting the engine off again, so it wobbles.

**It runs down in the dark.** With 30 ATP for each KaiC and no light, the share with a phosphate follows the equations:

| Hours | 6 | 12 | 18 | 24 | 30 | 42 | 54 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Engine (standard error 0.002 to 0.008) | 0.61 | 0.63 | 0.56 | 0.45 | 0.41 | 0.38 | 0.28 |
| Equations | 0.61 | 0.63 | 0.55 | 0.42 | 0.41 | 0.38 | 0.27 |

**Also left out:** rings of six KaiC. Here each acts on any neighbour in its place, and they don't stay together. Nor has this program been compared with the amounts that work in a test tube, though [the equations for rings](#rings-against-real-clocks) have.

### What the 2013 model adds

These are equations only. The program doesn't use them yet. The supplement of [Phong and others](https://pmc.ncbi.nlm.nih.gov/articles/PMC3549141/) gives their model in full. It differs from this program in three ways: KaiB binds at a measured 0.133 an hour, not about 0.4;
ADP slows only adding phosphate; and each KaiC at the last step traps 5 KaiA, not 2. They chose the 5 to make the model work, and say not to take it literally.

**Their model is reproduced, nearly.** A cycle takes 26.1 hours, and they say 26.9. A second solver also gives 26.1, so the numbers they print don't quite give their result. Scaled to 24 hours, the
cycle at 75% and 50% ATP takes 21.6 and 19.0, and they say 21.7 and 18.8. Here it stops between 45% and 40% ATP, where they say it still goes at 40%.

**A better KaiA.** Here KaiA switches a KaiC on, and it later switches off by itself. While on, it has the published rates, and ADP slows only the adding. Hours in a cycle, with the measured KaiB rate:

| Share of ATP in the water | 1 | 0.9 | 0.75 | 0.5 | 0.45 | 0.4 |
|---|---:|---:|---:|---:|---:|---:|
| Each KaiC traps 8 KaiA | 29.9 | 29.1 | 27.8 | 25.1 | 24.5 | 23.9 |
| 5 | 31.1 | 30.6 | 29.7 | 28.3 | 28.3 | stops |
| 4 | 32.5 | 32.1 | 31.6 | 32.1 | stops | stops |
| 3 | 37.1 | 37.3 | 38.3 | stops | stops | stops |
| 2 | stops | stops | stops | stops | stops | stops |

- *It cures the trouble with low ATP,* but only if each KaiC traps about 4 KaiA or more. At 4, the period stays within 3% down to half the ATP.
- *With 2, the measured KaiB rate stops the clock.* So this program runs only because its KaiB binds faster than that. [Later measurements](#rings-of-six) put the rate at about 0.28 an hour, so it is about 1.4 times too fast, not three.
- *But a whole ring of six KaiC holds at most 12 KaiA,* or [six pairs](https://pubmed.ncbi.nlm.nih.gov/28302852/), which is 2 for each KaiC.
- *Rings settle this,* as the next part shows.

```bash
uv run python spikes/kai_2013.py
```

### Rings of six

Also equations only. KaiC works in rings of six. Six KaiB bind a ring [at once](https://pmc.ncbi.nlm.nih.gov/articles/PMC6769508/), at a measured 0.28 an hour, and the ring then has room for 12 KaiA, so only 2 for each KaiC. The phosphate rates are still those of 2007, but for one step without KaiA (below),
ADP slows only adding phosphate, and KaiA has its published effect at once, with no delay.

**What is measured.** [Lin and others, 2014](https://pubmed.ncbi.nlm.nih.gov/25197081/), mixed different KaiC in the same rings. They found that a ring switches as a whole, between a shape that KaiA can act on and one that KaiB can bind. KaiC with only the last phosphate push it
towards KaiB, and those with only the first push it towards KaiA. The push is an energy, in units of kT. Here the four energies come only from their 15 measurements of binding and of KaiA's effect:

| Phosphate on KaiC | From the measurements (two thirds of the likely range) | As the paper chose them |
|---|---:|---:|
| Neither | 1.5 (1.1 to 2.4) | 1 |
| First only | 4.6 (3.4 to 5.4) | 3 |
| Both | -2.2 (-4.8 to -0.8) | -1 |
| Last only | -3.0 (-4.3 to -2.4) | -4 |

They chose theirs so that the clock takes about 24 hours over a wide range of KaiA. That the two agree this well supports the mechanism.

**How soon KaiB leaves is measured too.** [Simon and others, 2022](https://doi.org/10.2142/biophysico.bppb-v19.0008), found 0.086 an hour for KaiC with almost no phosphates, and 0.0056 for a mimic of both. By the energies above, rings of the first kind are nearly always in KaiA's shape, and of the second in KaiB's.
So KaiB leaves a ring at the first rate for the share of time that it is in KaiA's shape, and at the second for the rest. Nothing is fitted. KaiA can act on rings that hold KaiB.

**How soon KaiB joins has been measured in two ways, and they disagree.** Tests that pulled KaiB out of the tube gave 0.10 to 0.18 an hour, in [2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC3549141/) and 2014. Watching fluorescence in the tube gave 0.29 in [2018](https://doi.org/10.1038/s41598-018-27131-8) and 0.28 in [2026](https://doi.org/10.64898/2026.05.03.722537), in two laboratories.
I use 0.28, because nothing is then taken out or washed. I first used 0.133, and changed it because of the binding experiments, though I had by then seen that it also gives a better period. More KaiB doesn't make it faster: KaiC must first burn ATP and change shape. Adding that step to the equations hardly changed the clock, so it is left out.

**KaiC gains its second phosphate slowly without KaiA.** The rates of 2007 say that KaiC gains nothing without KaiA. The [2026 preprint](https://doi.org/10.64898/2026.05.03.722537) found that KaiC with the first phosphate gains the second at 0.118 an hour. Refitted here, its points and those of the 2013 paper both fit better with that step, but they disagree on its size.
The rate at KaiA's full effect is still that of 2007, and ADP slows the step like the others that add phosphate, which is assumed and [probably wrong](https://doi.org/10.15252/msb.20199355). I had seen what the step does to the clock before I checked those points. The preprint's other three rates without KaiA are at most 0.015, and are left out. That was a mistake: small as they are, [they matter](#rings-against-real-clocks) when there is little KaiA.

**So the period is a prediction: about 28 hours.** [Real clocks](#rings-against-real-clocks) take about 24. With 80 likely sets of energies:

| ATP in the water | KaiA, µM | Sets that run | Without the new step | Hours in a cycle (two thirds of those that run) | With the paper's energies |
|---:|---:|---:|---:|---:|---:|
| all | 0.5 | 98% | 39% | 28 (20 to 33) | 33.6 |
| all | 1.3 | 98% | 62% | 28 (20 to 33) | 34.3 |
| all | 2 | 98% | 62% | 27 (19 to 33) | 32.9 |
| all | 2.5 | 98% | 61% | 26 (18 to 33) | 31.8 |
| all | 3 | 95% | 55% | 26 (18 to 33) | 30.8 |
| 75% | 1.3 | 92% | 54% | 28 (19 to 33) | 33.8 |
| 60% | 1.3 | 82% | 42% | 30 (21 to 34) | 33.4 |
| 50% | 1.3 | 79% | 19% | 30 (22 to 35) | 33.2 |
| 25% | 1.3 | 6% | | 33 (31 to 38) | 35.3 |

- *Nearly every likely set now runs.* Without the step, over a third didn't.
- *It allows 24 hours but doesn't insist on it.* The middle moved from 26 to 28, further from real clocks.
- *The paper's energies now give 31 to 35 hours.* Their authors chose them to give 24 in equations without this step.
- *The period barely depends on KaiA,* from 0.5 to 3 µM. That was the trouble with single KaiC, whose period went from 23 to 34 hours between 0.8 and 1.3.
- *It copes better with a shortage of ATP.* Most sets run at 50%, and the middle slows by only about 2 hours. But few run at 25%, where the real clock goes on, and at the same speed.
- *One guess remains in the leaving rule:* KaiC with only one of its two phosphates wasn't measured, so the ring's shape decides.
- *Some points were read off graphs.*

### Rings against real clocks

**The rings fail this test in part.** The 2014 paper also ran the clock in test tubes with different amounts of KaiA, and its Fig. 4E adds periods from Nakajima and others (2010). None of that went into our prediction. With 80 likely sets of energies and 3.5 µM of KaiC, as they used:

| KaiA, µM | Hours, measured | Predicted (two thirds of those that run) | Sets that run | % with a phosphate, measured | Predicted middles |
|---:|---:|---:|---:|---:|---:|
| 0.5 | fades | 28 (20 to 33) | 98% | | 3 to 27 |
| 0.6 | 28.4 | 29 (20 to 33) | 98% | | 3 to 30 |
| 1 | 23.9 | 29 (20 to 33) | 98% | 16 to 44 | 4 to 42 |
| 1.2 | 23.1 | 28 (20 to 33) | 98% | | 5 to 46 |
| 2 | 25.8 | 27 (19 to 33) | 98% | 29 to 62 | 8 to 56 |
| 2.4 | 21.7 | 27 (18 to 33) | 98% | | 10 to 59 |
| 3 | 22.5 | 26 (18 to 33) | 95% | 31 to 65 | 12 to 62 |
| 3.6 | 23.3 | 26 (18 to 35) | 88% | | 16 to 64 |
| 4 | 23.3 | 25 (18 to 37) | 81% | 48 to 67 | 19 to 65 |
| 6 | fades | stops | 0% | | |

- *With much KaiA it now does what real clocks do.* Most sets run at 4 µM, and none at 6. Without the second phosphate's slow step, only 10% ran at 4.
- *With little KaiA it doesn't fade.* Nearly all sets run at 0.5 µM, where the real clock fades. This fault got worse with the step: 38% ran before. The main cause is known: if bare KaiC also gains phosphates without KaiA, at the preprint's 0.0114 and 0.0039 an hour, only 30% of sets run at 0.5 µM, and the waves are shallower. But only that preprint's points ask for those rates, so they aren't built in yet.
- *The period is a little long.* Our middles are 25 to 29 hours, and the eight measured periods average 24.0, inside the likely range. But that range is 13 to 19 hours wide, so this is a weak test. Both are longest with the least KaiA.
- *Its waves go too deep,* and with the step a little deeper. In the test tube, more phosphate always remains at the low point.
- *How soon KaiB joins matters.* At 0.133 an hour the clock takes 1 to 2 hours longer, and only 18% of sets run at 4 µM.

**The paper's own model does go on to 4 µM.** Its supplement prints the equations. Solved here, they give the periods on its graph to within 0.1 hour, and stop above 4 µM as they should. It differs from ours in two rules: KaiB leaves a ring at 0.03 an hour, whatever its shape, and KaiC gains nothing without KaiA.

**Its periods are not a prediction.** Its authors raised that rate from the 0.02 measured in 2013, "to allow for oscillations to have a correct periods of around 24h", and chose the energies for a steady period. By the rates measured in 2022, 0.03 is too slow for rings without phosphates and too fast for those with both.
It has our other fault too: it leaves 4, 5, 9 and 20% with a phosphate at 1, 2, 3 and 4 µM, where the test tube leaves 16, 29, 31 and 48%.

**What the changes did.** Our first rule, with KaiB joining at 0.133 an hour, was that KaiB leaves at once when no KaiC in the ring has the last phosphate, and that KaiA can't act on a ring with KaiB. That is over 100 times too fast.
- *With the measured rates of leaving, and KaiA's reach,* the clock ran with up to 3 µM of KaiA, not 2.4. The period and the depth hardly changed.
- *KaiA's reach still helps a little.* If it is kept off, 78% of sets run at 3 µM, not 92%. The 2014 authors rejected keeping KaiA off for another reason: KaiC with and without KaiB would then differ in their phosphates more than was seen.
- *If a ring trapped 24 KaiA, not 12,* 98% of sets would run at 6 µM, where the real clock fades. And 12 was measured.

**Rings out of step don't explain the depth.** If some rings were high while others were low, the average would never go very low. But the equations follow every kind of ring, so they already count rings that chance puts out of step. They also show why that matters little: rings share KaiA, and after one cycle a ring keeps only about 7% of its lead or lag.
So I tried what the equations leave out. How much of each real KaiC has isn't known, so these are trials. Each entry is the least and most % with a phosphate, then the sets that run:

| | 1 µM KaiA | 2 µM | 3 µM |
|---|---:|---:|---:|
| **Measured** | **16 to 44** | **29 to 62** | **31 to 65** |
| As it stands | 4 to 40 (98%) | 8 to 56 (98%) | 12 to 61 (92%) |
| Rings differ in speed for good, by 20% | 5 to 38 (98%) | 9 to 53 (98%) | 14 to 60 (92%) |
| By 30% | 5 to 35 (98%) | 10 to 50 (98%) | 15 to 58 (88%) |
| By 50% | 8 to 29 (90%) | 12 to 43 (88%) | 18 to 52 (78%) |
| Rings exchange KaiC, 0.2 times an hour | 3 to 41 (98%) | 6 to 56 (98%) | 11 to 63 (98%) |
| 10% of KaiC is stuck with a phosphate | 14 to 47 (98%) | 18 to 61 (98%) | 23 to 66 (88%) |
| 20% is stuck with a phosphate | 24 to 54 (98%) | 28 to 66 (95%) | 33 to 70 (78%) |
| 10% is stuck with, and 30% without | 14 to 38 (98%) | 18 to 45 (78%) | 23 to 41 (2%) |

- *Lasting differences help a little.* Even 50% isn't enough, and the high points are then too low. Real rings also [exchange KaiC](https://doi.org/10.1038/nsmb1312), which would even out such differences.
- *Exchange makes the waves deeper,* because it keeps rings alike.
- *Stuck KaiC would help,* but it would take between 10 and 20%, with high points too high. But real KaiC has too little of it. Left without KaiA, only about 3% kept a phosphate after 18 hours in the 2013 paper, and that paper's clock still goes down only to 33%. In the 2026 preprint 9% was left after 48 hours, and its clock goes down to about 33 to 35%. So stuck KaiC can be a small part of the answer at most.

```bash
uv run python spikes/kai_depth.py
```

**What is still missing** would have to make the waves shallower, and stop the clock when there is little KaiA.

**A trial that isn't built in mends most of this.** [Hong and others, 2020](https://doi.org/10.15252/msb.20199355), found that a little KaiA does nothing: about the first 0.2 µM, or 0.55 when only 25% of the ATP is left. With such a threshold, half of the preprint's slow rates, and no effect of ADP on steps without KaiA, 30% of sets run at 0.5 µM of KaiA, 82 to 98% at 1 to 4, none at 6, and 70% at 25% ATP.
The period is then 28 hours at 100, 50 and 25% ATP. The waves stay too deep. But a steeper threshold fits that paper's points better and stops most sets at 1 µM, so the equations wait until its shape is understood. **The clock is paused here;** the [research notes](research-notes.md#where-to-resume) say where to pick it up.

```bash
uv run python spikes/kai_periods.py
```

### An earlier try at rings

**It was wrong.** Before reading the 2014 paper I tried simple rules, such as "a ring binds KaiB once two of its KaiC have the last phosphate". Some gave 24 to 27 hours, but only if KaiC with the first phosphate didn't count against KaiB. The measurements say that they do.
With whole-number rules, that always stopped the clock. A gradual switch doesn't. `spikes/kai_rings.py` still has those rules, and KaiB joining at 0.133 an hour.

```bash
uv run python spikes/kai_switch.py
```

### Running it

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
