# leo-compute-capacity

**How large should a compute satellite be, so that a given amount of computing power in low
Earth orbit costs the orbit as little as possible over decades of replacement and upgrades?**

Proposals for data centres in orbit are counted in satellites (up to a million) and in
gigawatts. Debris models count satellites. This project connects the two: it takes the average
compute power of one satellite as the design variable and follows what a fleet of a given total
power does to its altitude shell, including the satellites it loses, the launches needed to keep
it whole and the debris it leaves.

> **Status (11 December 2026): early.** The equations are verified against MOCAT-pySSEM to
> machine precision. The results have been checked against two published models (Jing 2026,
> Lewis 2026) and against the Starlink losses of 2025-2026: given Jing's assumptions the model
> reproduces his fleet case within a factor of two, its critical constellation sizes are 1.1 to
> 2.4 times Lewis's, and the observed losses fit if only a hit on the bus ends a satellite
> (docs/method.md, section 5). Three inputs that decide the result have never been measured
> (section 8), so the numbers below are scenarios, not findings.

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
src/leocc/        design.py, sbm.py, crossing.py, core.py, scenario.py, pyssem_ref.py
scripts/          01 background from GCAT, 02 first cases, 03 unit-size sweep, 04 quick-look page,
                  05 comparison with Jing 2026, 07 comparison with Lewis 2026,
                  08 check against Starlink losses
tests/            scaling checks; plate-crossing physics; comparison with pySSEM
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
.venv/Scripts/python scripts/03_unit_size_sweep.py --workers 10   # about half an hour
.venv/Scripts/python scripts/04_quicklook.py            # writes web/quicklook.html
.venv/Scripts/python scripts/05_benchmark_jing.py       # 07 and 08 likewise
.venv/Scripts/python tests/test_against_pyssem.py       # needs pyssem
```

`pyssem` is published only as development builds and needs `seaborn`, which it does not declare;
`requirements.txt` pins both. Its bundled example does not run at present (the reference
population it downloads is no longer served), which `scripts/00_smoke_pyssem.py` records.

## Results of the second run

`results/unit_size_sweep.json`, shown by `web/quicklook.html`: 1 GW held for 50 years in the
550-600 km shell, units from 10 kW to 1 MW, 27 sets of assumptions. The first run (ceilings of
2-3 GW) is withdrawn; docs/method.md, section 5.1, lists what was wrong with it.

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

What SpaceX has filed, at 175 kW per satellite, against the ceiling of the nearest shell
(`scripts/09_plan_against_ceiling.py`). "Kind" and "unkind" set every unmeasured input to one
end at once; they are bounds.

| Band | Satellites filed | Power filed | Ceiling, baseline | Every unknown kind | Every unknown unkind |
|---|---|---|---|---|---|
| 550-585 km | 199,880 | 35 GW | 24.5 GW | 109 GW | 1.4 GW |
| 686-744 km | 494,610 | 87 GW | 4.6 GW | 24.5 GW | 0.23 GW |
| 946-1,002 km | 503,630 | 88 GW | 1.6 GW | 10 GW | 0.09 GW |

How firm these ceilings are (`scripts/10_robustness.py`, docs/method.md section 10): at
550-600 km the baseline ceiling stays between 16 and 26 GW when the definition of "runs
away", the disposal record or the rule for where fragments go is changed; at 700-750 km it
ranges from 2.1 to 4.8 GW and at 950-1,000 km from 0.3 to 2.0 GW, the low ends coming from a
200-year horizon. The three bands filled at once hold 0.66 of their separate ceilings.

In this model the lowest band fits or not depending on inputs nobody has measured. The two
upper bands exceed the ceiling 3 and 8 times over with every unknown set in their favour. The
FCC has accepted the debris plan for the lowest band only, and Lewis (2026) finds Starmind
above his runaway threshold. These are scenario outputs of one model with a well-mixed shell,
not a forecast.

## Roadmap

1. Catalogue completeness by fragment size, and new fragments apart from old ones.
2. Orbit planes and the direction of the debris flux for the filed shells.
3. The plate relations sampled over their ranges, with the spread reported; a stability
   criterion beside the 50-year rule.
4. Today's satellites as body and array.
5. Document: the question, the method, the results with their uncertainty.
6. Interactive page that replays the computed scenarios by configuration.

## Data and licences

- GCAT, J. McDowell, planet4589.org/space/gcat, CC-BY 4.0 (derived table in `data/reference/`).
- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report).
- Code: MIT (see `LICENSE`). Text and derived tables: CC-BY 4.0.

## Author

Marcin Gofryk. A personal, unfunded project related to [Starlitics](https://starlitics.web.app).
