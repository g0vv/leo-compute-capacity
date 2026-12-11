# Method

Status: 11 December 2026. The equations are verified against MOCAT-pySSEM (section 4). The
results have been compared with two published models and with the Starlink losses of 2025-2026
(section 5). Several inputs that decide the result have never been measured (section 8).
The published numbers are those of section 16 (https://starlitics.web.app/compute); sections 2
to 10 describe the model and an earlier sweep with static air and even mixing.

## 1. The question

A given compute power in orbit can be built from many small satellites or few large ones.
The solar array and the radiator follow the power, so the area per gigawatt is the same
either way. What changes with the size of the unit is how much of it is compact body, how
much dies with one hit, how many bodies can fail, and how much mass breaks up at once.
The model follows a fleet of fixed total power for 50 years and counts what it loses,
what must be launched to keep it whole and what debris it leaves.

## 2. The model

Populations `N[s, k]` of species `s` in altitude shell `k` (16 shells of 50 km, 300-1100 km):

    dN/dt = sources + launches + drag in from above - drag out below - retirement
            - objects lost in collisions + what collisions make

**Species.** The fleet and its dead satellites; today's active satellites (held at today's
numbers) and their dead; dead payloads; rocket bodies; fragments in twelve classes by mass.

**Collisions.** Two species meet in a shell at the kinetic rate
`cross-section x relative speed x N1 x N2 / shell volume`. The relative speed is 10 km/s;
satellites of the fleet can be given a speed of their own (`v_fleet_kms`), lower if they share
one orbit plane. A satellite that can manoeuvre avoids 99% of collisions with catalogued
objects (Lewis 2026: manoeuvres leave 1% of the rate). Of the fragments of tracked size under
10 kg, 80% are taken as catalogued (Jing 2026 brackets this at 50-95%).

**Break-up.** NASA Standard Breakup Model (Johnson et al. 2001): the number of fragments
larger than `d` is `0.1 M^0.75 d^-1.71`; a collision is catastrophic when the lighter object
brings 40 J per gram of the heavier one; otherwise it craters, `M = m v^2` (v in km/s).
`src/leocc/sbm.py` integrates these formulas instead of sampling them. Area-to-mass ratios
follow the model's own law for each size: the small-fragment branch below 8 cm, the two-mode
law above 11 cm, a bridge between. A fragment of 1 cm then weighs 0.11 g.

**The smallest piece followed weighs 1.47 g**, an aluminium sphere of 1 cm. That is the
1 cm object of ESA's MASTER model, from which the starting count of 1-10 cm objects comes
(Jing 2026 uses the same threshold). Lighter pieces are made but not followed: counting them
would set new debris against a start that leaves them out.

**Drag.** `da/dt = -rho * (Cd A/m) * sqrt(mu a)`, static exponential atmosphere
(Vallado, Table 8-4), `Cd = 2.2`. Active satellites hold their altitude.

**Retirement.** Active satellites leave after their service life; 99% are removed from orbit,
1% stay dead in orbit (Lewis 2026 uses the same two figures).

**Launches.** Each fleet is launched to stay at its target size, so replacement of losses
is an output.

**Sources.** Constant sources hold today's populations in balance (`sources="steady"`, as in
Jing 2026). Without them today's debris decays in the model, because nothing but the modelled
collisions feeds it: no explosions, no launches. A result is therefore what the fleet changes,
not a forecast of the orbit. With no fleet the fragment count ends 50 years at 1.004 times today's.

**Start.** Intact objects per shell from GCAT (10 December 2026): 14,567 active satellites,
1,196 dead payloads, 842 rocket bodies. Fragments from the MASTER reference population in
ESA's Space Environment Report 2026: about 11,000 of 10 cm or more (the GCAT catalogue holds
7,904 of them) and about 181,000 of 1-10 cm.

## 3. What a collision does (`rules="components"`)

A compute satellite is a compact body inside thin plates (array, radiator). Its mean
cross-section is split into the body and a ring of plates around it.

