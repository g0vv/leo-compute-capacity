# leo-compute-capacity

**How large should a compute satellite be, so that a given amount of computing power in low
Earth orbit costs the orbit as little as possible over decades of replacement and upgrades?**

Proposals for data centres in orbit are counted in satellites (up to a million) and in
gigawatts. Debris models count satellites. This project connects the two: it takes the average
compute power of one satellite as the design variable and follows what a fleet of a given total
power does to its altitude shell, including the satellites it loses, the launches needed to keep
it whole and the debris it leaves.

**Write-up with figures and an interactive replay of the computed scenarios:
https://starlitics.web.app/compute**

> **Status (11 December 2026): working paper, not peer reviewed.** The equations are verified
> against MOCAT-pySSEM to machine precision. The results have been checked against two
> published models (Jing 2026, Lewis 2026) and against the Starlink losses of 2025-2026: given
> Jing's assumptions the model reproduces his fleet case within a factor of two, its critical
> constellation sizes are 1.1 to 2.4 times Lewis's, and the observed losses fit if only a hit
> on the bus ends a satellite (docs/method.md, section 5). Several inputs that decide the
> result have never been measured (section 8), so the numbers are given as ranges, and the
> page lists what is not known.

## Why the question is open

For communications satellites the answer is known: smaller and lighter is safer
([prior work](docs/prior-work.md)). A communications satellite can shrink in every dimension.
A compute satellite cannot. Its solar array and radiator areas follow its power, so the area
exposed per gigawatt is the same whatever the size of the unit. What changes with unit size is:

| Changes with unit size | Favours |
|---|---|
| Chance that one hit ends a satellite, and how much compute dies with it | small units |
| Dead mass left in orbit per hit | small units |
| Compact body area per gigawatt, where break-ups start | large units |
| Number of bodies that can fail and stay in orbit | large units |
| Fixed mass per unit (bus, propulsion, links) | large units |

Which effect wins is a calculation, and its answer depends on inputs that are not public:
the fixed mass per unit, how the body grows with power, and whether a hit on the radiator ends
the satellite. They are explicit parameters here, never hidden constants.

## Reference point: SpaceX AI1

The baseline unit is SpaceX's AI1 satellite of the Starmind constellation, whose compute is an
NVIDIA Vera Rubin NVL72 system adapted for orbit ("Kyber Galaxy"). All figures, with sources,
dates and unresolved conflicts, are in
[`data/reference/starmind_ai1.yaml`](data/reference/starmind_ai1.yaml).

| Quantity | Value | Source |
|---|---|---|
| Compute power | 175 kW average, 250 kW peak (120 / 150 kW in June 2026) | SpaceX's Starmind page, read through its script file and two secondary pages |
| Solar array | 210 kW at 250 W/m² | SpaceX's Starmind page, read through its script file and two secondary pages |
| Radiator | 160 m² deployable liquid radiator, "redundant pumping loops" (110 m² in June 2026) | SpaceX's Starmind page, read through its script file and two secondary pages |
| Mass | 75 kW per tonne; 3,000 kg in SpaceX's own collision table | SpaceX's page; letter to the FCC, 29 May 2026 (read directly) |
| Filed envelope | arrays < 1500 m², radiator < 200 m², bus < 21 m², < 4000 kg, mean tumbling area 1129 m² | SpaceX letter to the FCC, 16 Sep 2026 (read directly) |
| Orbits | 1,000,000 satellites in six groups of shells at 550-585, 686-744 and 946-1,002 km; two planes per sun-synchronous shell | letter of 29 May 2026; FCC DA 26-1273 |
| Licence | debris plan accepted below 600 km only; a final plan is required before any satellite flies above | FCC DA 26-1273, 25 Nov 2026 (read directly) |
| Design life, radiator attitude, failure rate | not published | |

## Method in short

