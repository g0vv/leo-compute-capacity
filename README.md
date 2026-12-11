# leo-compute-capacity

**How large should a compute satellite be, so that a given amount of computing power in low
Earth orbit costs the orbit as little as possible over decades of replacement and upgrades?**

Proposals for data centres in orbit are counted in satellites (up to a million) and in
gigawatts. Debris models count satellites. This project connects the two: it takes the average
compute power of one satellite as the design variable and follows what a fleet of a given total
power does to its altitude shell, including the satellites it loses, the launches needed to keep
it whole and the debris it leaves.

> **Status (11 December 2026): early.** The equations are verified against MOCAT-pySSEM to
> machine precision, and the break-up rate of satellite bodies agrees with Jing (2026) to within
> the spread of both. The ceilings of power per shell are a first run and rest on assumed
> inputs. At the density of the one published fleet scenario (Jing 2026) this model runs away
> within years where that study finds a mild rise; the difference is traced to the fleet's dead
> satellites and is not reconciled (docs/method.md, section 5). Nothing here should be quoted
> as a finding.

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
| Compute power | 175 kW average, 250 kW peak (120 / 150 kW in June 2026) | SpaceX page, via secondary pages |
| Solar array | 210 kW at 250 W/m² | SpaceX page, via secondary pages |
| Radiator | 160 m² deployable liquid radiator (110 m² in June 2026) | SpaceX page, via secondary pages |
| Mass | 75 kW per tonne | SpaceX page, via secondary pages |
| Filed envelope | arrays < 1500 m², radiator < 200 m², bus < 21 m², < 4000 kg, mean tumbling area 1129 m² | SpaceX letter to the FCC, 16 Sep 2026 (read directly) |
| Design life, radiator attitude, failure rate | not published | |

## Method in short

A source-sink model of the populations of each altitude shell, with the equations of
[MOCAT-pySSEM](https://pypi.org/project/pyssem/) (MIT ARCLab): kinetic collision rates, the
NASA Standard Breakup Model with fragments spread over neighbouring shells, drag, retirement.
Full description, inputs and limits: [`docs/method.md`](docs/method.md).

- **`src/leocc/core.py`** holds the equations in numpy. A 50-year scenario takes under a second
  and gives the same answer every time.
- **`src/leocc/sbm.py`** integrates the breakup model instead of sampling it.
- **`src/leocc/design.py`** turns the compute power of a unit into mass, areas, body and plates,
  anchored on AI1.
- **`src/leocc/scenario.py`** adds a fleet to today's orbit (GCAT catalogue of 10 December 2026;
  1-10 cm objects from ESA's Space Environment Report 2026).

pySSEM itself is the reference, not the engine: with `rules="pyssem"` the core reproduces
pySSEM's derivatives to 3e-15, and the integrated fragment tables match pySSEM's random sampler
(`tests/test_against_pyssem.py`). The rules used for results differ from pySSEM in five
documented ways, the main one being that a satellite is a compact body inside thin plates
rather than one sphere.

## Repository layout

```
data/reference/   inputs under version control, each with its source
data/external/    downloaded catalogues (not committed; see its README)
src/leocc/        design.py, sbm.py, core.py, scenario.py, pyssem_ref.py
scripts/          01 background from GCAT, 02 first cases, 03 unit-size sweep, 04 quick-look page,
                  05 comparison with Jing 2026, 06 plate rule against altitude
tests/            scaling checks; comparison with pySSEM
docs/             method, prior work
results/          outputs of the sweeps (JSON)
web/              pages generated from results/
```

## Running

```bash
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
# download the two GCAT files listed in data/external/README.md, then:
.venv/Scripts/python scripts/01_build_background.py
.venv/Scripts/python scripts/02_first_case.py
.venv/Scripts/python scripts/03_unit_size_sweep.py      # about half an hour on 8 workers
.venv/Scripts/python scripts/04_quicklook.py            # writes web/quicklook.html
.venv/Scripts/python tests/test_against_pyssem.py       # needs pyssem
```

`pyssem` is published only as development builds and needs `seaborn`, which it does not declare;
`requirements.txt` pins both. Its bundled example does not run at present (the reference
population it downloads is no longer served), which `scripts/00_smoke_pyssem.py` records.

## First run

`results/unit_size_sweep.json`, shown by `web/quicklook.html`: 1 GW held for 50 years in the
550-600 km shell, units from 10 kW to 1 MW, fifteen sets of assumptions.

- The yearly chance that debris ends a satellite grows with its size: 0.07% for 10 kW units,
  0.5% for a unit of AI1's size, 2.4% for 1 MW units (a hit on the radiator counted as fatal).
- Break-ups of fleet bodies go the other way: 40 per century with 10 kW units, about 1 with AI1's.
- The power one shell holds before debris runs away peaks at 50 kW (3.1 GW) and is 2.7 GW at
  AI1's size. A unit of AI1's size is within 15% of the best size in 12 of the 15 sets.
- What a small impact on a panel leaves behind moves that ceiling from 0.7 to 6 GW; altitude
  moves it more (0.2 GW at 700-750 km).
- What tips a shell is the fleet's own dead satellites: disabled by small debris, unable to
  dodge, and counted as breaking up when a body crosses a panel at 10 km/s.

These are outputs of an unvalidated model, listed to show what it produces.

## Roadmap

1. Reconcile the dense-fleet case with Jing 2026 (how disabled satellites are treated there,
   relative speed inside one fleet); then benchmark against Lewis 2026 critical sizes.
2. Replace the three plate rules by one rule supported by impact tests, or show that none exists.
3. Directional debris flux and orbit planes for the licensed Starmind shells.
4. Document: the question, the method, the results with their uncertainty.
5. Interactive page that replays the computed scenarios by configuration.

## Data and licences

- GCAT, J. McDowell, planet4589.org/space/gcat, CC-BY 4.0 (derived table in `data/reference/`).
- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report).
- Code: MIT (see `LICENSE`). Text and derived tables: CC-BY 4.0.

## Author

Marcin Gofryk. A personal, unfunded project related to [Starlitics](https://starlitics.web.app).
