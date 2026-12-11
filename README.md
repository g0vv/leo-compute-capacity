# leo-compute-capacity

**How large should a compute satellite be, so that a given amount of computing power in low
Earth orbit costs the orbit as little as possible over decades of replacement and upgrades?**

Proposals for data centres in orbit are counted in satellites (up to a million) and in
gigawatts. Debris models count satellites. This project connects the two: it takes the average
compute power of one satellite as the design variable and follows what a fleet of a given total
power does to its altitude shell, including the satellites it loses, the launches needed to keep
it whole and the debris it leaves.

> **Status (11 December 2026): early.** The engine runs end to end; no result here has been
> checked against an independent model yet. Nothing in this repository should be quoted as a finding.

## Why the question is open

For communications satellites the answer is known: smaller and lighter is safer
([prior work](docs/prior-work.md)). A communications satellite can shrink in every dimension.
A compute satellite cannot. Its solar array and radiator areas follow its power, so the area
exposed per gigawatt is the same whatever the size of the unit. What changes with unit size is:

| Scales with unit size | Direction |
|---|---|
| Fragments per breakup (NASA model: about mass^0.75) | favours small units |
| Number of bodies that can fail and stay in orbit | favours large units, if failures are per unit |
| Fixed mass per unit (bus, propulsion, links) | favours large units |
| Share of the cross-section whose hit ends the satellite | depends on the body and on how the radiator is flown |
| Launches per year to refresh the hardware | set by the lifetime, not by the size |

Which effect wins is a calculation, and its answer depends on three inputs that are not public:
the fixed mass per unit, the failure rate as a function of size, and the attitude of the radiator.
They are explicit parameters here, never hidden constants.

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

## Method

**Engine.** [MOCAT-pySSEM](https://pypi.org/project/pyssem/) (MIT ARCLab, MIT licence): source-sink
equations per altitude shell, collision rates between species, the NASA Standard Breakup Model
with fragment spreading, drag and post-mission disposal. Used unchanged except for the three
points below, all in [`src/leocc/engine.py`](src/leocc/engine.py).

1. **Starting population and launches are supplied here.** pySSEM's reference launch file is
   fetched from a shared drive that no longer serves it. Objects of 10 cm and more come from
   GCAT (10 December 2026); objects of 1 to 10 cm from ESA's Space Environment Report 2026.
2. **A lethal share of the cross-section.** In pySSEM any hit removes the satellite. Here a hit
   by untrackable debris disables the satellite only if it strikes the body or the radiator,
   and a disabled satellite stays in orbit as a derelict.
3. **Fleets are held at their target size**, so the launches that replace losses are an output.

**Compute layer.** [`src/leocc/design.py`](src/leocc/design.py) turns the compute power of a
unit into mass, areas and lethal share, anchored on AI1.

**Known limits.** One impact speed for all encounters; a static atmosphere (no solar cycle);
spherical cross-sections; no orbit-plane geometry; active satellites of today are all given the
size of a Starlink. Each is a candidate explanation whenever this model disagrees with another.

## Repository layout

```
data/reference/   inputs kept under version control, each with its source
data/external/    downloaded catalogues (not committed; see its README)
src/leocc/        design.py (power -> spacecraft), engine.py (pySSEM layer), scenario.py
scripts/          numbered steps: 00 smoke test, 01 background, 02 first case
docs/             prior work, method notes
results/          outputs of the sweeps (JSON)
```

## Running

```bash
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
# download the two GCAT files listed in data/external/README.md, then:
.venv/Scripts/python scripts/01_build_background.py
.venv/Scripts/python scripts/02_first_case.py
```

`pyssem` is published only as development builds and needs `seaborn`, which it does not declare;
`requirements.txt` pins both.

## Roadmap

1. Benchmark against one published scenario (Lewis 2026 critical sizes; Jing 2026 fleet case).
2. Sweep unit size at fixed total power, per shell, with lifetime, fixed mass and radiator attitude as parameters.
3. Document: the question, the method, the results with their uncertainty.
4. Interactive page that replays the computed scenarios by configuration.

## Data and licences

- GCAT, J. McDowell, planet4589.org/space/gcat, CC-BY 4.0 (derived table in `data/reference/`).
- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report).
- Code: MIT (see `LICENSE`). Text and derived tables: CC-BY 4.0.

## Author

Marcin Gofryk. A personal, unfunded project related to [Starlitics](https://starlitics.web.app).
