# Old and corrected results

What each program showed in 2009, what the corrected version shows, and what can still be relied on. The 2009 numbers
come from the saved output in `reference/`, usually a single run. The new ones come from the commands shown, and
predictions follow from the rules, with nothing fitted. [changes-since-2009.md](changes-since-2009.md) lists what
changed in the language and the simulator.

| Program | Does the 2009 result stand? |
|---|---|
| [NAND](#nand) | **Yes.** It settles at 0.618 ones |
| [NAND chain](#nand-chain) | **Partly.** The stages run in order, but not by the published equations |
| [NAND with a cofactor](#nand-with-a-cofactor) | **Partly.** More cofactor speeds it up, but too much never slows it |
| [Reaction rates](#reaction-rates) | **No.** Don't cite the figure or its constants |
| [Fibonacci](#fibonacci) | **No.** It never settled on its answer |
| [Travelling salesman](#travelling-salesman) | **Mostly.** It found the shortest path; some leftovers were never there |
| [Predation](#predation) | **No.** Both species died out, though the counts say 7 of each survived |
| [Oscillator](#oscillator) | **No result to compare.** Its force wasn't harmonic |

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

**2009:** wires at stage 0 become wires at stage 1, then stage 2. The dissertation says this matches a first-order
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
The published curve, 0.618 - 0.118·e^(-kt), is a good approximation but not the exact solution, and its k came out
about 3% low. The published rates can't be traced to any archived version of the program.

```bash
uv run spc sweep programs/nand_cofactor.json --ticks 60 --vary cofactor=0,100,250,500,1000,2000,4000,8000 --plot
```

## Reaction rates

**2009:** 1,000 enzymes met different amounts of substrate for 11 ticks. The published curve resembles
Michaelis-Menten, with a top speed of 318 per second and a constant of 4,111. The dissertation doubted those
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
by tick 10. By tick 36 nothing else was left: no unfinished paths, and only shortest trips.

**Verdict:** the answer was right. The 12 unfinished paths almost certainly weren't there: their counts stopped changing
at tick 2670, though plenty of enzymes were left to extend them. The 9 longer paths may be the same. The two
lengths, 1,458 and 2,013, answer different questions and shouldn't be compared.

```bash
uv run spc sweep programs/tsp.json --runs 60 --plot
```

## Predation

**2009:** the saved 20,000-tick run ends with 200 grass, 7 sheep and 7 wolves, unchanged from tick 1832. It looks like a steady
balance, but **both species had died out.** The log lists every birth and death, and they add up to no sheep at tick 434 and no
wolves at tick 1832, the very ticks at which each count stuck at 7.

**Now:** wolves and sheep live together. In 20 runs of 1,200 ticks neither died out. The sheep boom first, then the wolves
increase over about 500 ticks, and both level off. The fewest seen were 58 sheep and 21 wolves, and after tick 600 never under 139
wolves. By the end wolves outnumber sheep, about 210 to 130, which is not like nature.

**Verdict:** the 2009 run shows a collapse, not a balance. Four things changed:
- *Plenty of enzymes.* With 10 of each, only a fixed number of animals can act per tick, however many there are. Now
  each animal has a steady chance of eating or ageing.
- *Less hunting.* At the 2009 chance of 25%, the corrected program lost every wolf within 300 ticks in 20 of 20
  runs, before energy was conserved. It now uses 10%.
- *Energy must come from somewhere.* In 2009 grass grew from nothing, and a wolf gained 20 units whatever its sheep held.
  Now light feeds the grass, and a wolf gets what the sheep had. A lamb is born with 30 units, not 4, because
  tiny lambs made poor meals and the wolves starved.
- *An animal with no energy can only die.* In 2009 it could also go on living, still at zero.

These settings were chosen so that both survive. That they can is a result; that they do is not a prediction.

```bash
uv run spc sweep programs/predation.json --ticks 1200 --plot
```

## Oscillator

**2009:** no saved run was found. The force grew with the square of the displacement, so the time for one swing would
depend on its size, which a harmonic oscillator's doesn't.

**Now:** the force is proportional to the displacement. A hundred oscillators each keep their own time, stepping in about
48% of ticks (predicted 0.4784, measured 0.4782). They drift apart, so their average fades though none of them does.
After 1,500 ticks the average swing is 0.931 of its first size; theory says 0.928.

**Verdict:** nothing to cite from the program. The mathematics written beside it, that such counts are binomial and
peak at p·t, is right, and the new runs agree.

```bash
uv run spc sweep programs/oscillator.json --plot
```

## How far to trust the 2009 numbers

Java wasn't available, so the original was never run again. Its faults were found by reading the code and by imitating
it on the new engine. The imitation matched the saved Fibonacci run at every checkpoint from tick 5 to 1,000, and the saved
reaction counts to within 6%. Without the faults, it was far from the saved Fibonacci run.
Having served its purpose, the imitation was deleted; it is in git history at `ebd8164`, as `tests/java2009.py`.