A source-sink model of the populations of each altitude shell, with the equations of
[MOCAT-pySSEM](https://pypi.org/project/pyssem/) (MIT ARCLab): kinetic collision rates, the
NASA Standard Breakup Model with fragments spread over neighbouring shells, drag, retirement.
Full description, inputs and limits: [`docs/method.md`](docs/method.md).

- **`src/leocc/core.py`** holds the equations in numpy. A 50-year scenario takes under a second
  and gives the same answer every time.
- **`src/leocc/sbm.py`** integrates the breakup model instead of sampling it.
- **`src/leocc/crossing.py`** says what happens to an object that flies through a thin plate:
  momentum shared with the punched-out disc, break-up, the new orbits of the pieces.
- **`src/leocc/design.py`** turns the compute power of a unit into mass, areas, body and plates,
  anchored on AI1.
- **`src/leocc/scenario.py`** adds a fleet to today's orbit (GCAT catalogue of 10 December 2026;
  1-10 cm objects from ESA's Space Environment Report 2026).

pySSEM itself is the reference, not the engine: with `rules="pyssem"` the core reproduces
pySSEM's derivatives to 3e-15, and the integrated fragment tables match pySSEM's random sampler
(`tests/test_against_pyssem.py`). The rules used for results differ from pySSEM in six
documented ways, the main one being that a satellite is a compact body inside thin plates
rather than one sphere.

## Repository layout

```
data/reference/   inputs under version control, each with its source
data/external/    downloaded catalogues (not committed; see its README)
src/leocc/        design.py, sbm.py, crossing.py, atmosphere.py, core.py, scenario.py,
                  page.py (the settings of the published page), pyssem_ref.py
scripts/          01 background from GCAT, 02 first cases, 03 unit-size sweep, 04 quick-look page,
                  05 comparison with Jing 2026, 07 comparison with Lewis 2026,
                  08 check against Starlink losses, 09 the filed plan against the ceiling,
                  10 robustness, 11 unmeasured inputs sampled together, 12 the Sun,
                  13 orbit planes and flux direction, 14 other operators,
                  15 comparison with the model of the /million page,
                  16-18 the runs and tables of the published page, 19 writes the docs
tests/            scaling checks; plate-crossing physics; the options (air, geometry);
                  comparison with pySSEM
docs/             method, prior work, evidence on impacts, comparison with the /million page
results/          outputs of the sweeps (JSON)
web/              build_page.py and page/: the source of https://starlitics.web.app/compute
```

## Running

```bash
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
# download the two GCAT files listed in data/external/README.md, then:
.venv/Scripts/python scripts/01_build_background.py
.venv/Scripts/python scripts/02_first_case.py
.venv/Scripts/python scripts/03_unit_size_sweep.py --workers 10   # about half an hour
.venv/Scripts/python scripts/05_benchmark_jing.py       # 07 and 08 likewise
.venv/Scripts/python scripts/13_flux_geometry.py        # orbit planes; needed by 16-18
.venv/Scripts/python scripts/16_page_grid.py 6          # the page's stored runs, about 20 minutes
.venv/Scripts/python scripts/17_page_tables.py 5
.venv/Scripts/python scripts/11_sample_unknowns.py --n 120 --workers 5 --atmosphere cycle
.venv/Scripts/python scripts/18_page_extras.py
.venv/Scripts/python scripts/19_write_docs.py           # docs/method.md 9-16, README results
.venv/Scripts/python web/build_page.py <site folder>    # the page, data.json, results.json
.venv/Scripts/python tests/test_against_pyssem.py       # needs pyssem
```

`pyssem` is published only as development builds and needs `seaborn`, which it does not declare;
`requirements.txt` pins both. Its bundled example does not run at present (the reference
population it downloads is no longer served), which `scripts/00_smoke_pyssem.py` records.

## Results

The write-up, with figures, an interactive replay of 1,224 stored runs and the list of what is not
known: **https://starlitics.web.app/compute**. Its numbers (the Sun as an 11-year cycle, the fleet on the filed orbits;
docs/method.md, section 16), ceilings in GW per 50 km layer at 175 kW per satellite:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline | 11.4 | 2.8 | 1.6 |
| Every unmeasured input at its unkind end | 1.0 | 0.17 | 0.07 |
| Every unmeasured input at its kind end | 46.2 | 15.7 | 12.4 |
| 120 mixes of the unmeasured inputs, 5th - 95th percentile | 1.8 - 12.6 | 0.31 - 2.4 | 0.11 - 0.79 |
| the same, median | 5.0 | 0.82 | 0.28 |
| Filed by SpaceX per 50 km of height, at 175 kW | 35.0 | 74.6 | 78.7 |
| Mixes in which the filed fleet fits | 0 of 120 | 0 of 120 | 0 of 120 |
| Baseline with units of 10 kW / 175 kW / 1 MW | 7.1 / 11.4 / 21.6 | 2.0 / 2.8 / 3.6 | 1.2 / 1.6 / 1.1 |

The percentiles are a spread over ranges of ignorance, each taken as flat; they are not
probabilities. Above 900 km the older model behind the Starlitics /million page, which lets
today's debris evolve, says that nothing fits (`docs/compare-million.md`).

### The earlier sweep by unit size (static air, even mixing; numbers superseded)

`results/unit_size_sweep.json`: 1 GW held for 50 years in the 550-600 km shell, units from
10 kW to 1 MW, 27 sets of assumptions, run before the Sun and the orbit planes were added.
Its ceilings at 550-600 km are about twice those of the table above. The shapes hold.

Baseline, 1 GW at 550-600 km:

| One satellite | 10 kW | 175 kW (AI1) | 1 MW |
|---|---|---|---|
| Satellites | 100,000 | 5,714 | 1,000 |
| Chance per year that debris ends a satellite | 0.04% | 0.46% | 2.3% |
| Fleet bodies broken up per century | 61 | 2.4 | 0.27 |
| Launched per year, of which to replace debris losses | 2,671 t, 5 t | 2,725 t, 61 t | 2,962 t, 310 t |
| Most power the shell holds before debris runs away | 11 GW | 24.5 GW | 47 GW |

- **Size.** Small units lose less to debris; large units break up less often and let the shell
  hold more. The launch mass is set by the five-year replacement, not by debris. The advantage
  of large units rests on the body growing slower than the power: if it grows in step, the
  ceiling is flat (21-28 GW at every size).
