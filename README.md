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

> **Working paper, 14 December 2026.** The 30× threshold is a finite stress test.
> It does not diagnose a self-sustaining cascade or certify safety. Only the compatibility
> mode has been checked against pySSEM at machine precision. The production rules differ.
> Radiator study: https://starlitics.web.app/compute/radiator, with [notes in Polish](docs/radiator-roll-pl.md).

## Paired experiment

At a target of 1 GW, compare the mean number of extra fragments across 300–1,100 km
against an otherwise identical run without a compute fleet. For 550–600 km, changing
from 10 kW to 1 MW units reduces this mean from 8,366 to 1,674 in the baseline, while
mean capacity lost to collisions rises from 0.39 to 22.83 MW/year. Online power averages
945 and 940 MW respectively, including deployment. These are model outputs.

At 700–750 km the ordering of the endpoints reverses if body area grows linearly with
power. Both mass grids show that reversal. At 950–1,000 km the endpoint ordering changes
with mass resolution alone. Neither grid establishes convergence.

Scripts 20 and 21 use the committed inputs. They write annual counts and integrated
comparisons to `results/paired_runs.json` and `results/mass_resolution.json`.
The site builder also needs the earlier result files, included in this repository.

## Why the question is open

Several studies find advantages for small communications satellites
([prior work](docs/prior-work.md)). Here we assume fixed solar and radiator area per
gigawatt. With this choice the trade-offs include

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
                  16-18 the runs and tables of the published page, 19 writes the docs,
                  20-21 two fleets at 1 GW with matched controls, and on a finer mass grid,
                  22-23 the radiator study, 24-25 yearly counts and directions drawn on the pages
tests/            scaling checks; plate-crossing physics; the options (air, geometry);
                  comparison with pySSEM
docs/             method, prior work, evidence on impacts, comparison with the /million page
results/          outputs of the sweeps (JSON)
web/              build_page.py builds both pages from page/: https://starlitics.web.app/compute
                  (finding.py draws its upper half) and /compute/radiator (build_radiator.py)
```

## Running

```bash
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
# For a local rebuild with the supplied data, skip to web/build_page.py.
# To repeat the new experiment with these inputs, start with script 20.
# For the full pipeline obtain the dated GCAT files listed in data/external/README.md.
.venv/Scripts/python scripts/01_build_background.py
.venv/Scripts/python scripts/02_first_case.py
.venv/Scripts/python scripts/03_unit_size_sweep.py --workers 10   # about half an hour
.venv/Scripts/python scripts/05_benchmark_jing.py       # 07 and 08 likewise
.venv/Scripts/python scripts/13_flux_geometry.py        # orbit planes; needed by 16-18
.venv/Scripts/python scripts/16_page_grid.py 6          # the page's stored runs, about 20 minutes
.venv/Scripts/python scripts/17_page_tables.py 5
.venv/Scripts/python scripts/11_sample_unknowns.py --n 120 --workers 5 --atmosphere cycle
.venv/Scripts/python scripts/18_page_extras.py
.venv/Scripts/python scripts/19_write_docs.py           # update the historical tables
.venv/Scripts/python scripts/20_paired_runs.py 4        # 1 GW and matched controls
.venv/Scripts/python scripts/21_mass_resolution.py      # after 20
.venv/Scripts/python scripts/22_radiator_roll.py        # the radiator study
.venv/Scripts/python scripts/24_finding_runs.py 5       # yearly counts for the opening of the page
.venv/Scripts/python scripts/25_radiator_stream.py      # directions of debris, after 22
.venv/Scripts/python web/build_page.py <site folder>    # both pages and their result files
.venv/Scripts/python tests/test_against_pyssem.py       # needs pyssem
```

`pyssem` is published only as development builds and needs `seaborn`, which it does not declare;
`requirements.txt` pins both. Its bundled example does not run at present (the reference
population it downloads is no longer served), which `scripts/00_smoke_pyssem.py` records.

## Results

The write-up, with figures, an interactive replay of 1,224 stored runs and the list of what is not
known: **https://starlitics.web.app/compute**. Its numbers (the Sun as an 11-year cycle, a 50/50 approximation to the inclination mix;
docs/method.md, section 16), ceilings in GW per 50 km layer at 175 kW per satellite:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline | 11.4 | 2.8 | 1.6 |
| Unkind preset | 1.0 | 0.17 | 0.07 |
| Kind preset | 46.2 | 15.7 | 12.4 |
| 120 mixes of the unmeasured inputs, 5th - 95th percentile | 1.8 - 12.6 | 0.31 - 2.4 | 0.11 - 0.79 |
| the same, median | 5.0 | 0.82 | 0.28 |
| Reference from separate group maxima per 50 km, at 175 kW | 35.0 | 74.6 | 78.7 |
| Trials below 30× at reference power | 0 of 120 | 0 of 120 | 0 of 120 |
| Baseline with units of 10 kW / 175 kW / 1 MW | 7.1 / 11.4 / 21.6 | 2.0 / 2.8 / 3.6 | 1.2 / 1.6 / 1.1 |

The six group maxima sum to 1,198,120 against a combined cap of 1,000,000.
Each reference tests a separate pair at 175 kW per satellite scaled by 50 / max(50, width in km).
The draws use one inclination group each and a log-uniform stripping coefficient.
Zero successes in this sample do not rule out other settings. At 35 GW the Kind preset
with disposal success reduced to 99% still finishes below 30×.
The higher layers remain uncertain ([comparison](docs/compare-million.md)).

The historical static-atmosphere sweep is in `results/unit_size_sweep.json`.
See [method](docs/method.md) for its settings. It predates the solar cycle and geometry corrections.

## Roadmap

1. Extend the upper boundary and compare background balancing choices near 1,000 km.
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
