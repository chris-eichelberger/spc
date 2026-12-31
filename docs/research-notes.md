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
| Hong 2020 | Hong, Lavrentovich, Chavan, Leypunskiy, Li, Matthews, LiWang, Rust, Dinner, "Bayesian modeling reveals metabolite-dependent ultrasensitivity in the cyanobacterial circadian clock", *Mol. Syst. Biol.* 16, e9355. [doi](https://doi.org/10.15252/msb.20199355), PMC7271899 | text and figures, from the user's PDF; not the appendix or source data. Code: [GitHub](https://github.com/luhong88/KaiAC_MCMC), not looked at | **The KaiA threshold,** why it exists, how it moves with ATP, and what it does for the clock |
| Liu 2026 | Liu, Pattanayak, Chi, Yoo, Dinner, Rust, "An underlying bistability sets amplitude and explains temperature compensation in the cyanobacterial circadian clock", *PNAS* 123, e2617605123. [doi](https://doi.org/10.1073/pnas.2617605123). [Preprint](https://doi.org/10.64898/2026.05.03.722537) | preprint and its supplement (version 1), not the published paper | **KaiA's effect on how fast KaiB joins and leaves**, for a mimic of both phosphates, at 20 and 30 °C. KaiA and KaiB oppose each other strongly enough to make a switch |
| Mukaiyama 2018 | Mukaiyama and others, "Conformational rearrangements of the C1 ring in KaiC measure the timing of assembly with KaiB", *Sci. Rep.* 8, 8803. [doi](https://doi.org/10.1038/s41598-018-27131-8), free | text, in part | **How fast KaiB joins, with 0.9 to 10.5 µM of KaiB.** More KaiB doesn't speed it up. KaiC has to burn ATP and change shape first |
| Koda 2020 | Koda, Saito, "An alternative interpretation of the slow KaiB-KaiC binding of the cyanobacterial clock proteins", *Sci. Rep.* 10, 10439. [doi](https://doi.org/10.1038/s41598-020-67298-7), free | text, in part | Compares the binding experiments. At 3.5 µM, KaiC's change of shape is probably the slow step |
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

**Copies.** The user's PDFs of Phong 2013 and Lin 2014, each with its supplement, Hong 2020, and Liu 2026's preprint are in `reference/external-papers/`. Keep them out of git: they are copyrighted, and downloads can be stamped with
the reader's address. PubMed Central and pnas.org refuse automated reading, so ask for a copy.

## The KaiABC clock

### Where the numbers come from

| Number | Source | Used in |
|---|---|---|
| Eight phosphate rates, and 0.43 µM of KaiA for half its effect | Rust 2007, from Table S1 of Lee 2026. Phong 2013's Table S5 has the same numbers, rounded | `RATES`, `HALF` in `kai_clock.py`; `kai.json` |
| 3.4 µM KaiC, 1.3 µM KaiA | Phong 2013, Table S5; Lee 2026, section IV | `KAIC`, `KAIA` |
| Each KaiC with only s traps 2 KaiA | Lee 2026, equation 2, as in Rust 2007's model | `kai.spc`, two joined KaiA |
| KaiC with t gains s at 0.118 ± 0.019 an hour without KaiA | Liu 2026's preprint, Table S1, "baseline", 30 °C | `SECOND` in `kai_switch.py`. The rate at KaiA's full effect stays at 2007's 0.213 |
| KaiB joins at 0.133 an hour | Phong 2013, Table S5. Table S3 has the measurements: 0.12 to 0.14 for 0.5 to 4 times the KaiB | `BINDING` in `kai_2013.py` and `kai_rings.py` |
| With 3.5 µM of each, KaiB binds a mimic of both phosphates at 0.14 (0.11 to 0.17) and 0.18 (0.13 to 0.24) an hour in 2013, 0.10 (0.05 to 0.19) in 2014, 0.28 (0.22 to 0.35) in 2026, and 0.29 in 2018 | One exponential fitted to the points of Phong 2013, Fig. 3C and 3D, Lin 2014, Fig. 3B, and Liu 2026, Fig. S2A; the last read from the pixels. The 2018 one is from the half-time of 2.4 hours in Mukaiyama 2018. These rates include leaving. Our fits give back Phong 2013's Table S3 | 0.28 is `JOINS` in `kai_switch.py`, chosen 2026-12-30 for the ring equations. The older scripts keep 0.133 |
| KaiB leaves KaiC at 0 to 0.02 an hour | Phong 2013, Table S3, on KaiC-EE, which always mimics both phosphates | Not used, now that Simon 2022 has measured both kinds. Its 0.0056 agrees |
| With 1.5 to 5 µM of KaiA, KaiB leaves a mimic of both phosphates at very roughly 0.02 to 0.04 an hour | Our estimate, from the points of Lin 2014, Fig. 3B, in the PDF's own coordinates. That experiment timed KaiB binding, not leaving. For each amount of KaiA we fitted one exponential, and took the share that never binds as the share of its rate that is leaving. The rates are uncertain by about half | Not used, and too low: Liu 2026 finds about 0.2 |
| With free KaiA *a*, KaiB leaves a mimic of both phosphates at 0.0140 + 0.198·*a*/(*a* + 0.0674) an hour, and joins at 0.121/(1 + *a*/0.172) per µM of KaiB an hour. Each KaiC with KaiB traps 1.54 KaiA, with ln Kd of -3.60 (µM) | Liu 2026's preprint, Table 2 of the supplement, 30 °C. **Fitted, not measured one by one,** to binding curves and also to the clock's own waves, so a good period from them is not an independent check | Not used. Tried in scripts that weren't kept |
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
| Rings out of step, as the cause of too-deep waves (`kai_depth.py`) | Chance is counted already, since the equations follow every kind of ring, and shared KaiA leaves only 8% of a lead after a cycle. Lasting differences in speed of 50% still leave the waves too deep, and stop the clock by 2 µM of KaiA. With KaiB joining at 0.28 an hour, some sets run at 2 and 3, still too deep at 1 and 2 |
| Rings exchanging KaiC, as the cause | Makes the waves slightly deeper. Tried at 0.2 and 1 an hour, throughout the cycle; real exchange is mostly in one part of it |
| KaiC stuck with or without a phosphate, as the cause | **Not the main cause.** 10% stuck with a phosphate comes close at 1, 2 and 3 µM of KaiA, but real KaiC has too little of it: about 3% was left in Phong 2013, whose clock still goes down only to 33% (see "Is some KaiC stuck?") |
| Rings of six, against measured periods | Fail in part, even with KaiB's measured leaving rates: 4 hours slow, too deep, 12% of sets run with 3 µM of KaiA and none with 4. Lin 2014's single leaving rate let some run at 4, but with measured numbers it was 5 to 13 hours slow, and as deep |
| Taking Lin 2014's energies as they are | Circular, as they were chosen to give the period. Used only for comparison |

**A period near 24 hours is not evidence by itself.** Several wrong versions gave one.

### Where to resume

**Paused 2026-12-30, by the user's choice.** A mostly regular daily rhythm from made-up particles is enough for now; closer agreement with real clocks can come later.

*What there is:* the program (`programs/kai.*`) keeps time with a 35-hour cycle. The ring equations (`kai_switch.py`, `kai_periods.py`, `kai_depth.py`) are nearer to real clocks, but aren't in the program.

*Known faults of the ring equations:* waves too deep, about 28 hours and not 24, no fading with 0.5 µM of KaiA, and few sets of energies run at 25% ATP.

*What to try, in this order.* Each is explained under the open questions:
1. Stop ADP from slowing the second-phosphate step without KaiA (`moves` in `kai_switch.py`). The evidence is good and the change is small.
2. Model why there is a KaiA threshold: bare KaiC that holds ADP grips KaiA tightly. Its shape should then follow from the chemistry. Test it on Hong 2020's Fig. 3B and Phong 2013's Fig. S2E, which disagree on its size. Hong 2020's appendix and code would help.
3. Add the slow gains by bare KaiC, at a size that both Hong 2020 and Liu 2026 allow. In a script, 1 to 3 together mended the fading and the low ATP.
4. Let some KaiA stay free at night, as Hong 2020 measured. This is the best lead for the depth.
5. Only then put rings into the program.

### Open questions

- *Why does Phong 2013's Model A take 26.1 hours here, not 26.9?* Two solvers agree on 26.1.
- *What keeps the real clock going at 25% ATP?* Most of our likely sets have stopped by 60%, Model A stops between 45% and 40% here, and Paijmans 2017a's model, which runs at 50%, doesn't at 25%. **Partly answered:** a KaiA threshold, and ADP leaving the steps without KaiA alone, keep 70% of sets going (see "What does Hong 2020 say").
- *How fast does KaiB leave a ring with few phosphates?* **Answered: 0.086 an hour,** 15 times as fast as with both phosphates (Simon 2022, who say "approximately 20-fold"). So Lin 2014's single rate of 0.03 is wrong at both ends, and our "at once" (10 an hour) is over 100 times too fast.
  - *Built in 2026-12-30,* as `leaving` in `kai_switch.py`: each shape of a ring has one of the two rates. An earlier try in a script that wasn't kept, with 40 sets of energies, gave much the same, and rates at either end of the measured errors changed little.
  - *Not measured:* KaiC with only s, or only t. The rule goes by the ring's shape. The rate is also for single KaiB, while our rings lose all six at once.
- *Does KaiA make KaiB leave sooner?* **Yes: up to about 15 times,** 0.21 an hour against 0.014, for a mimic of both phosphates (Liu 2026's preprint). KaiA also slows KaiB's joining. Tried 2026-12-30 in scripts that weren't kept:
  - *Their binding equations hold up.* Solved here, they give the switch of their Fig. S4 (two outcomes from 2.0 to 2.2 µM of KaiA). On Lin 2014's Fig. 3B, with only the graph's scale and background free, they miss by 0.30 (root mean square), where they miss by 0.65 without KaiA's two effects and our model by 0.63. A good fit misses by about 0.2. Theirs drops too sharply between 1.5 and 3 µM.
  - *Their clock doesn't run here as printed.* With 1 µM of KaiA it settles at 59% phosphorylated, where their Fig. S12 swings with a period of about 23 hours. It does run, at 23 hours, if ln Kd is about -4.4 or lower, so KaiA must be held at least twice as tightly as the table says. We don't know why; the published version or their code on Zenodo may say. Even then it stops with 1.5 µM, which is what their own test tubes had.
  - *Our clock stops with both effects added,* for all 40 sets of energies with 1 to 6 µM of KaiA. With their faster joining as well, 75 to 88% of sets run with 1 µM, but at 37 to 42 hours, and none with 2 or more. Real clocks run with 1 to 4. Either effect alone makes the clock slower and leaves the low point about as deep or deeper. Halving the time step, and how tightly KaiA is held, don't change this.
  - *So the rule can't just be added.* It was measured on a mimic of both phosphates that never changes. We applied it to every ring with KaiB; whether KaiC with only s behaves the same isn't known.
  - *Our model has too little of this.* KaiA can change how soon KaiB leaves only by holding the ring in its own shape. With our likely energies, a ring with both phosphates resists that completely: the model says that 5 µM of KaiA changes nothing in Fig. 3B, where it cuts the KaiB bound at 43 hours by about 60%. Fig. 3B wasn't among the 15 measurements that the energies come from.
  - *Changing the energy alone doesn't mend it.* To match Fig. 3B, KaiC with both phosphates would need an energy of about -0.1 to 0.2 kT, where the other measurements want -0.8 or lower. Such rings would then hold KaiB only 32 to 73% of the time even with no KaiA.
  - *A hint.* Our rule lets one KaiA hold a ring. If it took two at once, an energy of -0.5 fits as well as any, and 93% of rings hold KaiB without KaiA. But that fit is good only if rings with KaiB don't trap KaiA, and they were measured to. Tried in a script that wasn't kept.
- *Do Lin 2014's energies fit its own binding data?* By our reading, badly: chi squared of 22 for 15 measurements, where the best is 4. Nearly all of it comes from Fig. 1F, which we read by eye, so read that graph from its coordinates before saying so.
- *Why does real KaiC keep more phosphate at its low point?* 16 to 48% remains, and ours goes down to about 4 to 19%. Lin 2014's own model goes down to 4 to 20%. Neither more room for KaiA nor slower release of KaiB changes that. Nor do most of the things tried in `kai_depth.py` (see what failed). KaiC stuck with a phosphate isn't the main cause either (next question). **Still open.**
  - *KaiA driving KaiB off sooner isn't the answer either.* It makes the low point deeper, not shallower (see "Does KaiA make KaiB leave sooner?").
  - *A lead:* how fast KaiB joins (see the next question). With 0.28 an hour, whatever the amount of KaiB, the period is 25 hours (20 to 35) with 1, 2 or 3 µM of KaiA. The low points are 7, 11 and 17%, so this doesn't make the waves shallower.
- *Is some KaiC stuck with a phosphate?* **Not enough to explain the depth.** Looked into 2026-12-30, in papers we had already; web searches found no paper that measures it as such. KaiC alone, at 30 °C and without KaiA, should lose every phosphate, so what is left is the most that can be stuck.
  - *Phong 2013,* Fig. S2C, from the PDF's coordinates: 12.9, 8.5, 4.8 and 2.9% left after 12, 15, 17 and 18 hours, and still falling. T and both are at zero from 7 hours.
  - *Liu 2026,* Fig. S8, read from the image: 19.6, 14.0 and 9.3% left after 12, 24 and 48 hours, and 7.1% at 48 with KaiB. At 48 hours without KaiB, 2.4 is t, 1.5 is both and 5.5 is s.
  - *Lin 2014,* Fig. S3A, has 33% left after 33 hours, but don't use it as stuck KaiC. With no KaiA added back, it gained phosphate, from 33 to about 43% in 1.5 hours. That KaiC had been given its phosphates with KaiA, so our guess is that some KaiA stayed behind. The same paper calls KaiC kept at 30 °C for 30 hours over 85% bare.
  - *The test:* a clock can't go below its stuck share, but it should come near it. Phong's low point is about 33% (Fig. 1E, 100% ATP) with about 3% left. Liu's is about 33 to 35% (Fig. S1, 30 °C) with 9% left. We assume that each paper used similar KaiC for both experiments; neither says.
  - *In our clock,* 40 sets of energies: 3% stuck gives low points of 10, 14 and 20% at 1, 2 and 3 µM of KaiA, and 9.5% gives 17, 20 and 30%. Measured: 16, 29 and 31%. At 4 µM hardly any set runs with 3%, and none with more.
  - *It need not be stuck at all.* Liu 2026's Table S1 has KaiC gaining phosphates slowly without KaiA. Those rates, solved here, settle at 9.6% for ever, which is what was left. The data can't tell a slow balance from stuck KaiC.
- *Does KaiC gain its second phosphate without KaiA?* **Probably, and it matters: it keeps the clock going at 4 µM.** Found 2026-12-30, in scripts that weren't kept. `RATES` (Rust 2007) have no gain at all without KaiA.
  - *The rate:* t to both at 0.118 ± 0.019 an hour (Liu 2026, Table S1, "baseline"). The others there are small: 0.0114 for none to t, 0.0149 for s to both, and 0.0039 for none to s.
  - *In the points themselves,* fitted here with an error of 1.5%, which is our guess: allowing 0.118 lowers chi squared from 47.6 to 40.0 for Phong 2013, from 10.9 to 4.1 for Liu 2026, and from 11.1 to 4.4 for Liu 2026 with KaiB. So two experiments from the same line of work agree that it isn't zero. They don't agree on its size: Liu's points fit best near 0.2 to 0.3, and Phong's still improve at 0.5. Phong 2013's own fit left the step out. For Liu's points, the small gains by bare KaiC are allowed too; without them the step helps little or not at all.
  - *In our clock,* with the same total at full KaiA, so that nothing is counted twice, and 40 sets of energies: 98, 98, 92 and 78% of sets run at 1, 2, 3 and 4 µM of KaiA, where 57, 62, 55 and 10% did. None run at 6, where the real clock fades. The hours are 28, 27, 26 and 25. Half that rate gives 92, 88, 75 and 57%.
  - *It doesn't mend the depth.* Low points are 4, 8, 12 and 19%, a little deeper than before. With all four of Liu's rates they are 12, 14, 18 and 24%, but at 1 µM the high point is then 30%, where 44 was measured.
  - *Built in 2026-12-30,* as `SECOND` in `kai_switch.py`, with only that one of the four rates. `kai_periods.py` still has the clock without it (`AIDED`), which gives the old numbers. We saw what it does to the clock before looking at the points, so the reason to use it must be the points. The two papers share an author, so a third measurement would help.
  - *ADP is assumed to slow it,* in proportion to ATP's share, as it does the other steps that add. Hong 2020 suggests that it doesn't (see "What does Hong 2020 say"). It decides how the clock does at low ATP: with 1.3 µM of KaiA, 79% of sets run at 50% ATP, where 19% did, but 6% at 25%.
  - *What got worse:* the period went from 26 to 28 hours, waves are a little deeper, 98% of sets run at 0.5 µM of KaiA, where the real clock fades (38% did), and the energies that Lin 2014 chose give 31 to 35 hours.
  - *Not checked:* whether the energies change. Lin 2014 measured KaiA's half effect from how fast bare KaiC gains phosphate, which this step doesn't touch directly.
- *Why doesn't our clock fade with 0.5 µM of KaiA?* **Mostly because we left out three slow rates.** Looked into 2026-12-30, in scripts that weren't kept. Sets of energies: 40, or 80 for the threshold.
  - *What the real clock did* (Lin 2014, Fig. 4B, from the PDF's coordinates): from 63% it sank to 25% at 15 hours, 14% at 31 and 6% at 47, with two rises of about 7 or 8 points on the way. The run was 72 hours, so "fades" is a judgement. Nakajima 2010's clock ran with 0.6 µM, so the edge is close, or differs between laboratories.
  - *It isn't only the short run.* Started the same way and watched for 72 hours, ours rises by 28 points (21 to 33).
  - *The cause:* Liu 2026's Table S1 also has bare KaiC gaining t at 0.0114 and s at 0.0039 an hour without KaiA, and s becoming both at 0.0149. We built in only the fourth rate, 0.118, because these looked too small to matter. With all four, 30% of sets run at 0.5 µM, not 98%, and the 72-hour rise is 0 (0 to 17). At 1, 2, 3 and 4 µM, 75, 98, 92 and 82% run, for 30, 29, 27 and 26 hours; none run at 6.
  - *Which matter:* both of those that act on bare KaiC. Alone, bare to t leaves 72% running at 0.5 µM, and bare to s 80%. S to both does nothing. At half size, all three leave 75%. So the size matters.
  - *They help the depth too:* low points are 12, 14, 18 and 24% at 1 to 4 µM, not 4, 8, 12 and 19. Measured: 16, 29, 31 and 48. But at 1 µM the high point falls to 30%, where 44 was measured, and the 72-hour rise to 15 (0 to 27), where about 27 was.
  - *How good are the two rates?* Only Liu's points ask for them. Phong 2013's fit no better with them, and its KaiC goes down to 3%, where these rates would leave about 10%. Lin 2014's own bare KaiC seems to have been nearer 3% too, and that is the paper whose clock fades. So real samples may differ.
- *Does a little KaiA do nothing?* **It seems so, but that isn't why the clock fades.** With 0.066 µM of KaiA, KaiC in Phong 2013 (Fig. S2E) ends with no phosphate, and with 0.13 only about 20%. Our smooth effect gives 23 and 35%.
  - *Fits to its 38 points,* with an error of 4%, which is our guess: chi squared is 158 as built, 130 with the best smooth effect, 51 if the effect goes as KaiA squared (half at 0.4 µM), and 45 if the first 0.09 µM does nothing (half at 0.3 more). The points at 0.066 and 0.98 were read by eye.
  - *In the clock,* 84% (squared) or 92 to 96% (threshold) of sets still run at 0.5 µM. The other results hardly change. The squared effect together with Liu's three rates leaves 2% at 0.5, but also only 52% at 1, where real clocks run.
  - *Confirmed by Hong 2020,* but with a larger threshold (next question).
- *How tightly must a ring hold KaiA?* **Our clock needs a nearly perfect grip, which is a weakness.** We assume that trapped KaiA never gets free. If it is held with a Kd of 0.001 µM, 57% of sets run at 0.5 µM and 90% at 1. With 0.01, hardly any run below 3, and with Liu 2026's 0.027 none do at any amount. A threshold rescues most of this: with 0.027 and 0.09 µM of idle KaiA, 98, 92, 75, 57 and 15% run at 0.5, 1, 2, 3 and 4 µM. So real clocks may need the threshold to put up with leaks. Hong 2020 found the same in Phong 2013's model: without a threshold it needs a Kd below about 0.001 µM to run as before, and with one it stands up to 0.1 and more.
- *What does Hong 2020 say about the threshold?* **It is real, it grows as ATP falls, and in our clock it mends most faults but not the depth.** Read 2026-12-30. Scripts not kept, equations not changed.
  - *The measurement* (Fig. 3B, read by eye from the image): 3.5 µM of KaiC, phosphate after 24 hours, 0 to 2 µM of KaiA. The rise begins near 0.2 µM at 100% ATP, 0.3 at 50% and 0.55 at 25%.
  - *Their reason:* bare KaiC that holds ADP grips KaiA very tightly, below about a nanomolar. Until KaiA has swapped most of that ADP for ATP, none is left for the rest. Adding a mimic of bare KaiC raised the threshold, and a mimic of both phosphates didn't. That is evidence for it. They leave rings out, and say that rings might add to the effect.
  - *Our equations against those 43 points,* with an error of 3%, which is our guess, and KaiB left out: chi squared is 1,742 as built and 959 with the best smooth effect. A fixed threshold for each ATP level gives about 110, and an effect that goes as KaiA to a power, 2.5 at 100% ATP to 4 at 25%, gives 38. A threshold in proportion to bare KaiC, our simple version of their reason, gives 150.
  - *The two papers disagree on its size.* At 100% ATP, 0.25 to 0.3 µM does nothing in Hong 2020, and 0.09 in Phong 2013's Fig. S2E. Neither size fits the other's points (chi squared 728 of 16 points, and 501 of 38). Both papers are from the same laboratory. Hong 2020 itself blames batches of protein for a smaller mismatch.
  - *Without KaiA,* 3 to 5% keeps a phosphate after 24 hours, at all three ATP levels. Liu 2026's three slow rates would give 10%, and half of each gives 5%. So they seem real, but nearer half that size here.
  - *ADP probably doesn't slow the gains without KaiA.* KaiC swaps its ADP for ATP very slowly without KaiA, and Rust 2011 saw no effect of ADP on losing phosphate, so what the water holds shouldn't matter. We assumed the opposite for `SECOND`. **That assumption is probably wrong.** Without it, 88% of sets run at 50% ATP and 65% at 25%, where 72% and 5% do as built (1.5 µM of KaiA).
  - *In our clock* (40 sets, half effect still at 0.43 µM, fixed thresholds of 0.3, 0.35 and 0.45 µM at 100, 50 and 25% ATP, half of Liu's slow rates, and none of them slowed by ADP): 30, 85, 98, 98 and 82% of sets run at 0.5, 1, 2, 3 and 4 µM of KaiA, and none at 6. With 1.5 µM, 95, 88 and 70% run at 100, 50 and 25% ATP, for 28 hours at each, so the period no longer depends on ATP, like the real one. A leak of 0.027 µM hardly matters. Nothing here was chosen by what the clock does.
  - *What it doesn't mend:* low points of 7, 10, 14 and 19% at 1 to 4 µM, against 16, 29, 31 and 48, and a period of 28 hours against 24.
  - *The better fit does worse in the clock.* With the steep power, 8% of sets run at 1 µM with half of the slow rates and 48% with none of them. So the good result hangs on the shape of the threshold, which isn't settled. The fixed one fits 100% ATP poorly (chi squared 77 for 16 points).
  - *A lead for the depth:* at least a third of the KaiA is never caught by KaiB, even at night (Fig. 4A: the least is about 32 to 42% of the most). In our clock nearly all of it is caught. Free KaiA at night would keep some phosphate on.
- *How fast does KaiB join?* **Probably 0.28 an hour, not 0.133, and it doesn't rise with the amount of KaiB.** Looked into 2026-12-30, in scripts that weren't kept. *Built in the same day,* as `JOINS` in `kai_switch.py`. We had seen before the change that it gives a better period, so that isn't independent support; the reason for it is the binding experiments.
  - *The amount of KaiB:* Phong 2013 is right. From 1.75 to 14 µM of both proteins its rate goes as the amount to the power 0.05 (-0.15 to 0.22), where Liu 2026's rule needs 1. If all four curves must share one scale it is 0.25 (0.20 to 0.30). Mukaiyama 2018 even found binding a little slower with more KaiB. Liu 2026 used only one amount, so its data can't tell.
  - *The rate:* the experiments fall into two groups. Pulling KaiB out of the tube gave 0.10 to 0.18 (2013 and 2014), and watching fluorescence in the tube gave 0.28 and 0.29 (2018 and 2026). One rate can't fit both groups (chi squared of 23 for 3). We trust the second more, as nothing is taken out or washed. But the 2013 tests with ADP, also by pulling, gave 0.24 and 0.28, and the buffers and mimics differ too, so the cause isn't known.
  - *Liu 2026's own points start slower than its printed curve,* by 0.14 ± 0.04 of the full height in the first 6 hours. Fitted alone they give 0.075 (0.055 to 0.110) per µM an hour, not 0.121. They fit slightly better with a delay of about an hour, which would suit a change of shape that comes first.
- *Does KaiC's slow change of shape explain how KaiB joins?* **Yes, for the 2018 data, and it does little for the clock.** Tried 2026-12-30, in scripts that weren't kept. KaiC opens when it burns ATP, closes again by itself, and binds KaiB only while open.
  - *Its speeds,* from the half-times and amounts in Mukaiyama 2018, Fig. 6b and 6c, read by eye: KaiC opens at 0.29 an hour (0.21 to 0.37) and closes at 2.8 (0.75 to 20 or more), and open KaiC binds at 3 per µM of KaiB an hour (1.3 to 22). KaiB leaves at Simon 2022's 0.0056. Chi squared is 6.7 for 14 measurements, with 3 speeds and a scale fitted. Without the step it is 147 for the seven half-times alone.
  - *Why binding looks slower with more KaiB:* when KaiB is scarce, only a few KaiC have to open to use up half of it. This comes out of the equations without being put in.
  - *Against ATP:* that mimic burns 12 ± 1 ATP a day, or 0.5 an hour, in both of its parts. So opening takes about 0.6 of what is burned. Phong 2013 gives CI about 10 of KaiC's 15 a day, which would be 0.33 here, inside the range. That last step is our inference. Holding the speed at 0.5 fits badly (chi squared 37).
  - *Against other papers,* with only the graph's scale free: it fits Liu 2026's points without KaiA about as well as the best single rate (0.18 against 0.17 at 30 °C). It is too fast for Phong 2013's Fig. 3C, which wants 0.10 to 0.12 at all four amounts. So the step explains why the amount of KaiB hardly matters, but not why the two kinds of experiment differ in speed.
  - *In the ring clock,* with 40 sets of energies: 24, 27 and 26 hours with 1, 2 and 3 µM of KaiA; 52 to 62% of sets run; low points 7, 11 and 19%. That is about what a plain 0.28 an hour gives. It stops with 4 µM or more. If rings open only in KaiB's shape, it is 27, 25 and 25 hours, and 30% run with 3 µM. Other likely speeds, and half the time step, change little. We treat a ring as opening all at once, and don't know that it does.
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

## Sampling a large volume

- *Source:* Smith and Matsoukas 1998, "Constant-number Monte Carlo simulation of population balances", *Chem. Eng. Sci.* 53, 1777 ([doi](https://doi.org/10.1016/S0009-2509(98)00045-1)), and a later paper by Lin, Lee and Matsoukas,
  "Solution of the population balance equation using constant-number Monte Carlo". **search** only: a search engine's summary. By it, they shrink or grow the simulated volume to hold a constant number of particles, and the
  error goes as one over the square root of that number. Ours was worked out before finding them. Read one before citing it for more.
- *Difference:* theirs also grows the volume back when particles disappear. Ours only shrinks it. Copying particles would add no information, but might stop later noise from growing. Not tried.
- *Our choices:* going down to half of the cap, so that thinning is rare; and taking particles at even steps from a line sorted by kind, not each by chance, so every kind keeps its share within one
  particle. Both are right on average, and even steps add less noise.
- *False alarm:* 32 NAND runs with a cap of 2,000 averaged 0.612, 2.2 standard errors low. 400 runs with new seeds gave 0.6182 +/- 0.0007, against 0.6180.
- *Not kept:* the script that measured memory for shared subtrees. It compared the nodes of every known particle by identity and by value.
- *Open:* sampling places that keep their contents. Leaving out particles would change concentrations, and leaving out places would change distances.

## Finding older work

Programs that were replaced are still in git: the 2009 emulation (last in `ebd8164`), the harmonic oscillator (`3b479e2`), the square grid (`e55f1d7`) and the clock
without CI (`29487df`). `git log --stat` shows which commit brought each script in `spikes/`. The scripts print the tables in the results, except where the notes say a script wasn't kept.