- **What moves the ceiling at AI1's size** (24.5 GW): fragments per break-up 3.5 times higher,
  6.5 GW; panels that do not slow debris, 8 GW; objects meeting at 13.6 km/s, 12 GW; half of
  the fragments under 10 kg catalogued, 13 GW; nearly all, 45 GW. Service life and the
  radiator's attitude hardly move it.
- **The radiator's attitude moves the losses instead:** 0.11% of satellites per year if it lies
  edge-on to the debris, 0.69% if it stands across the direction of flight. Both fit Musk's
  "knife-edge to the Sun".
- **Altitude:** 7.7 GW at 650-700 km, 4.6 GW at 700-750 km, 2.0 GW at 800-850 km, 1.6 GW at
  950-1,000 km. Higher up a dead satellite stays for decades.

How firm these ceilings are (docs/method.md, sections 10 to 15). Each row moves one thing the
sweep held fixed, except the sampled rows, which move all the unmeasured inputs at once.
Ceilings in GW at 175 kW per satellite:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline of the sweep | 24.5 | 4.6 | 1.6 |
| Definition of "runs away", disposal record, where fragments go | 16.1 - 25.9 | 2.1 - 4.8 | 0.31 - 2.0 |
| The Sun as an 11-year cycle (the sweep's static air equals a fairly active Sun) | 14.2 | 3.4 | 1.5 |
| The Sun quiet throughout - active throughout | 5.8 - 30.3 | 1.7 - 6.1 | 1.3 - 1.8 |
| Fleet all sun-synchronous - all at 30 deg, against the catalogue's inclinations | 15.6 - 30.8 | 2.9 - 5.9 | 1.2 - 2.1 |
| Other operators build everything they hold a licence for | 24.1 | 4.6 | 1.6 |
| Sun as over a cycle and the filed mix of orbits together | 11.5 | 2.6 | 1.5 |
| Unmeasured inputs sampled together, Sun as over a cycle: 5th - 95th percentile of 120 draws | 1.8 - 12.6 | 0.31 - 2.4 | 0.11 - 0.79 |
| the same, median | 5.0 | 0.82 | 0.28 |
| Power SpaceX has filed per 50 km, at 175 kW | 35.0 | 74.6 | 78.7 |
| Draws in which the filed power fits | 0 of 120 | 0 of 120 | 0 of 120 |

The percentiles are the spread over ranges of ignorance, each taken as flat; they are not
probabilities. The three bands filled at once hold 0.66 of their separate ceilings. The trend
with size holds at 550-600 km with the Sun as over a cycle and the filed orbits (7.1 GW of
10 kW units, 11.5 GW of 175 kW units, 25.4 GW of 1 MW units), weakens at 700-750 km
(1.8, 2.6, 3.2 GW) and is absent at 950-1,000 km (1.2, 1.5, 1.1 GW). If the applications pending at
the FCC were all built (385,437 more satellites, most of them other compute constellations,
counted as satellites of today's kind), the model passes the runaway line in year 45 with
no Starmind at all.

In this model the filed power is above the ceiling in all three bands: it fits in none of the 120 draws. In the lowest band it fits only with every unmeasured input at its kind end at once (46.2 GW); in the two upper bands the filed power is then still 4.8 and 6.3 times what they hold. The FCC has
accepted the debris plan for the lowest band only, and Lewis (2026) finds Starmind above his
runaway threshold. These are scenario outputs of one model with a well-mixed shell, not a
forecast.

Against the older model behind the Starlitics /million page (`docs/compare-million.md`): with
the Sun matched the two agree within a factor of about three at 550-600 km, differ by a
factor of 2 to 18 at 700-750 km, and by two to three orders of magnitude at 950-1,000 km,
where the page lets today's debris evolve and finds it close to growing by itself.

## Roadmap

1. Today's debris left to evolve instead of held steady, to settle the disagreement with the
   /million page near 1,000 km.
2. Inclination families inside the model, so that a fleet's own fragments stay near its
   inclination.
3. Catalogue completeness by fragment size, and new fragments apart from old ones.
4. The unit-size sweep of `scripts/03` (27 sets of assumptions) rerun on the published baseline.
5. Today's satellites as body and array.

## Data and licences

- GCAT, J. McDowell, planet4589.org/space/gcat, CC-BY 4.0 (derived table in `data/reference/`).
- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report).
- NRLMSISE-00 (Picone et al. 2002), orbit-mean densities by F10.7 and height, computed with the
  port used on the Starlitics site (`data/reference/nrlmsise00_orbit_mean.json`).
- Other operators' constellations: FCC orders and applications, ITU filings as reported, and
  J. McDowell's constellation pages; sources per row in
  `data/reference/other_constellations_2026-12.json`.
- Code: MIT (see `LICENSE`). Text and derived tables: CC-BY 4.0.

## Author

Marcin Gofryk. A personal, unfunded project related to [Starlitics](https://starlitics.web.app).
