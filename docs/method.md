# Method

Status: 11 December 2026. The equations are verified against MOCAT-pySSEM. One quantity,
the break-up rate of satellite bodies, has been compared with a published model (section 5).
The ceilings of power per shell have not been validated against anything.

## 1. The question

A given compute power in orbit can be built from many small satellites or few large ones.
The solar array and the radiator follow the power, so the area per gigawatt is the same
either way. What changes with the size of the unit is how much of it is compact body, how
much dies with one hit, how many bodies can fail, and how much mass breaks up at once.
The model follows a fleet of fixed total power for 50 years and counts what it loses,
what must be launched to keep it whole and what debris it leaves.

## 2. The model

Populations `N[s, k]` of species `s` in altitude shell `k` (16 shells of 50 km, 300-1100 km):

    dN/dt = launches + drag in from above - drag out below - retirement
            - objects lost in collisions + fragments made by collisions

**Collisions.** Two species meet in a shell at the kinetic rate
`cross-section x relative speed x N1 x N2 / shell volume`. The relative speed is 10 km/s.
A satellite that can manoeuvre avoids 99% of collisions with catalogued objects
(Lewis 2026: manoeuvres leave 1% of the rate). Of the fragments of tracked size under 10 kg,
80% are taken as catalogued (Jing 2026 brackets this at 50-95%).

**Break-up.** NASA Standard Breakup Model (Johnson et al. 2001): the number of fragments
larger than `d` is `0.1 M^0.75 d^-1.71`; a collision is catastrophic when the lighter object
brings 40 J per gram of the heavier one. Fragments down to 1 cm are counted, in twelve mass
classes, and are spread over neighbouring shells by their separation speed.
`src/leocc/sbm.py` integrates these formulas instead of sampling them.

**Drag.** `da/dt = -rho * (Cd A/m) * sqrt(mu a)`, static exponential atmosphere
(Vallado, Table 8-4), `Cd = 2.2`. Active satellites hold their altitude.

**Retirement.** Active satellites leave after their service life; 99% are removed from orbit,
1% stay as derelicts (Lewis 2026 uses the same two figures).

**Launches.** Each fleet is launched to stay at its target size, so replacement of losses
is an output. Today's active satellites are held at today's numbers.

**Start.** Intact objects per shell from GCAT (10 December 2026): 14,567 active satellites,
1,196 dead payloads, 842 rocket bodies. Fragments from the MASTER reference population in
ESA's Space Environment Report 2026: about 11,000 of 10 cm or more (the GCAT catalogue holds
7,904 of them) and about 181,000 of 1-10 cm.

## 3. What a collision does (`rules="components"`)

A compute satellite is a compact body inside thin plates. Its mean cross-section is split
into the body and a ring of plates around it.

| What is hit | By what | Outcome |
|---|---|---|
| Body | object heavy enough for 40 J/g | both break up; fragments from both masses |
| Body | lighter object | impactor destroyed, crater fragments (`M = m v^2`); an active satellite becomes a derelict |
| Plate | any object | the impactor and the plate material in its path break up; the satellite stays |
| Plate (radiator) | untracked object | the satellite also dies, if `radiator_lethal` |
| Plate | tracked object, avoidance failed | the satellite also dies |

How large the pieces are after a plate hit is the least known part of the model. Four rules
span it (`plate_rule`):

| Rule | Largest piece after the hit | Effect of a fleet's plates on small debris |
|---|---|---|
| `"shatter"` | 30% of the impactor (the upper end of the range Jing 2026 samples) | removes it |
| `"none"` | the impactor itself, unchanged; a clean hole | none |
| `"thin"` (used for the charts) | as large as the impactor, breakup-model size distribution | multiplies it |
| `"thick"` | the plate stops the impactor like a solid body | multiplies it most; an upper bound |

No impact test known to us covers centimetre objects against arrays or radiators of this
kind. The ceiling of power per shell follows from this choice more than from anything else.

Objects without plates (rocket bodies, dead payloads, fragments, and today's active
satellites) are compact: only the first two rows apply.

## 4. Verification against pySSEM

`rules="pyssem"` reproduces pySSEM (0.1.dev465). `tests/test_against_pyssem.py`:

| Check | Result |
|---|---|
| Derivatives of every population, random states, 6 species x 8 shells | largest difference 3e-15 of the largest derivative |
| Fragments per mass class, integrated against pySSEM's sampler (40 runs) | 7453.7 against 7453.9; 813.6 against 814.3; 46.7 against 45.9 |
| Share of fragments by shell offset | equal to three decimals |

With the integrated tables pySSEM builds this case in 9 s. With its own sampler, a first case
of 10 species and 16 shells counted down to 1 cm needed two and a half minutes for the first
5 of its 55 pairs of species, and was stopped there.

## 5. Comparison with Jing (2026)

`scripts/05_benchmark_jing.py`: satellites of 227 kW with bodies of 5-20 m2, at a power low
enough not to change their shell, 50-95% of small tracked debris catalogued.

