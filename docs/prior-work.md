# Prior work

What already exists, and where this project sits. Compiled on 2026-12-11 from web searches;
most entries were read as abstracts or through summaries, which is noted per entry. Conference
proceedings (IAC, AMOS, ESA Space Debris Conference) were not searched systematically.

## Capacity of low Earth orbit

| Work | What it gives | Read as |
|---|---|---|
| D'Ambrosio, Lifson, Linares, MOCAT (arXiv 2206.05345, 2212.01000) | Multi-shell, multi-species source-sink model; capacity as the stable equilibrium of coupled shells | abstracts |
| MOCAT-pySSEM (SoftwareX 2025; pypi.org/project/pyssem) | Open-source implementation; user-defined species with mass and radius | code (this repo uses it) |
| Lewis 2026, "Critical sizes of satellite constellations" (arXiv 2607.29644) | Critical satellite counts per altitude for 14 constellations incl. Starmind; repeated with 3,000 kg / 800 m² | full text |
| Letizia et al., ESA debris index (ECOB) | Capacity consumed per mission from mass, cross-section, orbit, lifetime, disposal | summary |
| Rao et al., OPUS (arXiv 2309.10252) | Debris model coupled to operators' economic behaviour | abstract |

## Size of the satellite

| Work | Finding | Read as |
|---|---|---|
| Lewis et al. 2017, ESA/Southampton (SDC7 paper 507) | Over 300 scenarios, 200 years: cross-section among the most important parameters; lower mass and area are better; longer satellite life is better | summary |
| Sturza & Saura Carretero, AMOS 2021, "Design Trades for Environmentally Friendly Broadband LEO Satellite Systems" | Constellations of small satellites (under 25 kg) are safer than those of larger ones | through Viasat's white paper |
| Sturza, Dankberg, Blount, AMOS 2022, "LEO Capacity Modeling for Sustainable Design" | Less mass and smaller cross-section give more carrying capacity | through Viasat's white paper |

These are communications satellites, which can shrink in every dimension. Viasat is a competitor
of SpaceX; treat its conclusions as those of an interested party.

## Orbital data centres

| Work | What it covers | Read as |
|---|---|---|
| Jing 2026 (Research Square, DOI 10.21203/rs.3.rs-11500348/v1, not peer reviewed) | Gigawatt-scale structures per altitude shell with MASTER-8 fluxes; radiator orientation as a design choice; monolith against a fleet of 88,000 satellites | main text |
| Bleier et al., "Orbital AI Datacenters: An Architectural Analysis" (MICRO 2026) | Architecture, cost and a launch-rate ceiling of about 30 GW; no debris | news summary |
| Turyshev 2026 (arXiv 2608.27499) | Operations and maintenance of MW-class clusters of 100 kW nodes; says directional debris models are needed | summary |

## Directions of debris and the attitude of a radiator

| Work | Finding | Read as |
|---|---|---|
| McDonnell, Catling, Carey 2001, "MASTER 99 and in-situ spacecraft measurements" (ESA SP-473, [SDC3 paper 116](https://conference.sdo.esoc.esa.int/proceedings/sdc3/paper/116/SDC3-paper116.pdf)) | For 465 km and 28.5° debris above 1 micron keeps within about 5° of level and 60° of dead ahead; meteoroids dominate holes of 20 microns to 1 mm in aluminium | full text |
| Jing 2026 (above) | 0.1–1.2% of crossings for radiators facing straight up and down, from MASTER-8. Our plate held that way: 0.5% | main text |

That attitude changes how often debris hits a surface has long been known, and so has the Earth's
effect on cooling. The radiator study puts both together for equal cooling. We have not
established priority for that comparison.

## The gap this project addresses

For compute satellites the area of arrays and radiators follows the power, so the area per
gigawatt is the same whatever the size of the unit. The communications result "small is safer"
therefore does not carry over by itself. No work found above asks which unit size, for a given
total compute power, costs the orbit least once replacement and hardware refresh are counted.

Three inputs that decide the answer are not public: the fixed mass per unit, the failure rate
as a function of unit size, and how the radiator is flown. The project treats them as explicit
parameters and reports which size wins under which assumption.
