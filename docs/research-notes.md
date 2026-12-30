# Research notes

Working notes for whoever writes the full documentation later. They record what the results don't: where each outside number came from, how
well its source was checked, which choices were ours, and what was tried and dropped. Results are in [results-since-2009.md](results-since-2009.md), and designs in [PLAN.md](../PLAN.md).

**To keep them useful,** add to them in the same change as the feature:
1. *Each source*, with how much of it was read. Don't cite one for more than that.
2. *Each outside number*, with its table, figure or page, and where the code uses it.
3. *Each choice that no source settles*, and how much the result depends on it.
4. *Each approach that failed*, and why. *Each open question*, and what would answer it.

## Sources

Authors, titles and DOIs were checked against PubMed, arXiv or Crossref on 2026-12-30. "Read" says how far to trust what we say about a source:
**text** (the parts used were read in the paper), **abstract**, **search** (only a search engine's summary) or **no**.

### The KaiABC clock

| Key | Source | Read | Used for |
|---|---|---|---|
| Nakajima 2005 | Nakajima and others, "Reconstitution of circadian oscillation of cyanobacterial KaiC phosphorylation in vitro", *Science* 308, 414-415. [doi](https://doi.org/10.1126/science.1108451) | no | The first clock in a test tube. Cite for that, after reading |
| Rust 2007 | Rust, Markson, Lane, Fisher, O'Shea, "Ordered phosphorylation governs oscillation of a three-protein circadian clock", *Science* 318, 809-812. [doi](https://doi.org/10.1126/science.1148596), PMC2427396 | abstract | The order of the phosphates, and all the phosphate rates, which we took from reprints |
| Terauchi 2007 | Terauchi and others, "ATPase activity of KaiC determines the basic timing for circadian clock of cyanobacteria", *PNAS* 104, 16377-16381. [doi](https://doi.org/10.1073/pnas.0706292104), PMC2042214 | abstract | ATP burned in a day. The abstract gives 15; the rest came from Paijmans 2017a |
| van Zon 2007 | van Zon, Lubensky, Altena, ten Wolde, "An allosteric model of circadian KaiC phosphorylation", *PNAS* 104, 7420-7425. [doi](https://doi.org/10.1073/pnas.0608665104), PMC1863508 | search | Background: an early model where rings change shape |
| Rust 2011 | Rust, Golden, O'Shea, "Light-driven changes in energy metabolism directly entrain the cyanobacterial circadian oscillator", *Science* 331, 220-223. [doi](https://doi.org/10.1126/science.1197243), PMC3309039 | abstract | ADP slows adding phosphate; darkness shifts the clock |
| Egli 2012 | Egli, Mori, Pattanayek, Xu, Qin, Johnson, "Dephosphorylation of the core clock protein KaiC … proceeds via an ATP synthase mechanism", *Biochemistry* 51, 1547-1558. [doi](https://doi.org/10.1021/bi201525n), PMC3293397 | abstract | Taking a phosphate off makes ATP again |
| Phong 2013 | Phong, Markson, Wilhoite, Rust, "Robust and tunable circadian rhythms from differentially sensitive catalytic domains", *PNAS* 110, 1124-1129. [doi](https://doi.org/10.1073/pnas.1212113110), PMC3549141 | text, and its supplement | KaiB's rate, CI, the effect of ADP, "Model A" |
| Nishiwaki-Ohkawa 2014 | Nishiwaki-Ohkawa, Kitayama, Ochiai, Kondo, "Exchange of ADP with ATP in the CII ATPase domain promotes autophosphorylation of cyanobacterial clock protein KaiC", *PNAS* 111, 4455-4460. [doi](https://doi.org/10.1073/pnas.1319353111), PMC3970490 | abstract | KaiA helps KaiC swap ADP for ATP |
| Byrne 2014 | Byrne, "Computational modeling of protein interactions and phosphoform kinetics in the KaiABC cyanobacterial circadian clock". [arXiv:1405.3586](https://arxiv.org/abs/1405.3586), a preprint | text | Rules by counting, in `kai_rings.py` |
| Lin 2014 | Lin, Chew, Chockanathan, Rust, "Mixtures of opposing phosphorylations within hexamers precisely time feedback in the cyanobacterial circadian clock", *PNAS* 111, E3937-E3945. [doi](https://doi.org/10.1073/pnas.1408692111), PMC4169968 | text, **not its supplement** | How a ring switches shape |
| Paijmans 2017a | Paijmans, Lubensky, ten Wolde, "A thermodynamically consistent model of the post-translational Kai circadian clock", *PLoS Comput. Biol.* [doi](https://doi.org/10.1371/journal.pcbi.1005415), [arXiv:1612.02715](https://arxiv.org/abs/1612.02715) | text, in part (the 2016 arXiv version) | Table of ATP burned, model against Terauchi 2007 |
| Paijmans 2017b | The same authors, "Period robustness and entrainability of the Kai system to changing nucleotide concentrations", *Biophys. J.* 113, 157-173. [doi](https://doi.org/10.1016/j.bpj.2017.05.048), [arXiv:1612.08305](https://arxiv.org/abs/1612.08305) | text, in part | Background: why ATP doesn't change the period |
| Snijder 2017 | Snijder and others, "Structures of the cyanobacterial circadian oscillator frozen in a fully assembled state", *Science* 355, 1181-1184. [doi](https://doi.org/10.1126/science.aag3218) | abstract; the numbers from search | A ring holds six KaiB and 12 KaiA |
| Murakami 2019 | Murakami and others, "Cooperative binding of KaiB to the KaiC hexamer ensures accurate circadian clock oscillation in cyanobacteria", *Int. J. Mol. Sci.* 20, 4550. [doi](https://doi.org/10.3390/ijms20184550), PMC6769508 | search | Six KaiB bind at once |
| Chavan 2021 | Chavan and others, "Reconstitution of an intact clock reveals mechanisms of circadian timekeeping", *Science* 374, eabd4453. [doi](https://doi.org/10.1126/science.abd4453), PMC8686788 | no | May say which amounts of each protein work |
| Lee 2026 | Lee, Hyeon, "Physical constraints on the rhythmicity of the biological clock", *Phys. Rev. Research* 8, 023033. [doi](https://doi.org/10.1103/9byx-f411), [arXiv:2507.20750](https://arxiv.org/abs/2507.20750) (2025) | text, in part | Reprints the 2007 rates (Table S1), and gives periods to check against (Fig. S4) |

### Everything else

| Subject | Source | Read | Used for |
|---|---|---|---|
| BZ reaction | Field, Kőrös, Noyes, "Oscillations in chemical systems. II", *J. Am. Chem. Soc.* 94, 8649-8664 (1972). [doi](https://doi.org/10.1021/ja00780a001) | no | The accepted explanation. **Cite this for the steps in `bz.spc`, once checked** |
| BZ reaction | Field, Noyes, "Oscillations in chemical systems. IV", *J. Chem. Phys.* 60, 1877-1884 (1974). [doi](https://doi.org/10.1063/1.1681288) | no | The simplified version, the Oregonator |
| BZ reaction | [Wikipedia, "Oregonator"](https://en.wikipedia.org/wiki/Oregonator) | search | What we actually used for the steps |
| Predation | Lotka, "Undamped oscillations derived from the law of mass action", *J. Am. Chem. Soc.* 42, 1595-1599 (1920). [doi](https://doi.org/10.1021/ja01453a010) | no | The reactions in `predation.spc`, written from general knowledge |
| Reaction rates | Johnson, Goody, "The original Michaelis constant: translation of the 1913 Michaelis-Menten paper", *Biochemistry* 50, 8264-8269 (2011). [doi](https://doi.org/10.1021/bi201284u) | no | The equation, from general knowledge |
| Random simulation | Gillespie, "Exact stochastic simulation of coupled chemical reactions", *J. Phys. Chem.* 81, 2340-2361 (1977). [doi](https://doi.org/10.1021/j100540a008) | no | For comparison: our engine works in ticks, not Gillespie's way |
| Space | Miyauchi and others, "pSpatiocyte", 2016. [arXiv:1605.03726](https://arxiv.org/abs/1605.03726) | search | Another simulator with 12 close-packed neighbours |
| Space | Iber, Vetter, "3D organisation of cells in pseudostratified epithelia", *Front. Phys.* 10, 898160 (2022). [doi](https://doi.org/10.3389/fphy.2022.898160) | abstract, **which doesn't mention six neighbours**; that came from search | Cells in sheets average about six neighbours |

The original project's own sources are in `reference/documentation/dissertation/references.bib` (not in git). They haven't been checked.

**Copies.** The user's PDFs of Phong 2013, its supplement and Lin 2014 are in `reference/external-papers/`. Keep them out of git: they are copyrighted, and downloads can be stamped with
the reader's address. PubMed Central and pnas.org refuse automated reading, so ask for a copy.

## The KaiABC clock

### Where the numbers come from

| Number | Source | Used in |
|---|---|---|
| Eight phosphate rates, and 0.43 µM of KaiA for half its effect | Rust 2007, from Table S1 of Lee 2026. Phong 2013's Table S5 has the same numbers, rounded | `RATES`, `HALF` in `kai_clock.py`; `kai.json` |
| 3.4 µM KaiC, 1.3 µM KaiA | Phong 2013, Table S5; Lee 2026, section IV | `KAIC`, `KAIA` |
| Each KaiC with only s traps 2 KaiA | Lee 2026, equation 2, as in Rust 2007's model | `kai.spc`, two joined KaiA |
| KaiB joins at 0.133 an hour | Phong 2013, Table S5. Table S3 has the measurements: 0.12 to 0.14 for 0.5 to 4 times the KaiB | `BINDING` in `kai_2013.py` |
| KaiB leaves KaiC at 0 to 0.02 an hour | Phong 2013, Table S3 | Not used. It fits "KaiB leaves slowly until s is gone" |
| Trapping 5 and 0.1 KaiA | Phong 2013, Table S5. The supplement says not to take them literally | `MANY`, `FEW` |
| ADP and ATP hold equally well (K = 1) | Phong 2013, Table S5. The main text measures 0.96 ± 0.18 (Fig. 3) | All models: adding slows in proportion to ATP's share |
| ADP slows adding, not removal | Phong 2013, first page of results, citing Rust 2011 | `ADDING` |
| 23.1, 22.7, 22.4 and 23.2 hours at 100, 75, 50 and 25% ATP | Phong 2013, Table S4: **the measured clock** | "Still going at the lowest tested" |
| 14.5, 18.1, 8.9 and 15.8 ATP a day: KaiC alone, with KaiA, with KaiB, with both | Terauchi 2007, as given in the ATP table of Paijmans 2017a (its reference 26) | Comparison only |
| CI burns about 10 ATP a day | Phong 2013, main text, just after its Fig. 3 results, which also gives about 15 for whole KaiC | `CI` |
| KaiA needed for half its effect: 0.45, 0.58, 1.9 and 1.07 µM, for four mixtures | Lin 2014, Fig. 2 A to D. Errors +0.06/-0.03, +0.25/-0.18, +1.2/-0.7, ±0.21 | `MIXES` in `kai_switch.py` |
| KaiB held by rings with 0 to 100% s-only mimics | Lin 2014, Fig. 1F, **read from the graph by eye** | `SHARES`, `BOUND`, `ERRORS` |
| Limits for rings of one kind | Lin 2014, Fig. 1A, by eye. The limits are ours | `SAME`, `AT_MOST`, `LOOSELY` |
| The paper's own energies: 1, 3, -1, -4 kT | Lin 2014, the middles in Fig. 5A, by eye. Chosen by the authors to give 22 to 29 hours at 1.5 µM KaiA, and within 10% over the KaiA range | `PUBLISHED`, comparison only |

Lin 2014 also gives checks we haven't built in: rings of mixed mimics switch with a Hill coefficient of about 3.3, against 1.2 for separate rings.

### Choices that were ours

- *How often KaiC swaps its ATP on meeting KaiA* (0.25) and *how soon CI takes new ATP* (5 an hour). Both change the period; the tables are in the results.
- *All of KaiA's effect is swapping ATP,* in the program. Nishiwaki-Ohkawa 2014 supports that KaiA causes the swap. It doesn't support that this is all KaiA does, and Phong 2013 speaks
  against it: ADP would then speed up removal too.
- *A ring lets KaiB go when no KaiC in it has s.* From Phong 2013's model of single KaiC, and Byrne 2014's rings. If quick release replaces it, the clock stops, so it matters.
- *KaiA and KaiB compete for the ring's shape,* as Lin 2014 describes. The equations are ours, written from the article.
- *Averages for the lopsided errors* of Lin 2014. Using the upper errors instead gave 28.6 hours, not 27.7, and 71% of sets running, not 64%. With 120 sets, that is about what chance would do.

### What failed, and why

| Tried | Outcome |
|---|---|
| KaiB binding at once, with no CI (`29487df`) | 25.5 hours, close to 24 for the wrong reason: one delay was missing |
| KaiA only swapping ATP | Too sensitive to ATP, for the reason above |
| Trapping 2 KaiA for each single KaiC at KaiB's measured rate | Stops. It takes about 4, and a ring has room for only 2 each |
| Rings that bind KaiB after a whole number of KaiC have s | 24 to 27 hours, but only by ignoring that t counts against, which Lin 2014 measured |
| A ring that lets go of KaiB whenever its shape favours KaiA, at 1 an hour | Stops: rings let go too early |
| Taking Lin 2014's energies as they are | Circular, as they were chosen to give the period. Used only for comparison |

**A period near 24 hours is not evidence by itself.** Several wrong versions gave one.

### Open questions

- *Why does Phong 2013's Model A take 26.1 hours here, not 26.9?* Two solvers agree on 26.1.
- *What keeps the real clock going at 25% ATP?* Most of our likely sets have stopped by 60%, Model A stops between 45% and 40% here, and Paijmans 2017a's model, which runs at 50%, doesn't at 25%.
- *Are our ring equations the same as Lin 2014's?* With their energies ours give 24 to 28.5 hours over 0.5 to 2.5 µM, as theirs should, but only their supplement can settle it. The article is free at PMC4169968, which should link to it.
- *Which amounts of KaiA and KaiB work in a test tube?* Lin 2014's Fig. 4E plots measured periods against KaiA: its own, and those of Nakajima, Ito and Kondo (2010). Our predictions haven't been compared with it. **This is the best next test, as it needs no new source.**
- *Do rings swap KaiC with each other?* Byrne 2014 says so, and that it helps them keep in step. Our ring equations leave it out.

## Other features

| Feature | Rests on | Still to find before documenting it |
|---|---|---|
| Rates by volume, `hold` and `release` | Our own derivations, checked against exact calculations (`tests/exact.py`) | Read a source for Michaelis-Menten and for its limits |
| Mass and energy springs | The user's design: energy as springs of fixed mass. Proteins storing energy by shape is general knowledge here | A source for energy held in a protein's shape |
| Cost of computing (NAND) | Derived (`spikes/nand_energy_cost.py`) | Landauer and Bennett are the usual sources on the least energy computing needs. Neither has been read |
| Hexagons and close-packed layers | Our measurements of roundness, from scripts that weren't kept. The numbers are in PLAN.md, Phase 5 | Rerun if quoted; read Iber 2022 and pSpatiocyte properly |
| Movement and reaction rates in space | Derived, and checked in the engine (`spikes/place_size.py`) | A source for how often diffusing particles meet, on a sheet and in a volume |
| Membranes and channels | Derived. The biology is general knowledge | A textbook source |
| Predation | Lotka's reactions. The amounts were chosen to give cycles; their length and averages were then derived | Read Lotka 1920 |
| BZ pulses | The five steps of the simplified explanation. Amounts were chosen to give pulses, and **are not real rates**, so ticks don't stand for seconds | Read Field 1972 and 1974, and check each step |
| BZ waves | Speed goes with the square root of movement: general knowledge | A source for wave speed, and for what sets the rest between waves |
| Engines | Two, compared with exact chances (`tests/test_agreement.py`) | Nothing outside |

## Finding older work

Programs that were replaced are still in git: the 2009 emulation (last in `ebd8164`), the harmonic oscillator (`3b479e2`), the square grid (`e55f1d7`) and the clock
without CI (`29487df`). `git log --stat` shows which commit brought each script in `spikes/`. The scripts print the tables in the results, except where the notes say a script wasn't kept.