| What is hit | By what | Outcome |
|---|---|---|
| Body | object heavy enough for 40 J/g | both break up; fragments from both masses |
| Body | lighter fragment | fragment destroyed, crater fragments; the satellite ends, and stays in orbit uncontrolled in a share `body_hit_uncontrolled` of cases (1.0 in the baseline) |
| Plate | debris fragment | the fragment punches a disc out of the plate and is slowed with it; see below. If the plate is radiator (`plate_lethal_share` of plate hits), the satellite ends, under control unless `radiator_hit_uncontrolled` |
| Plate | body of an intact object (satellite, rocket body) | the object loses a share `strip` of its mass to fragments and moves on, slowed; the satellite that owns the plate ends, uncontrolled |

**A fragment through a plate** (`plate_rule="momentum"`, `src/leocc/crossing.py`). The
relations are those of Jing (2026, Methods and Supplementary Notes 3-4) at the middle of the
ranges sampled there:

- The fragment punches out a disc of its own size (hole factor 1: Hoerz et al. 1995 and
  Tanaka and Tochizawa 2003 measure hole = projectile on thin sheets).
- Fragment and disc share momentum. With `chi` = disc mass / fragment mass and
  `beta = chi / (1 + chi)`, the common centre of mass moves at
  `sqrt(v_circular^2 - beta (1 - beta) v_rel^2)`. For the plates of a 175 kW unit (2.96 kg/m2
  in the path) a fragment of 1-10 cm loses 1.4-1.9 km/s at 10 km/s.
- The fragment breaks up if the plate mass in its path exceeds `1.5 (1.436 / v)^3` of its own
  (Piekutowski, NASA CR-4707). The largest remnant and the smaller pieces follow the same
  tests; the disc becomes flakes.
- Pieces spread at 100-1,500 m/s around the slowed centre of mass. Each is placed on its new
  orbit; a perigee below 180 km counts as re-entry.

The outcome: nearly every fragment of 1-10 cm that crosses a plate re-enters. The plates of a
fleet remove small debris. This is Jing's finding and the model reproduces his figures
(`tests/test_crossing.py`).

**An intact object through a plate.** The plate in its path is about 1-3% of its mass, so it
loses 170-370 m/s and stays in orbit lower down, or re-enters from the lowest shells. How much
of it the crossing strips off has not been measured by anyone. `strip` is that share for a
sheet of 0.5 kg/m2, scaled with the sheet's mass (1% in the baseline, which is 5.9% for the
plates above; Jing scans 0 to 100%). `momentum` says whether the whole object is slowed or
only what was stripped.

Older rules are kept for comparison (`plate_rule` = `"thin"`, `"shatter"`, `"none"`,
`"thick"`): none of them slows the impactor.