| | Body break-ups per satellite per year |
|---|---|
| Jing 2026, fleet of 88,000 between 600 and 850 km (11-26 in 15 years) | 0.8e-5 to 2.0e-5 |
| This model, mean of the shells at 625, 725 and 825 km | 0.5e-5 to 2.3e-5 |
| This model, single shells | 0.07e-5 (625 km, 5 m2, 95%) to 4.8e-5 (825 km, 20 m2, 50%) |

The two models are independent (directional MASTER-8 fluxes there, a well-mixed shell here)
and agree on this rate to within their own spread. This is one quantity, in the regime where
the fleet does not feed on its own debris; it says nothing about the ceilings.

### Where the two part: a dense fleet

Jing's fleet is 20 GW in 88,000 satellites between 600 and 850 km, about 4 GW per 50 km
shell, and ends 15 years with 1.4 to 1.9 times today's lethal debris. Put at that density in a
single shell, this model runs away within 4 to 7 years at 625, 725 and 825 km, under every
plate rule except a clean hole at 625 km (17 times today's fragments of 1 cm and more after
15 years). The two results are not reconciled.

`scripts/dev_which_mechanism.py` switches off the fragments made by one group of events at a
time. Near the ceiling one group carries the growth: collisions of the fleet's own dead
satellites. With their fragments off, 0.4 GW at 725 km ends 15 years at 1.3 times today's
fragments instead of 6.4, and 3.2 GW at 575 km no longer runs away in 50 years. A satellite
disabled by small debris cannot dodge anything, keeps the full cross-section of its plates,
and is counted as breaking up completely whenever its body, or another body, passes through a
plate at 10 km/s. Three inputs set how much this matters and none is measured: the share of
hits that disable a satellite, the relative speed between satellites of one fleet (10 km/s
here; much lower if the fleet shares one orbit plane), and whether a body that crosses a thin
plate breaks up at all. How Jing treats disabled satellites has not been checked yet.

`scripts/06_plate_rule_by_altitude.py` separates altitude from the plate rule for a unit of
175 kW: the ceiling is 2.7 GW at 575 km, 0.22 GW at 725 km and 0.06 GW at 825 km under the
"thin" rule, and 6.0, 0.58 and 0.18 GW with clean holes. Altitude moves it far more than the
plate rule, because a dead satellite stays for years there instead of months.

## 6. Differences from pySSEM in the rules used for results

1. Body and plates, and what survives a hit (section 3). pySSEM removes both objects in
   every collision, whatever their masses.
2. Collisions inside one species are counted once per pair. pySSEM counts `N^2`.
3. Fragments are made at the rate of the shell where the collision happens, in speed bins
   centred on that shell. pySSEM takes the rate of the destination shell and bins shifted
   half a shell upward.
4. One relative speed for rate and energy. pySSEM uses the orbital speed for the rate.
5. The two area-to-mass modes of the breakup model are two populations (`am_model="mixture"`),
   as in the NASA model. pySSEM adds the two random variables with weights (`"blend"`).

Two things we kept as pySSEM has them: every collision uses the spacecraft area-to-mass
parameters (in pySSEM the rocket-body flag never reaches the function, because two
arguments are passed in swapped order), and fragments below 8 cm use the large-fragment
law extrapolated (the NASA model has a separate branch).

## 7. Inputs and their standing

| Input | Value | Standing |
|---|---|---|
| Array power, array W/m2, radiator area, kW per tonne | see `data/reference/starmind_ai1.yaml` | published by SpaceX, read through secondary pages |
| Body cross-section of AI1 | 21 m2 | SpaceX letter to the FCC (an upper bound) |
| Body cross-section against power | power^(2/3) | assumed |
| Fixed mass per unit | 0 kg | assumed |
| Array and radiator mass per m2 | 1 and 4 kg | assumed |
| A hit on the radiator ends the satellite | yes | assumed |
| Radiator attitude | tumbling average | assumed |
| Service life, disposal success, avoidance | 5 years, 99%, 1% | Lewis 2026 |
| Catalogued share of tracked-size fragments under 10 kg | 80% | Jing 2026 gives 50-95%; GCAT / MASTER here is 77% |
| What a plate hit leaves | four rules | assumed; see section 3 |
| Relative speed | 10 km/s | common value; no orbit-plane geometry |

## 8. Known limits

- One well-mixed shell of 50 km: no orbit planes, no direction of the debris flux. SpaceX's
  licensed shells are 18-36 km thick.
- Static atmosphere: no solar cycle.
- The fleet is always replaced, however fast it is lost.
- Today's active satellites are compact spheres of a Starlink's mean cross-section, which
  overstates their losses to small debris.
- No explosions, no new debris from launches, no other planned constellations.
- "Runaway" means the fragment population passes 30 times today's within 50 years. Slower
  growth below that line is reported separately, not as a ceiling.
- The ceilings are set by the fleet's dead satellites (section 5) and are many times lower
  than the one published fleet scenario implies. Until that is reconciled they are an output
  of this model's rules, not an estimate of what a shell holds.
