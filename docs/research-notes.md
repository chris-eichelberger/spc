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
| Nakajima 2010 | Nakajima, Ito, Kondo, "In vitro regulation of circadian phosphorylation rhythm of cyanobacterial clock protein KaiC by KaiA and KaiB", *FEBS Lett.* 584, 898-902. [doi](https://doi.org/10.1016/j.febslet.2010.01.016) | no; its periods are from Lin 2014, Fig. 4E | Periods with different amounts of KaiA |
| Rust 2011 | Rust, Golden, O'Shea, "Light-driven changes in energy metabolism directly entrain the cyanobacterial circadian oscillator", *Science* 331, 220-223. [doi](https://doi.org/10.1126/science.1197243), PMC3309039 | abstract | ADP slows adding phosphate; darkness shifts the clock |
| Egli 2012 | Egli, Mori, Pattanayek, Xu, Qin, Johnson, "Dephosphorylation of the core clock protein KaiC … proceeds via an ATP synthase mechanism", *Biochemistry* 51, 1547-1558. [doi](https://doi.org/10.1021/bi201525n), PMC3293397 | abstract | Taking a phosphate off makes ATP again |
| Phong 2013 | Phong, Markson, Wilhoite, Rust, "Robust and tunable circadian rhythms from differentially sensitive catalytic domains", *PNAS* 110, 1124-1129. [doi](https://doi.org/10.1073/pnas.1212113110), PMC3549141 | text, and its supplement | KaiB's rate, CI, the effect of ADP, "Model A" |
| Nishiwaki-Ohkawa 2014 | Nishiwaki-Ohkawa, Kitayama, Ochiai, Kondo, "Exchange of ADP with ATP in the CII ATPase domain promotes autophosphorylation of cyanobacterial clock protein KaiC", *PNAS* 111, 4455-4460. [doi](https://doi.org/10.1073/pnas.1319353111), PMC3970490 | abstract | KaiA helps KaiC swap ADP for ATP |
| Byrne 2014 | Byrne, "Computational modeling of protein interactions and phosphoform kinetics in the KaiABC cyanobacterial circadian clock". [arXiv:1405.3586](https://arxiv.org/abs/1405.3586), a preprint | text | Rules by counting, in `kai_rings.py` |
| Lin 2014 | Lin, Chew, Chockanathan, Rust, "Mixtures of opposing phosphorylations within hexamers precisely time feedback in the cyanobacterial circadian clock", *PNAS* 111, E3937-E3945. [doi](https://doi.org/10.1073/pnas.1408692111), PMC4169968 | text, and the model in its supplement (pages 3 to 12) | How a ring switches shape; a full model to compare with ours |
| Paijmans 2017a | Paijmans, Lubensky, ten Wolde, "A thermodynamically consistent model of the post-translational Kai circadian clock", *PLoS Comput. Biol.* [doi](https://doi.org/10.1371/journal.pcbi.1005415), [arXiv:1612.02715](https://arxiv.org/abs/1612.02715) | text, in part (the 2016 arXiv version) | Table of ATP burned, model against Terauchi 2007 |
| Paijmans 2017b | The same authors, "Period robustness and entrainability of the Kai system to changing nucleotide concentrations", *Biophys. J.* 113, 157-173. [doi](https://doi.org/10.1016/j.bpj.2017.05.048), [arXiv:1612.08305](https://arxiv.org/abs/1612.08305) | text, in part | Background: why ATP doesn't change the period |
| Snijder 2017 | Snijder and others, "Structures of the cyanobacterial circadian oscillator frozen in a fully assembled state", *Science* 355, 1181-1184. [doi](https://doi.org/10.1126/science.aag3218) | abstract; the numbers from search | A ring holds six KaiB and 12 KaiA |
| Murakami 2019 | Murakami and others, "Cooperative binding of KaiB to the KaiC hexamer ensures accurate circadian clock oscillation in cyanobacteria", *Int. J. Mol. Sci.* 20, 4550. [doi](https://doi.org/10.3390/ijms20184550), PMC6769508 | search | Six KaiB bind at once |
| Chavan 2021 | Chavan and others, "Reconstitution of an intact clock reveals mechanisms of circadian timekeeping", *Science* 374, eabd4453. [doi](https://doi.org/10.1126/science.abd4453), PMC8686788 | no | May say which amounts of each protein work |
| Ito 2007 | Ito and others, "Autonomous synchronization of the circadian KaiC phosphorylation rhythm", *Nat. Struct. Mol. Biol.* 14, 1084. [doi](https://doi.org/10.1038/nsmb1312) | abstract | The clock runs 10 days without fading; rings exchange KaiC early in losing phosphates, and that keeps them in step |
| Sasai 2021 | "Mechanism of autonomous synchronization of the circadian KaiABC rhythm", *Sci. Rep.* 11, 4713. [doi](https://doi.org/10.1038/s41598-021-84008-z) | abstract | A model where sharing KaiA alone keeps rings in step, as in ours |
| Yang 2026 | Yang and others, "Phosphorylation-dependent ATPase activity regulates subunit shuffling dynamics in cyanobacterial circadian clock proteins", *PNAS* 123, e2616265123. [doi](https://doi.org/10.1073/pnas.2616265123) | abstract | Exchange needs ATP and depends on phosphates. **Likely has measured exchange rates,** not read yet |
| Simon 2022 | Simon, Mukaiyama, Furuike, Akiyama, "Slow and temperature-compensated autonomous disassembly of KaiB-KaiC complex", *Biophys. Physicobiol.* 19, e190008. [doi](https://doi.org/10.2142/biophysico.bppb-v19.0008), free | text | **How fast KaiB leaves KaiC, with and without phosphates** |
| Furuike 2022 | Furuike and others, "Regulation mechanisms of the dual ATPase in KaiC", *PNAS* 119, e2119627119. [doi](https://doi.org/10.1073/pnas.2119627119) | abstract | KaiA helps KaiB to leave completely |
| Ito-Miwa 2026 | Ito-Miwa, Muranaka, Kondo, Terauchi, "Nucleotide-driven KaiC dynamics coordinate the core properties of the cyanobacterial circadian clock". [bioRxiv](https://doi.org/10.64898/2026.06.19.733361). A preprint | abstract | KaiA speeds up KaiB's leaving, before phosphates are added |
| Lee 2026 | Lee, Hyeon, "Physical constraints on the rhythmicity of the biological clock", *Phys. Rev. Research* 8, 023033. [doi](https://doi.org/10.1103/9byx-f411), [arXiv:2507.20750](https://arxiv.org/abs/2507.20750) (2025) | text, in part | Reprints the 2007 rates (Table S1), and gives periods to check against (Fig. S4) |

### Everything else

| Key | Source | Read | Used for |
|---|---|---|---|
| Field 2007 | Field, "Oregonator", *Scholarpedia* 2(5), 1386. [doi](https://doi.org/10.4249/scholarpedia.1386). Reviewed, and by one of the model's authors | text | The five steps of the BZ reaction, with real rates |
| Zhabotinsky 2007 | Zhabotinsky, "Belousov-Zhabotinsky reaction", *Scholarpedia* 2(9), 1435. [doi](https://doi.org/10.4249/scholarpedia.1435). By the chemist who made it widely known | text | How a cycle goes, waves, closed and open beakers |
| Field 1972 | Field, Kőrös, Noyes, "Oscillations in chemical systems. II", *J. Am. Chem. Soc.* 94, 8649-8664. [doi](https://doi.org/10.1021/ja00780a001) | no, paywalled | The first full explanation. Credit it through Field 2007 |
| Field 1974 | Field, Noyes, "Oscillations in chemical systems. IV", *J. Chem. Phys.* 60, 1877-1884. [doi](https://doi.org/10.1063/1.1681288) | no, paywalled | The first Oregonator. Credit it the same way |
| Vanag 2004 | Vanag, "Waves and patterns in reaction-diffusion systems", *Physics-Uspekhi* 47, 923-941. [doi](https://doi.org/10.1070/PU2004v047n09ABEH001742) | text, in part | Wave speed (page 924) |
| Lotka 1920 | Lotka, "Undamped oscillations derived from the law of mass action", *J. Am. Chem. Soc.* 42, 1595-1599. [doi](https://doi.org/10.1021/ja01453a010), out of copyright | text | The reactions in `predation.spc` |
| Lotka 1920b | Lotka, "Analytical note on certain rhythmic relations in organic systems", *PNAS* 6, 410-415. [doi](https://doi.org/10.1073/pnas.6.7.410), PMC1084562 | no | Probably the paper that first speaks of living things. Read it before saying so |
| Briggs 1925 | Briggs, Haldane, "A note on the kinetics of enzyme action", *Biochem. J.* 19, 338-339. [doi](https://doi.org/10.1042/bj0190338) | no; through Michel 2013 | The form of the equation that we use |
| Michel 2013 | Michel, Ruelle, "Twelve competing ways to recover the Michaelis-Menten equation …", *J. Math. Chem.* 51, 2271-2284. [arXiv:1312.5468](https://arxiv.org/abs/1312.5468) | text, in part | The equation and its constant (section 3) |
| Johnson 2011 | Johnson, Goody, "The original Michaelis constant: translation of the 1913 Michaelis-Menten paper", *Biochemistry* 50, 8264-8269. [doi](https://doi.org/10.1021/bi201284u), PMC3381512 | no | History only |
| Chew 2018 | Chew and others, "Reaction-diffusion kinetics on lattice at the microscopic scale", *Phys. Rev. E* 98, 032418. [doi](https://doi.org/10.1103/PhysRevE.98.032418), [arXiv:1805.12311](https://arxiv.org/abs/1805.12311) | text, in part | How often particles meet again in close-packed layers |
| Chew 2019 | The same authors, "Surface reaction-diffusion kinetics on lattice at the microscopic scale", *Phys. Rev. E* 99, 042411. [doi](https://doi.org/10.1103/PhysRevE.99.042411), [arXiv:1811.07119](https://arxiv.org/abs/1811.07119) | text, in part | The same on a sheet of hexagons |
| Miyauchi 2016 | Miyauchi, Iwamoto, Arjunan, Takahashi, "pSpatiocyte: a parallel stochastic method for particle reaction-diffusion systems". [arXiv:1605.03726](https://arxiv.org/abs/1605.03726) | text, in part | A simulator whose places have 12 close-packed neighbours |
| Iber 2022 | Iber, Vetter, "3D organisation of cells in pseudostratified epithelia", *Front. Phys.* 10, 898160. [doi](https://doi.org/10.3389/fphy.2022.898160) | text, in part | Cells in sheets average close to six neighbours (Fig. 2B, and the text beside it) |
| Weinberger 1982 | Weinberger, "Long-time behavior of a class of biological models", *SIAM J. Math. Anal.* 13, 353-396. [doi](https://doi.org/10.1137/0513028) | no, paywalled; through Weinberger 2002 | The first proof of the shape that a patch tends to |
| Weinberger 2002 | Weinberger, "On spreading speeds and traveling waves for growth and migration models in a periodic habitat", *J. Math. Biol.* 45, 511-548. [doi](https://doi.org/10.1007/s00285-002-0169-3), [author's copy](https://memoriam.cse.umn.edu/hfw/Math/perfinalcorr.pdf) | text, section 2 | The speed of a front and the shape of a patch, on places and in ticks |
| van Saarloos 2003 | van Saarloos, "Front propagation into unstable states", *Phys. Rep.* 386, 29-222. [doi](https://doi.org/10.1016/j.physrep.2003.08.001), [arXiv:cond-mat/0308540](https://arxiv.org/abs/cond-mat/0308540) | text, in part | The same speed; how slowly it is reached |
| Hamel 2024 | Hamel, Rossi, "Spreading, flattening and logarithmic lag for reaction-diffusion equations in R^N". [arXiv:2307.03555](https://arxiv.org/abs/2307.03555) | text, section 4.1 | The slow start in 2D and 3D |
| Fang 2025 | Fang, Li, Lou, Wang, "Fisher-KPP waves and the minimal speed on hexagonal lattice". [arXiv:2511.22932](https://arxiv.org/abs/2511.22932). A preprint | text, in part | Speeds on hexagons, to check ours against |
| Hwang 2019 | Hwang, Karplus, "Structural basis for power stroke vs. Brownian ratchet mechanisms of motor proteins", *PNAS* 116, 19777-19785. [doi](https://doi.org/10.1073/pnas.1818589116) | text, in part | **Against** the idea that motor proteins store energy as springs; the energy of ATP |
| Rivas-Pardo 2016 | Rivas-Pardo and others, "Work done by titin protein folding assists muscle contraction", *Cell Rep.* 14, 1339-1347. [doi](https://doi.org/10.1016/j.celrep.2016.01.025), PMC4865255 | abstract | A protein that does store energy |
| Landauer 1961 | Landauer, "Irreversibility and heat generation in the computing process", *IBM J. Res. Dev.* 5, 183-191. [doi](https://doi.org/10.1147/rd.53.0183) | no; through Bennett 2003 | The least energy that forgetting a bit needs |
| Bennett 1982 | Bennett, "The thermodynamics of computation - a review", *Int. J. Theor. Phys.* 21, 905-940. [doi](https://doi.org/10.1007/BF02084158) | no; through Bennett 2003 | The same, and computing without a least cost |
| Bennett 2003 | Bennett, "Notes on Landauer's principle, reversible computation, and Maxwell's demon", *Stud. Hist. Phil. Mod. Phys.* 34, 501-510. [doi](https://doi.org/10.1016/S1355-2198%2803%2900039-X), [arXiv:physics/0210005](https://arxiv.org/abs/physics/0210005) | text, in part | Both ideas, by one of their authors |
| Ouldridge 2017 | Ouldridge, Govern, ten Wolde, "Thermodynamics of computational copying in biochemical systems", *Phys. Rev. X* 7, 021004. [doi](https://doi.org/10.1103/PhysRevX.7.021004), [arXiv:1503.00909](https://arxiv.org/abs/1503.00909) | text, in part | What copying a bit costs a cell |
| Mehta 2016 | Mehta, Lang, Schwab, "Landauer in the age of synthetic biology", *J. Stat. Phys.* 162, 1153-1166. [doi](https://doi.org/10.1007/s10955-015-1431-6), [arXiv:1505.02474](https://arxiv.org/abs/1505.02474) | abstract | A review of what cells buy with energy |
| OpenStax Biology | *Biology 2e*, sections [5.2](https://openstax.org/books/biology-2e/pages/5-2-passive-transport), [5.3](https://openstax.org/books/biology-2e/pages/5-3-active-transport) and [6.4](https://openstax.org/books/biology-2e/pages/6-4-atp-adenosine-triphosphate) | text, in part | Membranes, channels, pumps, ATP |
| OpenStax Anatomy | *Anatomy and Physiology 2e*, sections [10.2](https://openstax.org/books/anatomy-and-physiology-2e/pages/10-2-skeletal-muscle) and [24.2](https://openstax.org/books/anatomy-and-physiology-2e/pages/24-2-carbohydrate-metabolism) | text, in part | Nerve and muscle; how a cell traps glucose |
| Gillespie 1977 | Gillespie, "Exact stochastic simulation of coupled chemical reactions", *J. Phys. Chem.* 81, 2340-2361. [doi](https://doi.org/10.1021/j100540a008) | no, paywalled | For comparison: our engine works in ticks, not Gillespie's way |

The original project's own sources are in `reference/documentation/dissertation/references.bib` (not in git). They haven't been checked.

**Copies.** The user's PDFs of Phong 2013 and Lin 2014, each with its supplement, are in `reference/external-papers/`. Keep them out of git: they are copyrighted, and downloads can be stamped with
the reader's address. PubMed Central and pnas.org refuse automated reading, so ask for a copy.

## The KaiABC clock

### Where the numbers come from

| Number | Source | Used in |
|---|---|---|
| Eight phosphate rates, and 0.43 µM of KaiA for half its effect | Rust 2007, from Table S1 of Lee 2026. Phong 2013's Table S5 has the same numbers, rounded | `RATES`, `HALF` in `kai_clock.py`; `kai.json` |
| 3.4 µM KaiC, 1.3 µM KaiA | Phong 2013, Table S5; Lee 2026, section IV | `KAIC`, `KAIA` |
| Each KaiC with only s traps 2 KaiA | Lee 2026, equation 2, as in Rust 2007's model | `kai.spc`, two joined KaiA |
| KaiB joins at 0.133 an hour | Phong 2013, Table S5. Table S3 has the measurements: 0.12 to 0.14 for 0.5 to 4 times the KaiB | `BINDING` in `kai_2013.py` |
| KaiB leaves KaiC at 0 to 0.02 an hour | Phong 2013, Table S3, on KaiC-EE, which always mimics both phosphates | Not used, now that Simon 2022 has measured both kinds. Its 0.0056 agrees |
| KaiB leaves KaiC with almost no phosphates at 0.086 ± 0.014 an hour, and a mimic of both (S431D/T432E) at 0.0056 ± 0.0003 | Simon 2022, Fig. 4 and its text. At 30 °C, without KaiA. They swapped ATP for a form that KaiC can't burn, so that KaiB couldn't return | `LEAVES` in `kai_switch.py` |
| Lin 2014's model: energies 1, 2, -1, -3.5 kT, KaiB binding at 0.15 and leaving at 0.03 an hour, 0.6 µM of rings | Lin 2014, supplement, Supplementary Table 1. **Chosen to give about 24 hours**; the note under the table says so of the 0.03. The 0.15 is the top of the measured range | `THEIRS`, `AS_PRINTED`, comparison only |
| Trapping 5 and 0.1 KaiA | Phong 2013, Table S5. The supplement says not to take them literally | `MANY`, `FEW` |
| ADP and ATP hold equally well (K = 1) | Phong 2013, Table S5. The main text measures 0.96 ± 0.18 (Fig. 3) | All models: adding slows in proportion to ATP's share |
| ADP slows adding, not removal | Phong 2013, first page of results, citing Rust 2011 | `ADDING` |
| 23.1, 22.7, 22.4 and 23.2 hours at 100, 75, 50 and 25% ATP | Phong 2013, Table S4: **the measured clock** | "Still going at the lowest tested" |
| 14.5, 18.1, 8.9 and 15.8 ATP a day: KaiC alone, with KaiA, with KaiB, with both | Terauchi 2007, as given in the ATP table of Paijmans 2017a (its reference 26) | Comparison only |
| CI burns about 10 ATP a day | Phong 2013, main text, just after its Fig. 3 results, which also gives about 15 for whole KaiC | `CI` |
| KaiA needed for half its effect: 0.45, 0.58, 1.9 and 1.07 µM, for four mixtures | Lin 2014, Fig. 2 A to D. Errors +0.06/-0.03, +0.25/-0.18, +1.2/-0.7, ±0.21 | `MIXES` in `kai_switch.py` |
| KaiB held by rings with 0 to 100% s-only mimics | Lin 2014, Fig. 1F, **read from the graph by eye** | `SHARES`, `BOUND`, `ERRORS` |
| Limits for rings of one kind | Lin 2014, Fig. 1A, by eye. The limits are ours | `SAME`, `AT_MOST`, `LOOSELY` |
| Periods with 0.6 to 4 µM of KaiA, eight in all | Lin 2014, Fig. 4E, **from the coordinates in the PDF's drawing**, so good to about 0.1 hour. Four are their own, four from Nakajima 2010. Error bars, where drawn: ±1.3 hours at 1 µM, ±1.8 at 2, ±1.6 at 0.6, ±1.4 at 3.6 | `LIN`, `NAKAJIMA` in `kai_periods.py`, comparison only |
| Least and most % with a phosphate | Lin 2014, Fig. 4B, the same way, after the first 10 hours. Our own fit to three of those curves gives 24.5, 22.7 and 23.4 hours at 1, 3 and 4 µM, against their 23.9, 22.5 and 23.3 | `RANGE`, comparison only |
| 3.5 µM of KaiC and KaiB, 30 °C, 5 mM ATP | Lin 2014, Methods | `TUBE` |
| The paper's own energies: 1, 3, -1, -4 kT | Lin 2014, the middles in Fig. 5A, by eye. Chosen by the authors to give 22 to 29 hours at 1.5 µM KaiA, and within 10% over the KaiA range | `PUBLISHED`, comparison only |

Lin 2014 also gives checks we haven't built in: rings of mixed mimics switch with a Hill coefficient of about 3.3, against 1.2 for separate rings.

### Choices that were ours

- *How often KaiC swaps its ATP on meeting KaiA* (0.25) and *how soon CI takes new ATP* (5 an hour). Both change the period; the tables are in the results.
- *All of KaiA's effect is swapping ATP,* in the program. Nishiwaki-Ohkawa 2014 supports that KaiA causes the swap. It doesn't support that this is all KaiA does, and Phong 2013 speaks
  against it: ADP would then speed up removal too.
- *KaiB leaves at one measured rate for each of a ring's shapes.* It isn't fitted, but no source says that the shape is what decides. The two measurements only fix its ends.
- *KaiA acts on rings that hold KaiB,* as in Lin 2014's model.
- *KaiA and KaiB compete for the ring's shape,* as Lin 2014 describes. We wrote the equations from the article, and the supplement's are the same (its equations 7 to 18).
- *Averages for the lopsided errors* of Lin 2014. Using the upper errors instead gave 28.6 hours, not 27.7, and 71% of sets running, not 64% (with our first rules for KaiB). With 120 sets, that is about what chance would do.

### What failed, and why

| Tried | Outcome |
|---|---|
| KaiB binding at once, with no CI (`29487df`) | 25.5 hours, close to 24 for the wrong reason: one delay was missing |
| KaiA only swapping ATP | Too sensitive to ATP, for the reason above |
| Trapping 2 KaiA for each single KaiC at KaiB's measured rate | Stops. It takes about 4, and a ring has room for only 2 each |
| Rings that bind KaiB after a whole number of KaiC have s | 24 to 27 hours, but only by ignoring that t counts against, which Lin 2014 measured |
| A ring that lets go of KaiB whenever its shape favours KaiA, at 1 an hour | Stops: rings let go too early |
| KaiB leaving at once when no KaiC in the ring has s, and KaiA kept off rings with KaiB | From Phong 2013's model of single KaiC and Byrne 2014's rings. Over 100 times faster than Simon 2022 measured, and stopped with 3 µM of KaiA. Kept as `FIRST` in `kai_periods.py` |
| Rings out of step, as the cause of too-deep waves (`kai_depth.py`) | Chance is counted already, since the equations follow every kind of ring, and shared KaiA leaves only 8% of a lead after a cycle. Lasting differences in speed of 50% still leave the waves too deep, and stop the clock by 2 µM of KaiA |
| Rings exchanging KaiC, as the cause | Makes the waves slightly deeper. Tried at 0.2 and 1 an hour, throughout the cycle; real exchange is mostly in one part of it |
| KaiC stuck with or without a phosphate, as the cause | Fits 1 µM of KaiA with 10% and 30%, but the clock then stops at 2 and 3. Assumes that stuck KaiC does nothing else |
| Rings of six, against measured periods | Fail in part, even with KaiB's measured leaving rates: 4 hours slow, too deep, 12% of sets run with 3 µM of KaiA and none with 4. Lin 2014's single leaving rate let some run at 4, but with measured numbers it was 5 to 13 hours slow, and as deep |
| Taking Lin 2014's energies as they are | Circular, as they were chosen to give the period. Used only for comparison |

**A period near 24 hours is not evidence by itself.** Several wrong versions gave one.

### Open questions

- *Why does Phong 2013's Model A take 26.1 hours here, not 26.9?* Two solvers agree on 26.1.
- *What keeps the real clock going at 25% ATP?* Most of our likely sets have stopped by 60%, Model A stops between 45% and 40% here, and Paijmans 2017a's model, which runs at 50%, doesn't at 25%.
- *How fast does KaiB leave a ring with few phosphates?* **Answered: 0.086 an hour,** 15 times as fast as with both phosphates (Simon 2022, who say "approximately 20-fold"). So Lin 2014's single rate of 0.03 is wrong at both ends, and our "at once" (10 an hour) is over 100 times too fast.
  - *Built in 2026-12-30,* as `leaving` in `kai_switch.py`: each shape of a ring has one of the two rates. An earlier try in a script that wasn't kept, with 40 sets of energies, gave much the same, and rates at either end of the measured errors changed little.
  - *Not measured:* KaiC with only s, or only t. The rule goes by the ring's shape. The rate is also for single KaiB, while our rings lose all six at once.
- *Does KaiA make KaiB leave sooner?* Furuike 2022 and Ito-Miwa 2026 say so, but we have read only their abstracts. Simon 2022 measured without KaiA. No model here has it.
- *Do Lin 2014's energies fit its own binding data?* By our reading, badly: chi squared of 22 for 15 measurements, where the best is 4. Nearly all of it comes from Fig. 1F, which we read by eye, so read that graph from its coordinates before saying so.
- *Why does real KaiC keep more phosphate at its low point?* 16 to 48% remains, and ours goes down to about 8 to 21%. Lin 2014's own model goes down to 4 to 20%. Neither more room for KaiA nor slower release of KaiB changes that. Nor do the four things tried in `kai_depth.py` (see what failed).
  - *Not tried:* KaiA making KaiB leave sooner, beyond what it does by changing a ring's shape. KaiA would then come back earlier, which might make the waves shallower and the clock faster. It needs a measured rate.
- *Why does the real period get shorter with more KaiA?* It goes from 28 hours at 0.6 µM to about 23. Ours stays the same, and Lin 2014's own model gets longer.
- *Do rings swap KaiC with each other?* Byrne 2014 says so, and that it helps them keep in step. Our ring equations leave it out.

## The BZ reaction

**The steps are right.** All five of ours are steps (a) to (e) of Field 2007: `start`, `brake`, `burst`, `limit`, `reset`, in that order. Our bromomalonate stands for its P (two waste products) and its B (the fuel for `reset`).
`pump` isn't one of them. It stands for a flow reactor, in which the real oscillations go on for as long as it is fed (Zhabotinsky 2007).

**What differs from the real reaction**
- *Speeds are much closer together.* By rough working from the numbers of enzymes, Field's ε is about 0.2 here and 0.0099 in reality, ε' about 0.03 and 0.00002, and q about 0.003 and 0.00008.
  So our bursts are gentler, and ticks don't stand for seconds. Don't compare the period with a real one.
- *More cerium changes colour.* At the height of a burst 73 to 87% of ours has changed (12 bursts, seeds 1 to 3). In Field 2007 it is only about 20%, as in experiments.
- *Bromide returned for each burst,* Field's f, is 1 in `bz.spc` and 2 in `bz_waves.spc`. The real range is 0 to 3, and it is adjusted to fit, not known. With a slow `reset`, the mixture swings for f from 0.5 to 2.4 and
  can rest near the edges. That fits 2 giving a mixture at rest in our waves, but we haven't mapped where our own edges are.
- *A closed beaker stops after 1 to 4 bursts.* A real one can give up to several thousand (Zhabotinsky 2007), as it starts with far more fuel.
- The Oregonator itself isn't exact: Zhabotinsky 2007 says that it gets the shape of the swings and the conditions for them wrong.

**Waves.** Our three claims now have sources. Speed goes with the square root of movement over the time that a burst takes to double (Vanag 2004). Waves that meet destroy each other, because of the resting zone behind each, and
broken ones curl into spirals (Zhabotinsky 2007).

## Predation

**The reactions are Lotka's.** Lotka 1920 has one substance that makes more of itself from an endless supply, and a second that makes more of itself from the first and decays. In its general form (its equation 6), only part of what is eaten becomes more of the
eater. That is our 1 in 2 chance that a wolf breeds. The paper is about chemicals and mentions living things only at the end, so don't cite it for wolves and sheep.

**Don't repeat its claim about the period.** Lotka 1920 says that the period doesn't depend on how large the swings are, as 2π / √(growth x decay). That holds only for small swings. Solving the
equations with both rates at 0.04 gives 157 ticks for small swings, as the formula says, but 165 when prey start at twice the balance, and 224 at five times. Ours come from solving the rules in full (193 to 194 ticks), not from the formula.

**Ours isn't pure Lotka-Volterra:** grass can run short, and each enzyme does one thing in a tick.

## Reaction rates

**Our equation is Briggs and Haldane's.** Michel 2013 (equation 2d) gives the constant as (release + react) / bind. Ours is `r x V / b`, with `r = c + (1 - c)u`, which is the same thing in ticks: react or, failing that, release.
The 1913 paper assumed that binding settles much faster than the reaction, so its constant was release / bind. Say "Michaelis-Menten equation, in Briggs and Haldane's form".

**Its limit:** substrate must be plentiful beside the enzyme. Ours has 500 to 50. The program has a second limit of its own, that substrate must be scarce beside places, which comes from ticks and has no counterpart there.

## Space

**Our figures for repeated meetings agree with published theory,** which we hadn't seen when we derived them ([table](configuration.md#how-big-a-place-should-be)).
- *On a sheet,* Chew 2019 (equation 33) implies that each time places become four times as many, repeats rise by √3 / 2π x ln 4, over the 0.96 chance of moving: 0.40. Ours rise by 0.29, 0.39 and 0.40.
- *In layers,* Chew 2018 has a 0.256 chance of ever returning to a place. That implies 0.40 repeats in an endless volume. Ours are 0.27, 0.28, 0.31 and 0.33 for 64, 512, 1,728 and 4,096 places, still rising slowly.
  So "about 0.3" is right for those sizes, not a limit.

**Both arrangements have precedents.** Spatiocyte uses close-packed places with 12 neighbours (Miyauchi 2016), and Chew 2019 finds that a triangular grid, which is our hexagons, needs less correction than squares on a membrane. In one respect they differ from us: their places hold one molecule each,
while ours hold several.

**The shape of a growing patch** (`spikes/roundness.py`). Our derivation turns out to be a published theorem.
- *Speed:* a flat front goes at the least value of ln(growth and spreading in one tick) / k, over every steepness k (Weinberger 2002, theorems 2.4 and 2.5). Ours is the same formula.
- *Shape:* the patch tends to the points that no flat front has yet to reach, whichever way it faces (his equations 2.9 and 2.10, theorems 2.2 and 2.3). Ours is the same rule. He covers separate places and ticks directly, so nothing is borrowed from smooth space.
- *Its conditions hold here:* more in one place never leads to less anywhere later, and growth is fastest where there is least. One gap: his proof that a patch really gets there starts from a ball of some size, while ours starts from one place. Our measurements cover that.
- *Checked against other people's numbers:* with the equation of Fang 2025, our formula gives 4.63 along the lines of neighbours and 4.59 midway between. Their figure 2 runs from 4.5 to 4.65, with its fastest and slowest directions the same as ours. They prove the directions,
  but only see in simulation that patches spread at those speeds.
- *Why "found" falls short of "derived":* fronts reach full speed slowly. They fall behind by (d + 2)/(2k) ln(time) in d dimensions (Hamel 2024, for smooth space; van Saarloos 2003, equation 78, for flat fronts). Applying that to our squares and cubes, which it wasn't proved for,
  gives 7.6% and 10.6% at our sizes with slow movement, as found. With faster movement it gives 4.1% and 5.4%, against 4.0% and 4.5%. Take it as a rough check, as it leaves out smaller terms and compares speeds over the outer half of the patch, which isn't quite what the script measures.

## Energy springs

**Only some proteins are springs.** Titin, in muscle, stores energy by unfolding, and gives back up to 105 zJ as it folds (Rivas-Pardo 2016), about 25 kT. But Hwang 2019 finds no such spring in the motor proteins kinesin and myosin, and argues that
one would hardly fit: bending far enough to hold the energy would be no larger than the jostling of heat. So don't write that "proteins store energy in strained shapes" as a general rule. Say that a spring is our picture for energy that a particle carries, by shape or by chemistry.

**The better match is ATP,** as the free `energy(1)`. Hydrolysing one gives 20 to 25 kT in a cell (Hwang 2019). OpenStax Biology 6.4 has about 14 kcal/mol, which is 24 kT. So one unit can be read as about one ATP, and titin's figure is about the same size.

**Simplified:** ATP and ADP differ by a phosphate, so they don't weigh the same as our `energy(1)` and `energy(0)` do. And our reactions run one way, while real ones can also run backwards.

## The cost of computing

**Computing can't be quite free.** Forgetting a bit that could have been 0 or 1 must release at least kT ln 2 of heat, about 0.7 kT (Landauer 1961, in Bennett 2003). NAND forgets: it replaces one of its two wires and keeps the other. If the one kept is 0,
the answer is 1 whatever the other was, so that is lost. So "computing is free by default" is a convenience, not physics. Say so in the documentation.
- *How large is it?* With 0.618 ones, a reaction forgets 0.25 kT on average, by our own working. It is 0.67 kT if nothing is made of the link between the new wire and the one kept, as when they drift apart. One ATP is about 30 to 35 times kT ln 2,
  so the unit that our NAND trial charges is far above the least.
- *A way round it:* a computation that keeps a copy of its input can in principle run with no least cost (Bennett 2003). None of our programs does.

**Paying for each switch is chemistry's rule, not Landauer's.** We recommend charging only when a value changes, which suits a cell: a site that already has a phosphate takes no more ATP. Landauer's least cost is for overwriting what isn't known, whether or not it changes.

**Cells pay more than the least.** The usual way for a cell to copy a signal, adding and removing a phosphate, can't reach the lower bound however slowly it runs, though it comes fairly close unless it must be very accurate (Ouldridge 2017). Nobody has compared our NAND with this. It would be a good question
once reactions can run backwards.

## Membranes and channels

**The rules are right.** What passes down a slope needs no energy, spreads until even, and goes through channels that open and close (OpenStax Biology 5.2). Moving against a slope takes energy (5.3), so it was right to leave one-way channels out until there is a pump.

**`cell.spc`:** hexokinase adds a phosphate that "essentially traps the glucose in the cell" (OpenStax Anatomy 24.2). Real glucose needs a carrier protein to cross at all. Ours has a plain chance of crossing, which stands for many carriers that are never full.
The phosphate costs an ATP, which the program already says it leaves out.

**`channel.spc`:** acetylcholine opens a channel in its receptor, positive ions enter the muscle, and an enzyme then breaks it down so that the channel can't open again (OpenStax Anatomy 10.2).
- *That channel starts the signal but isn't the main way in for sodium.* A second kind, opened by voltage, follows. So say that the program shows the first step.
- *Voltage is left out everywhere.* In life, charge pulls ions as well as spreading does (OpenStax Biology 5.3), so real sodium doesn't stop at an even spread.

## Other features

| Feature | Rests on | Still to find before documenting it |
|---|---|---|
| Rates by volume, `hold` and `release` | Our own derivations, checked against exact calculations (`tests/exact.py`) | Nothing |
| Constant mass, a fixed amount for each element | The user's design | Nothing |
| Roundness of hexagons and layers | A published theorem (Weinberger 2002), and our measurements, which agree (`spikes/roundness.py`, `tests/test_roundness.py`) | Nothing |
| Engines | Two, compared with exact chances (`tests/test_agreement.py`) | Nothing outside |

## Finding older work

Programs that were replaced are still in git: the 2009 emulation (last in `ebd8164`), the harmonic oscillator (`3b479e2`), the square grid (`e55f1d7`) and the clock
without CI (`29487df`). `git log --stat` shows which commit brought each script in `spikes/`. The scripts print the tables in the results, except where the notes say a script wasn't kept.