Objects without plates (rocket bodies, dead payloads, fragments, today's active satellites)
are compact: only the body rows apply. Today's active satellites are given the cross-section
of a Starlink's bus, not of its arrays (section 5.3).

## 4. Verification against pySSEM

`rules="pyssem"` reproduces pySSEM (0.1.dev465). `tests/test_against_pyssem.py`:

| Check | Result |
|---|---|
| Derivatives of every population, random states, 6 species x 8 shells | largest difference 3e-15 of the largest derivative (5 trials) |
| Fragments per mass class, integrated against pySSEM's sampler (40 runs) | 7453.7 against 7453.9; 813.6 against 814.3; 46.7 against 45.9 |
| Share of fragments by shell offset | equal to three decimals |

With the integrated tables pySSEM builds this case in 10-30 s. With its own sampler, a first
case of 10 species and 16 shells counted down to 1 cm needed two and a half minutes for the
first 5 of its 55 pairs of species, and was stopped there.

## 5. Checks against published work and against events

### 5.1 Jing (2026): a fleet of 88,000 compute satellites

Jing puts 20 GW (88,000 satellites of 227 kW) in a shell 100 km thick and finds 10.5 to 26.2
break-ups of satellite bodies in 15 years and 1.4 to 1.9 times today's dangerous untracked
debris. `scripts/05_benchmark_jing.py` runs the same density (10 GW in one 50 km shell).

| | 550 km | 650 km | 850 km | 1,000 km |
|---|---|---|---|---|
| Jing: body break-ups in 15 years | 10.5 | 12.5 | 26.2 | 11.6 |
| This model with Jing's assumptions, 95% of fragments under 10 kg catalogued | 7.3 | 8.3 | 15.4 | 12.6 |
| same, 80% | 12.9 | 18.8 | 93.0 | 53.5 |
| same, 50% | 39.2 | 124.9 | runaway, year 12 | runaway, year 14 |
| This model's baseline (dead satellites allowed, 80%) | 13.9 | 23.6 | runaway, year 12 | runaway, year 12 |
| Untracked debris in the shell after 15 years, Jing's assumptions at 95% | x1.22 | x1.28 | x1.02 | x1.19 |

With Jing's assumptions and a nearly complete catalogue the two models agree within a factor
of two at every altitude. They are independent in their fluxes (directional MASTER-8 there, a
well-mixed shell here) and share the crossing physics.

Jing's fleet stays tame because of two assumptions, neither of which he varies:

1. **No satellite of the fleet ever dies in place.** He names this as a limit: "a structure
   that fails without disposal would itself become a target that cannot avoid anything". Here
   a hit on the bus leaves a dead satellite of three tonnes that cannot dodge. Below 600 km it
   falls within a few years and changes little. At 850 km and above it stays for centuries;
   after 12 years the fleet has 10,000 of them and runs away.
2. **Every fragment the fleet makes is catalogued at once.** Here new fragments are catalogued
   in the same share as old ones. A break-up of a three-tonne satellite makes about 150 pieces
   of 2 kg or more, heavy enough to break up another (2.4 kg at 10 km/s). If one in five of
   them cannot be avoided, the chain feeds itself at 850 km: 93 break-ups in 15 years instead
   of 15, and still rising.

The earlier version of this model disagreed with Jing far more (runaway in 4 to 7 years at
600-850 km). Five causes were found and removed: no momentum exchange at plates; a body through
a plate counted as a complete break-up; fragments counted from 0.1 g against a start counted
from 1.47 g, with the wrong area-to-mass law below 8 cm; no sources to hold today's population;
and a comparison made at 4 GW per shell when Jing's density is 10 GW.

### 5.2 Lewis (2026): critical size of a constellation

Lewis gives the number of satellites at which a constellation alone in orbit starts a runaway
(Kessler and Anz-Meador's criterion): at 700 km, 16,824 for a satellite like a Starlink and
40,272 for one like a Kuiper. `scripts/07_benchmark_lewis.py` finds the size at which the
fragment population of this model starts to grow (largest eigenvalue of the linearised
equations turns positive).

| Settings | Starlink-like | Kuiper-like |
|---|---|---|
| Lewis 2026 | 16,824 | 40,272 |
| This model, Lewis's settings (10 km bins, 7.5 km/s) | 40,625 (2.4 times) | 92,097 (2.3 times) |
| This model, its own settings (50 km shells, 10 km/s) | 19,805 (1.2 times) | 44,871 (1.1 times) |

Same order, and this model is the less pessimistic of the two. The models share nothing but
the breakup model: Lewis counts 112 lethal fragments per break-up and uses CIRA-72.

### 5.3 Starlink losses, 2025-2026

In 17,750 satellite-years SpaceX lost five Starlinks suddenly and attributed none to debris
(`data/reference/starlink_losses_2025_2026.yaml`). `scripts/08_check_starlink_losses.py`:

| If a hit by 1 cm or more ends a Starlink when it lands on | Losses expected | Chance of seeing none |
|---|---|---|
| any part of it (37 m2) | 23.0 | 0.0% |
| the bus (3.6 m2) | 2.2 | 11% |

Zero seen allows at most 4.9 m2 of lethal area per Starlink (95%). A hit on an array does not
end a satellite; the model treats arrays that way, and today's satellites are given the bus
cross-section. The observation cannot yet say whether every hit on a bus ends the satellite:
2.2 expected against none seen is not a contradiction. Damage that leads to an early planned
de-orbit is not visible in public data.

## 6. Differences from pySSEM in the rules used for results

1. Body and plates, and what survives a hit (section 3). pySSEM removes both objects in
   every collision, whatever their masses.
2. Collisions inside one species are counted once per pair. pySSEM counts `N^2`.
3. Fragments are made at the rate of the shell where the collision happens, in speed bins
   centred on that shell. pySSEM takes the rate of the destination shell and bins shifted
   half a shell upward.
4. One relative speed for rate and energy. pySSEM uses the orbital speed for the rate.
5. Area-to-mass ratios follow the NASA law for each size (`am_model="nasa"`). pySSEM uses the
   large-fragment law at all sizes and adds its two modes as random variables with weights
   (`"blend"`); at 1 cm that makes a fragment about eight times heavier than in the NASA model.
6. Fragments lighter than 1.47 g are not followed; constant sources hold today's populations.

One thing is kept as pySSEM has it: every collision uses the spacecraft area-to-mass
parameters (in pySSEM the rocket-body flag never reaches the function, because two
arguments are passed in swapped order).

## 7. Inputs and their standing

| Input | Value | Standing |
|---|---|---|
| Power, array power, array W/m2, radiator area, kW per tonne of AI1 | 175 kW average, 210 kW, 250 W/m2, 160 m2, 75 | SpaceX's Starmind page; `data/reference/starmind_ai1.yaml` |
| Mass and areas of AI1 in SpaceX's own collision table | 3,000 kg, 800 m2, bus and radiator 100 m2 | SpaceX letter to the FCC, 29 May 2026, read directly |
| Body cross-section of AI1 | 21 m2 | SpaceX letter to the FCC, 16 September 2026 (an upper bound) |
| Body cross-section against power | power^(2/3) | assumed |
| Fixed mass per unit | 0 kg | assumed |
| Array and radiator mass per m2 | 1 and 4 kg | assumed |
| A hit on the radiator ends the satellite, under control | yes | assumed; SpaceX lists "redundant pumping loops" without detail |
| A hit on the bus leaves the satellite uncontrolled | always | assumed. Williamsen et al. 2023: 100 mg "would generally cause" failure "(including loss of control)" for most satellites. SpaceX states a design criterion of 1e-4 per satellite life for losing the ability to de-orbit |
| Radiator attitude | tumbling average | Musk, June 2026: double-sided, "knife-edge to the Sun", about 1,400 W/m2 (through two press summaries). How it faces the direction of flight is not stated |
| Service life, disposal success, avoidance | 5 years, 99%, 1% | Lewis 2026; SpaceX states ">99%" and no design life |
| Catalogued share of tracked-size fragments under 10 kg | 80% | Jing 2026 gives 50-95%; GCAT / MASTER here is 77% |
| Share of an intact object stripped at a plate | 1% per 0.5 kg/m2 | not measured; Jing scans 0-100% |
| Hole, break-up and flake relations at a plate | middle of Jing's ranges | measured at millimetre scale, extrapolated |
| Relative speed | 10 km/s | common value; Jing's median for dawn-dusk targets is 13.6 |
| Fragments per break-up | NASA model | DebriSat collected about 3.5 times the model's count at 2 mm (not like for like) |
| Lethal mass | 1.47 g | 1 cm aluminium sphere; Williamsen 2023 puts mission-ending at about 0.1 g |

## 8. What is not known

Ordered by how far each moves the result.

1. **Does a compute satellite hit on the bus stay controllable?** Decides everything above
   800 km. The two statements found point opposite ways: simulations of a 180 kg satellite
   say a piece of 0.1 g generally ends it, control included (Williamsen et al. 2023); SpaceX
   states a design criterion of 1e-4 per satellite life, which pieces of 1 cm alone would
   exceed about 45-fold in five years at 550-600 km if every hit on the bus counted. No test
   or design data for a satellite of this kind is public.
2. **Which share of 1-10 kg fragments is catalogued, and how fast after a break-up?** The
   public catalogue holds at least 51-92% of MASTER's 10 cm population, depending on altitude
   (Jing, Supplementary Note 1); no source read gives it by size.
3. **What a thin plate strips from a satellite or rocket body that flies through it.** Never
   tested. Jing's whole result turns on it; here it matters less because the fleet avoids
   catalogued intact objects.
4. **The radiator of AI1:** whether a 1 cm hole ends the satellite, and how it is flown
   against the debris. SpaceX publishes area, "liquid", "redundant pumping loops"; Musk has
   said it is edge-on to the Sun. In a dawn-dusk orbit that still allows a plate lying flat
   (edge-on to the debris too) or standing across the direction of flight (fully exposed), a
   range of about fifty in exposed area. The sweep runs both.
5. **Orbit planes of the fleet.** SpaceX's table has two planes per sun-synchronous shell; two
   opposed dawn-dusk planes meet head-on at 15 km/s, one plane hardly at all.
6. **Fragment yield** of a modern satellite (DebriSat) and of a thin plate (Yi 2024, not public).

## 9. Known limits

- One well-mixed shell of 50 km. SpaceX's shells are 18-37 km thick. Jing finds that full mixing
  overstates what plates remove. Section 12 corrects the rate and the speed at which the fleet
  meets everything else for its two filed inclinations; the fragments a fleet makes are still
  mixed with the rest, although they would stay near the fleet's own inclination.
- The sweep's air is a static profile equal to a fairly active Sun (section 11).
- The fleet is always replaced, however fast it is lost.
- Old and new fragments of one class are one population, so the catalogued share cannot differ
  between them.
- The plate relations are used at one value each, not sampled over their ranges.
- No explosions. Today's populations are held steady by constant sources, so a result is what
  the fleet adds; a model that lets today's debris evolve finds it close to growing by itself
  near 1,000 km (section 15).
- "Runaway" means the fragment population passes 30 times today's within 50 years. Slower
  growth below that line is reported separately, not as a ceiling.

## 10. How firm the ceiling is

`scripts/10_robustness.py`, at AI1's size (175 kW). Each row moves one thing the sweep held
fixed; ceilings in GW for the shells nearest to the three filed bands.

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline (30 times today's fragments within 50 years) | 24.5 | 4.6 | 1.6 |
| 10 times, 50 years | 22.1 | 4.2 | 1.4 |
| 100 times, 50 years | 25.9 | 4.8 | 1.7 |
| 30 times, 100 years | 22.1 | 3.2 | 0.75 |
| 30 times, 200 years | 21.0 | 2.5 | 0.41 |
| 10 times, 200 years | 19.2 | 2.4 | 0.38 |
| 90% of satellites brought down at the end of life (baseline 99%) | 22.1 | 3.0 | 0.64 |
| 99.9% | 24.5 | 4.8 | 1.9 |
| 100% | 24.5 | 4.8 | 2.0 |
| Fragments thrown upward stay in the shell they were made in | 22.1 | 3.3 | 0.94 |
| All fragments stay in the shell they were made in | 16.1 | 2.3 | 0.68 |
| Thrown upward stay, 200 years | 20.6 | 2.1 | 0.31 |
| Fleet meets itself at 0.7 km/s (one plane; baseline 10) | 27.3 | 5.4 | 2.4 |
| Fleet meets itself at 15 km/s (opposed dawn-dusk planes) | 23.7 | 4.3 | 1.5 |
| Other operators' active satellites times 2 | 24.1 | 4.6 | 1.6 |
| Other operators' active satellites times 5 | 24.1 | 4.5 | 1.6 |

- **The definition of "runs away".** At 550-600 km the ceiling is a real knee: 19 to 26 GW
  whichever line is drawn. Higher up the growth is slow and the 50-year horizon flatters it:
  over 200 years the ceiling is about half at 700-750 km and a quarter at 950-1,000 km.
  Just under the ceiling the shell is not clean: 24 GW at 550-600 km ends year 50 with 21
  times today's fragments, 20 GW with 5 times, 10 GW with 1.5 times.
- **Disposal.** Nothing at 550-600 km, where a dead satellite falls in a year or two. At
  950-1,000 km 90% instead of 99% costs a factor of 2.5; a perfect record gains a fifth.
- **Where fragments go.** The sweep sends each fragment to the shell of its new mean height,
  as if on a circular orbit there (pySSEM's fragment spreading). A fragment thrown upward in
  fact keeps its lowest point where it was made. Keeping such fragments in their shell lowers
  the ceilings by 10 to 40%; the baseline rule is not the cautious one.
- **The three bands at once.** Filled together, each to the same share of its own ceiling,
  they hold 0.66 of it: fragments of one band cross the others.
  The ceilings of single shells are therefore about a third too high for the plan as a whole.
- **The fleet against itself.** In one plane (0.7 km/s) the ceiling rises by a tenth at
  550-600 km and by half at 950-1,000 km; with opposed planes (15 km/s) it falls by 3 to 7%.
  Working satellites avoid each other; what counts is how hard the dead ones are hit.

## 11. The Sun

`scripts/12_solar_cycle.py`; air from `data/reference/nrlmsise00_orbit_mean.json` (NRLMSISE-00
averaged round the orbit, by F10.7 and height; `src/leocc/atmosphere.py`).

The sweep's static profile (Vallado, as in pySSEM) equals NRLMSISE-00 at F10.7 of
129 to 141 between 400 and 1,000 km: a fairly active Sun, held for ever. Ceilings in GW at
175 kW:

| Air | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Static profile of the sweep | 24.5 | 4.6 | 1.6 |
| Quiet Sun throughout, F10.7 = 70 | 5.8 | 1.7 | 1.3 |
| Middling Sun throughout, F10.7 = 110 | 14.5 | 3.1 | 1.4 |
| Active Sun throughout, F10.7 = 150 | 30.3 | 6.1 | 1.8 |
| 11-year cycle between 70 and 150 | 14.2 | 3.4 | 1.5 |

With the cycle the lowest shell holds 14 GW, not 24.5: debris that the air of an active
Sun clears in a year or two stays through the quiet years. Higher up the air matters less.
A static Sun at F10.7 = 110 gives the cycle's ceilings within 10%. The cycle is a sine squared between 70 and
150, two years past its maximum at the start, as in late 2026; real cycles differ in height,
and a run of weak ones would move the result towards the quiet row.

## 12. Orbit planes and the direction of the flux

`scripts/13_flux_geometry.py`, from GCAT (objects now in orbit: perigee, apogee,
inclination; nodes and perigees taken as spread evenly), by the method of Kessler (1981).
SpaceX has filed half of each band at 26-32 deg in 30 planes and half on sun-synchronous
orbits in 2 planes per shell. Against the tracked fragments in the same shell:

| Group | Shell | Density met, times even mixing | Mean speed, km/s | Speed of impacts, km/s | Rate, times the model's | Plate facing the flight | facing sideways | lying flat |
|---|---|---|---|---|---|---|---|---|
| 30 deg | 550-600 km | 0.70 | 9.7 | 10.8 | 0.68 | 0.71 | 0.67 | 0.007 |
| 30 deg | 700-750 km | 0.72 | 10.0 | 10.8 | 0.72 | 0.72 | 0.66 | 0.005 |
| 30 deg | 950-1,000 km | 0.75 | 9.7 | 10.6 | 0.73 | 0.72 | 0.64 | 0.009 |
| sun-synchronous | 550-600 km | 1.34 | 7.9 | 12.6 | 1.07 | 0.83 | 0.41 | 0.005 |
| sun-synchronous | 700-750 km | 1.38 | 8.2 | 12.4 | 1.13 | 0.83 | 0.40 | 0.005 |
| sun-synchronous | 950-1,000 km | 1.36 | 8.1 | 12.1 | 1.11 | 0.83 | 0.41 | 0.010 |

The plate columns are the share of a plate's one-sided area exposed to the flux; a tumbling
plate has 0.5. They reproduce the earlier calculation on CelesTrak's catalogue (0.82, 0.41
and 0.005 for a sun-synchronous satellite; 0.71 and 0.67 at 30 deg), which is where
`RADIATOR_EXPOSURE` (1.64 and 0.03, relative to tumbling) comes from. For the 30 deg group
the facing-the-flight value would be 1.42, and there a plate facing sideways is no safer
than a tumbling one (1.3 against 1). Objects of 1 to 10 cm are in no public catalogue and
are taken to follow the tracked fragments.

A satellite at 30 deg never leaves the tropics, where steep orbits spend the least time: it
meets 0.7 of the mixed density, at about the model's speed. A sun-synchronous one crosses the
poles, where steep orbits converge: 1.35 times the density, and its impacts come at 12 to 13
km/s, so a lighter fragment is enough to break it up. Ceilings in GW at 175 kW
(`fleet_geometry` in `run_case`; rows of `results/robustness.json`):

| Fleet | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Even mixing at 10 km/s (the sweep) | 24.5 | 4.6 | 1.6 |
| All at 30 deg | 30.8 | 5.9 | 2.1 |
| All sun-synchronous | 15.6 | 2.9 | 1.2 |
| Half and half (mean of the two sets of factors) | 19.2 | 3.6 | 1.7 |

Not closed: the fragments of the fleet's own break-ups keep the fleet's inclination, so a
fleet meets its own debris more often than the mixed shell says; the model has no inclination
families. Nodes: two opposed dawn-dusk planes meet head-on (section 10 gives the fleet
against itself at 15 km/s); the filing does not say whether both directions are used.

With the Sun at F10.7 = 110 and the half-and-half factors together, the shell at 550-600 km
holds 11.5 GW of 175 kW units, the one at 700-750 km 2.6 GW and the one at 950-1,000 km 1.5 GW
(`results/size_trend_with_cycle_and_geometry.json`).

The trend with size depends on height. Ceilings in GW for units of 10 kW, 175 kW and 1 MW:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Sun at F10.7 = 110, half-and-half orbits | 7.1 / 11.5 / 25.4 | 1.8 / 2.6 / 3.2 | 1.2 / 1.5 / 1.1 |
| The sweep's settings | 11.3 / 24.5 / 47.0 | 2.4 / 4.6 / 5.1 | 1.2 / 1.6 / 1.1 |

Larger units let the shell hold more at 550-600 km, less clearly at 700-750 km, and not at
950-1,000 km, where a unit of 1 MW holds less than one of 175 kW in both rows. The sweep by
size (`scripts/03_unit_size_sweep.py`) was made at 550-600 km only.

## 13. Other operators

`scripts/14_other_constellations.py`; `data/reference/other_constellations_2026-12.json` lists
what is licensed, filed or announced for 300-1,100 km (a survey of public sources made on
2026-12-11; each row names the authority and how well its number is confirmed; not re-read
line by line since). Satellites are added to today's active ones over ten years, each taken
as one of today's typical active satellites (575 kg, the cross-section of a Starlink's bus,
five years of service, 99% brought down), which understates the large compute satellites
among the filings. Ceilings in GW at 175 kW:

| Other operators | Satellites added | 50 years with no compute fleet | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|---|---|
| As today | 0 | fragments x1.00 | 24.5 | 4.6 | 1.6 |
| What a regulator has licensed, less what already flies | 34,963 | fragments x1.06 | 24.1 | 4.6 | 1.6 |
| The same and the applications pending at the FCC | 385,437 | runs away in year 45 | none | none | none |
| Everything on paper (with ITU filings, programmes, announcements) | 1,009,690 | runs away in year 26 | none | none | none |

What is licensed today changes the ceilings by a few per cent. The pending applications
(most of them other compute constellations, 30,000 or more satellites in every shell from
600 to 900 km) would by themselves take the model past the runaway line, with one in a
hundred of their satellites left dead in orbit: for Starmind there is then nothing left to
hold. "Everything on paper" is a bound, not a forecast: most ITU filings are never built.

## 14. The unmeasured inputs, sampled together

`scripts/11_sample_unknowns.py`: 120 draws per band (Latin hypercube, fixed seed) over the inputs
of section 8 and the choices of section 10, each over its whole range of ignorance, taken as
flat: bus hit ends control 0-1; radiator hit ends control 0-1; radiator edge-on, tumbling or
face-on; catalogued share 0.5-0.95; all fragments above 1 or above 10 kg catalogued; share
stripped by a panel 0.001-1 (log); fragments per break-up 1-3.5 times the NASA model;
disposal 90-99.9%; fragments thrown upward moved or kept; satellite of the 30 deg or of the
sun-synchronous group (section 12). Air: the 11-year cycle of section 11.
The percentiles describe the spread over these ranges. They are not probabilities.

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Ceiling, 5th percentile of draws, GW | 1.8 | 0.31 | 0.11 |
| Median | 5.0 | 0.82 | 0.28 |
| 95th percentile | 12.6 | 2.4 | 0.79 |
| Lowest and highest draw | 1.2 - 17.1 | 0.25 - 3.8 | 0.07 - 2.2 |
| Power filed by SpaceX per 50 km, at 175 kW | 35.0 | 74.6 | 78.7 |
| Draws in which the filed power fits | 0 of 120 | 0 of 120 | 0 of 120 |

What moves the ceiling most (rank correlation with it):
- 550-600 km: fragments per break-up (-0.60), which filed group the satellite is in (-0.47), the mass above which every fragment is catalogued (-0.47), how the radiator is flown (-0.26).
- 700-750 km: which filed group the satellite is in (-0.58), fragments per break-up (-0.52), how the radiator is flown (-0.37), the mass above which every fragment is catalogued (-0.28).
- 950-1,000 km: which filed group the satellite is in (-0.49), how the radiator is flown (-0.46), whether a hit on the radiator ends control (-0.35), fragments per break-up (-0.35).

## 15. Against the model of the /million page

The Starlitics page /million answers "How many can each shell hold?" with an older model
by the same author. `docs/compare-million.md` puts the two side by side. With the Sun
matched they agree within a factor of about three at 550-600 km. At 700-750 km they differ
by a factor of 2 to 18, depending on the horizon and on which ended satellites stay in
orbit. At 950-1,000 km they differ by two to three orders of magnitude: there the page lets
today's debris evolve and finds it close to growing by itself, and this model holds it
steady.

## 16. The published baseline

The page https://starlitics.web.app/compute and its interactive figure use one baseline for everything
(`src/leocc/page.py`, scripts 16 to 18): the Sun as the 11-year cycle of section 11, the fleet
on the filed orbits (half and half, section 12), and for the unmeasured inputs the baseline
values of section 7. Runs with a cycle are integrated with BDF and the exact Jacobian
(`solver="bdf"`), which gives the populations of the default solver to 0.2% in a quarter of
the time. Ceilings in GW per 50 km layer, 175 kW per satellite unless said otherwise:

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

One thing changed at a time from that baseline (`scripts/17_page_tables.py`):

| One change | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline | 11.4 | 2.8 | 1.6 |
| A satellite hit on the bus can still be steered down | 12.8 | 3.9 | 3.5 |
| A hit on the radiator leaves the satellite uncontrolled | 8.3 | 1.4 | 0.50 |
| Radiator lying flat, edge-on to the debris | 10.8 | 2.7 | 1.5 |
| Radiator standing across the direction of flight | 11.7 | 2.9 | 1.7 |
| Half of the fragments under 10 kg are catalogued | 5.9 | 1.7 | 1.3 |
| 95% of the fragments under 10 kg are catalogued | 21.1 | 4.5 | 1.8 |
| Every fragment over 1 kg is catalogued | 23.1 | 4.6 | 1.8 |
| A body that flies through a panel loses nothing | 11.5 | 2.9 | 1.6 |
| A body that flies through a panel breaks up | 10.3 | 2.5 | 1.1 |
| Break-ups make 3.5 times the fragments | 3.1 | 0.79 | 0.58 |
| 90% of satellites brought down at the end of life | 9.4 | 1.8 | 0.61 |
| 99.9% of satellites brought down at the end of life | 11.6 | 3.0 | 1.9 |
| The Sun quiet throughout (F10.7 = 70) | 4.6 | 1.5 | 1.4 |
| The Sun active throughout (F10.7 = 150) | 24.2 | 4.9 | 1.9 |
| The whole fleet at about 30 deg | 17.9 | 4.5 | 1.9 |
| The whole fleet sun-synchronous | 9.2 | 2.2 | 1.1 |
| The fleet meets itself at 15 km/s (opposed dawn-dusk planes) | 11.1 | 2.7 | 1.5 |
| Other operators build everything they hold a licence for | 11.1 | 2.8 | 1.6 |
| Runs away = 10 times today's fragments | 10.4 | 2.5 | 1.3 |
| Runs away = 100 times today's fragments | 11.8 | 3.0 | 1.8 |
| Within 200 years instead of 50 | 9.3 | 1.4 | 0.39 |
| Fragments thrown upward stay in the layer they were made in | 9.3 | 2.0 | 0.93 |
| Panels do not slow what flies through them | 3.4 | 0.49 | 0.14 |

The three bands filled at once hold 0.67 of their separate ceilings. Share of the
fleet lost to debris each year at 175 kW (`scripts/18_page_extras.py`), radiator edge-on to
the debris / tumbling / across the flight: 0.11% / 0.47% / 0.70% ; 0.40% / 1.68% / 2.51% ; 0.38% / 1.56% / 2.29%
for the three layers.

The sweep by unit size of `scripts/03` (results in the README's last table) was run before
sections 11 and 12, with static air and even mixing. Its ceilings at 550-600 km are about
twice those above; its shapes hold, its numbers are superseded.
