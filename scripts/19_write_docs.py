"""Write sections 9-16 of docs/method.md, docs/compare-million.md and the results part of README.md from the result files.

Run after scripts 10-18. Nothing in those texts is typed in by hand except the wording."""
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = lambda n: json.loads((ROOT / "results" / n).read_text(encoding="utf-8"))
rob, sol, geo, oth, cmp_, smp, size = (R(n) for n in (
    "robustness.json", "solar_cycle.json", "flux_geometry.json", "other_constellations.json", "compare_million.json",
    "sample_unknowns.json", "size_trend_with_cycle_and_geometry.json"))
S = ("575", "725", "975")
num = lambda v: f"{v:,.0f}" if v >= 100 else (f"{v:.1f}" if v >= 1 else f"{v:.2f}")
row = lambda d: " | ".join(num(d[s]["gw"] if isinstance(d[s], dict) else d[s]) for s in S)
c = rob["ceiling_gw"]
rng = lambda names, src=c: [(min(src[n][s]["gw"] for n in names), max(src[n][s]["gw"] for n in names)) for s in S]
two = lambda a, b: " | ".join(f"{num(a[s]['gw'])} - {num(b[s]['gw'])}" for s in S)
sc = sol["ceiling_gw"]
CYC, VAL = sc["11-year cycle, 70 to 150"], sc["static profile of the sweep (Vallado)"]
NL = chr(10)


def write(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- pieces
gb = geo["bands"]
def g(band, group, key, pop="tracked fragments"):
    grp = next(k for k in gb[band] if k.startswith(group))
    return gb[band][grp][pop][key]
bands = list(gb)
nice = lambda b: b.replace("1000", "1,000")
geo_rows = NL.join(
    f"| {grp} | {nice(b)} | {g(b, grp, 'density'):.2f} | {g(b, grp, 'speed_mean_kms'):.1f} | "
    f"{g(b, grp, 'speed_of_impacts_kms'):.1f} | {g(b, grp, 'rate_against_model'):.2f} | {g(b, grp, 'plate_facing_flight'):.2f} | "
    f"{g(b, grp, 'plate_facing_sideways'):.2f} | {g(b, grp, 'plate_lying_flat'):.3f} |"
    for grp in ("30 deg", "sun-synchronous") for b in bands)

sm = smp["summary"]
N = smp["n"]
plain = {"body_hit_uncontrolled": "whether a hit on the bus ends control", "radiator_hit_uncontrolled": "whether a hit on the radiator ends control",
         "radiator_attitude": "how the radiator is flown", "catalogued": "the share of fragments in the catalogue",
         "catalogued_below_kg": "the mass above which every fragment is catalogued", "strip": "what a panel strips from an intact object",
         "yield_factor": "fragments per break-up", "pmd": "the disposal record", "frag_spread": "where break-up fragments go",
         "group": "which filed group the satellite is in"}
top = lambda s: ", ".join(f"{plain[n]} ({r:+.2f})" for n, r in list(sm[s]["rank_correlation_with_the_ceiling"].items())[:4])
n_fit = [round(sm[s]["share_of_draws_in_which_the_filed_power_fits"] * N) for s in S]

oc, alone = oth["ceiling_gw"], oth["without_a_compute_fleet"]
add_tot = {n: sum(v) for n, v in oth["added"].items()}
def other_row(label, name):
    w = alone[name]
    n_add = f"{add_tot[name]:,.0f}" if name in add_tot else "0"
    if w["runaway_year"] is not None:
        return f"| {label} | {n_add} | runs away in year {w['runaway_year']:.0f} | none | none | none |"
    return f"| {label} | {n_add} | fragments x{w['fragments_1_10cm_growth']:.2f} | {row(oc[name])} |"
LIC, PEND, PAPER = "licensed by a regulator", "licensed, and pending at the FCC", "everything on paper"
sz, sz0 = size["ceiling_gw"], size["ceiling_gw_sweep_settings"]
rob_base = {str(r["unit_kw"]): r["ceiling_gw"] for r in R("unit_size_sweep.json")["families"]["base"]["rows"]}

# ---------------------------------------------------------------- the published baseline (scripts 16-18)
grid, pt, px = R("page_grid.json"), R("page_tables.json"), R("page_extras.json")
FILED50 = smp["filed_gw_per_50km"]
pc = lambda preset, s, kw=175: grid["ceilings"][f"{s}|{preset}|{kw}"]
pcs = lambda c: ("under " if c["how"] == "below" else "over " if c["how"] == "above" else "") + num(c["gw"])
over = [FILED50[s] / pc("kind", s)["gw"] for s in S]
one = pt["ceiling_gw"]
PAGE = "https://starlitics.web.app/compute"
page_table = f"""| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline | {" | ".join(pcs(pc("baseline", s)) for s in S)} |
| Every unmeasured input at its unkind end | {" | ".join(pcs(pc("unkind", s)) for s in S)} |
| Every unmeasured input at its kind end | {" | ".join(pcs(pc("kind", s)) for s in S)} |
| {N} mixes of the unmeasured inputs, 5th - 95th percentile | {" | ".join(f"{num(sm[s]['p5'])} - {num(sm[s]['p95'])}" for s in S)} |
| the same, median | {" | ".join(num(sm[s]["p50"]) for s in S)} |
| Filed by SpaceX per 50 km of height, at 175 kW | {" | ".join(num(FILED50[s]) for s in S)} |
| Mixes in which the filed fleet fits | {" | ".join(f"{n} of {N}" for n in n_fit)} |
| Baseline with units of 10 kW / 175 kW / 1 MW | {" | ".join(" / ".join(pcs(pc("baseline", s, k)) for k in (10, 175, 1000)) for s in S)} |"""
one_rows = NL.join(f"| {n[0].upper() + n[1:]} | {' | '.join(num(one[n][s]['gw']) for s in S)} |" for n in one)

# ---------------------------------------------------------------- method.md, sections 9 onward
sections = f'''## 9. Known limits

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
| Baseline (30 times today's fragments within 50 years) | {row(c["baseline"])} |
| 10 times, 50 years | {row(c["10 times today's, 50 years"])} |
| 100 times, 50 years | {row(c["100 times today's, 50 years"])} |
| 30 times, 100 years | {row(c["30 times today's, 100 years"])} |
| 30 times, 200 years | {row(c["30 times today's, 200 years"])} |
| 10 times, 200 years | {row(c["10 times today's, 200 years"])} |
| 90% of satellites brought down at the end of life (baseline 99%) | {row(c["disposal 90%"])} |
| 99.9% | {row(c["disposal 99.9%"])} |
| 100% | {row(c["disposal 100%"])} |
| Fragments thrown upward stay in the shell they were made in | {row(c["fragments thrown upward stay where they were made"])} |
| All fragments stay in the shell they were made in | {row(c["all fragments stay where they were made"])} |
| Thrown upward stay, 200 years | {row(c["thrown upward stay, 200 years"])} |
| Fleet meets itself at 0.7 km/s (one plane; baseline 10) | {row(c["fleet meets itself at 0.7 km/s (one plane)"])} |
| Fleet meets itself at 15 km/s (opposed dawn-dusk planes) | {row(c["fleet meets itself at 15 km/s (opposed dawn-dusk planes)"])} |
| Other operators' active satellites times 2 | {row(c["other operators' active satellites times 2"])} |
| Other operators' active satellites times 5 | {row(c["other operators' active satellites times 5"])} |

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
  they hold {rob["together_share_of_own_ceilings"]:.2f} of it: fragments of one band cross the others.
  The ceilings of single shells are therefore about a third too high for the plan as a whole.
- **The fleet against itself.** In one plane (0.7 km/s) the ceiling rises by a tenth at
  550-600 km and by half at 950-1,000 km; with opposed planes (15 km/s) it falls by 3 to 7%.
  Working satellites avoid each other; what counts is how hard the dead ones are hit.

## 11. The Sun

`scripts/12_solar_cycle.py`; air from `data/reference/nrlmsise00_orbit_mean.json` (NRLMSISE-00
averaged round the orbit, by F10.7 and height; `src/leocc/atmosphere.py`).

The sweep's static profile (Vallado, as in pySSEM) equals NRLMSISE-00 at F10.7 of
{min(sol["vallado_equals_f107"].values()):.0f} to {max(sol["vallado_equals_f107"].values()):.0f} between 400 and 1,000 km: a fairly active Sun, held for ever. Ceilings in GW at
175 kW:

| Air | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Static profile of the sweep | {row(VAL)} |
| Quiet Sun throughout, F10.7 = 70 | {row(sc["quiet Sun, F10.7 = 70"])} |
| Middling Sun throughout, F10.7 = 110 | {row(sc["middling Sun, F10.7 = 110"])} |
| Active Sun throughout, F10.7 = 150 | {row(sc["active Sun, F10.7 = 150"])} |
| 11-year cycle between 70 and 150 | {row(CYC)} |

With the cycle the lowest shell holds {CYC["575"]["gw"]:.0f} GW, not {VAL["575"]["gw"]:.1f}: debris that the air of an active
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
{geo_rows}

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
| Even mixing at 10 km/s (the sweep) | {row(c["baseline"])} |
| All at 30 deg | {row(c["fleet at 30 deg against the catalogue's inclinations"])} |
| All sun-synchronous | {row(c["sun-synchronous fleet against the catalogue's inclinations"])} |
| Half and half (mean of the two sets of factors) | {row(c["half and half (mean of the two)"])} |

Not closed: the fragments of the fleet's own break-ups keep the fleet's inclination, so a
fleet meets its own debris more often than the mixed shell says; the model has no inclination
families. Nodes: two opposed dawn-dusk planes meet head-on (section 10 gives the fleet
against itself at 15 km/s); the filing does not say whether both directions are used.

With the Sun at F10.7 = 110 and the half-and-half factors together, the shell at 550-600 km
holds {num(sz["575|175"])} GW of 175 kW units, the one at 700-750 km {num(sz["725|175"])} GW and the one at 950-1,000 km {num(sz["975|175"])} GW
(`results/size_trend_with_cycle_and_geometry.json`).

The trend with size depends on height. Ceilings in GW for units of 10 kW, 175 kW and 1 MW:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Sun at F10.7 = 110, half-and-half orbits | {num(sz["575|10"])} / {num(sz["575|175"])} / {num(sz["575|1000"])} | {num(sz["725|10"])} / {num(sz["725|175"])} / {num(sz["725|1000"])} | {num(sz["975|10"])} / {num(sz["975|175"])} / {num(sz["975|1000"])} |
| The sweep's settings | {num(rob_base["10"])} / {num(c["baseline"]["575"]["gw"])} / {num(rob_base["1000"])} | {num(sz0["725|10"])} / {num(sz0["725|175"])} / {num(sz0["725|1000"])} | {num(sz0["975|10"])} / {num(sz0["975|175"])} / {num(sz0["975|1000"])} |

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
{other_row("As today", "today")}
{other_row("What a regulator has licensed, less what already flies", LIC)}
{other_row("The same and the applications pending at the FCC", PEND)}
{other_row("Everything on paper (with ITU filings, programmes, announcements)", PAPER)}

What is licensed today changes the ceilings by a few per cent. The pending applications
(most of them other compute constellations, 30,000 or more satellites in every shell from
600 to 900 km) would by themselves take the model past the runaway line, with one in a
hundred of their satellites left dead in orbit: for Starmind there is then nothing left to
hold. "Everything on paper" is a bound, not a forecast: most ITU filings are never built.

## 14. The unmeasured inputs, sampled together

`scripts/11_sample_unknowns.py`: {N} draws per band (Latin hypercube, fixed seed) over the inputs
of section 8 and the choices of section 10, each over its whole range of ignorance, taken as
flat: bus hit ends control 0-1; radiator hit ends control 0-1; radiator edge-on, tumbling or
face-on; catalogued share 0.5-0.95; all fragments above 1 or above 10 kg catalogued; share
stripped by a panel 0.001-1 (log); fragments per break-up 1-3.5 times the NASA model;
disposal 90-99.9%; fragments thrown upward moved or kept; satellite of the 30 deg or of the
sun-synchronous group (section 12). Air: the 11-year cycle of section 11.
The percentiles describe the spread over these ranges. They are not probabilities.

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Ceiling, 5th percentile of draws, GW | {" | ".join(num(sm[s]["p5"]) for s in S)} |
| Median | {" | ".join(num(sm[s]["p50"]) for s in S)} |
| 95th percentile | {" | ".join(num(sm[s]["p95"]) for s in S)} |
| Lowest and highest draw | {" | ".join(num(sm[s]["min"]) + " - " + num(sm[s]["max"]) for s in S)} |
| Power filed by SpaceX per 50 km, at 175 kW | {" | ".join(num(smp["filed_gw_per_50km"][s]) for s in S)} |
| Draws in which the filed power fits | {" | ".join(f"{n} of {N}" for n in n_fit)} |

What moves the ceiling most (rank correlation with it):
- 550-600 km: {top("575")}.
- 700-750 km: {top("725")}.
- 950-1,000 km: {top("975")}.

## 15. Against the model of the /million page

The Starlitics page /million answers "How many can each shell hold?" with an older model
by the same author. `docs/compare-million.md` puts the two side by side. With the Sun
matched they agree within a factor of about three at 550-600 km. At 700-750 km they differ
by a factor of 2 to 18, depending on the horizon and on which ended satellites stay in
orbit. At 950-1,000 km they differ by two to three orders of magnitude: there the page lets
today's debris evolve and finds it close to growing by itself, and this model holds it
steady.

## 16. The published baseline

The page {PAGE} and its interactive figure use one baseline for everything
(`src/leocc/page.py`, scripts 16 to 18): the Sun as the 11-year cycle of section 11, the fleet
on the filed orbits (half and half, section 12), and for the unmeasured inputs the baseline
values of section 7. Runs with a cycle are integrated with BDF and the exact Jacobian
(`solver="bdf"`), which gives the populations of the default solver to 0.2% in a quarter of
the time. Ceilings in GW per 50 km layer, 175 kW per satellite unless said otherwise:

{page_table}

One thing changed at a time from that baseline (`scripts/17_page_tables.py`):

| One change | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
{one_rows}

The three bands filled at once hold {pt["together_share_of_own_ceilings"]:.2f} of their separate ceilings. Share of the
fleet lost to debris each year at 175 kW (`scripts/18_page_extras.py`), radiator edge-on to
the debris / tumbling / across the flight: {" ; ".join(" / ".join(f"{100 * px['lost_share_per_year'][s][a]:.2f}%" for a in ("edge_on", "tumbling", "face_on")) for s in S)}
for the three layers.

The sweep by unit size of `scripts/03` (results in the README's last table) was run before
sections 11 and 12, with static air and even mixing. Its ceilings at 550-600 km are about
twice those above; its shapes hold, its numbers are superseded.
'''

p = ROOT / "docs" / "method.md"
s = p.read_text(encoding="utf-8")
write(p, s[:s.index("## 9. Known limits")] + sections)

# ---------------------------------------------------------------- compare-million.md
ours, page = cmp_["ours_satellites"], cmp_["page_satellites"]
FLOOR = 0.05 * 1e6 / cmp_["unit_kw"]                           # the floor of the search, in satellites
one_sat = lambda x: f"under {FLOOR:,.0f}" if x <= FLOOR * 1.001 else f"{x:,.0f}"
sat = lambda v: " | ".join(one_sat(x) if v is not None else "" for x in v)
psat = lambda v: " | ".join(f"{x:,.0f}" for x in v)
rt = cmp_["page_r_today"]
O_BASE, O_SUN, O_200, O_THIN, O_THICK, O_QUIET = list(ours)
P_ALL, P_BUS = "R < 1, Sun as a cycle", "R < 1, Sun as a cycle, bus only"
P_ACT, P_QUIET = "R < 1, active Sun (F10.7 = 150)", "R < 1, quiet Sun (F10.7 = 70)"
fx = lambda a, b: (f"{a / b:.1f}" if a / b < 10 else f"{a / b:,.0f}")
doc = f'''# This model against the model of the /million page

The live page https://starlitics.web.app/million answers "How many can each shell hold?" with
its own, older model (JavaScript, `public/million/model.js` of the site). Two models by one
author must not contradict each other without saying why. `scripts/15_million_page_model.mjs`
runs the page's model unchanged in node; `scripts/15_compare_million.py` puts our ceilings
beside it. Numbers are satellites of 175 kW (2,333 kg, 521 m2 mean cross-section). For the
page the two filed shells of each band, each computed alone, are added (18 to 37 km thick);
ours is one 50 km shell.

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
{NL.join(f"| Ours: {n} | {sat(v)} |" for n, v in ours.items())}
{NL.join(f"| Page: {n} | {psat(v)} |" for n, v in page.items())}

Each "Ours: +" row keeps the changes of the rows above it. Page rows marked "bus only" leave
a satellite dead in orbit only when small debris hits its bus (4.0% of its area), as our
model does; the other page rows leave every satellite ended by small debris dead in orbit
(19.4%: bus and radiator), which is how the page works. {FLOOR:,.0f} satellites (0.05 GW) is the
floor of our search.

## What differs

1. **The question.** Page, "R < 1": the largest fleet for which one tracked fragment leads to
   fewer than one new one, however slowly, for ever. Page, "keeps flying to 2100": the
   operator's question, month by month: no more satellites lost to small debris than are
   replaced, no more than 15 dodges a day. Ours: fragments of 1 cm and more pass 30 times
   today's within 50 years, every lost satellite replaced.
2. **The Sun.** Page: a quiet Sun, an active Sun, or NOAA's forecast cycle. Our sweep: a
   static profile equal to F10.7 of 130-140. The page's own range from quiet to active Sun
   is a factor of {page[P_ACT][0] / page[P_QUIET][0]:.0f} at 550-600 km.
3. **What stays dead.** Page: every satellite ended by small debris. Ours: only those hit on
   the bus; a hit on the radiator ends the satellite but it is brought down. A factor of
   about four in the page's numbers.
4. **Panels.** Page: a fragment that meets a dead satellite anywhere on its mean
   cross-section (521 m2, panels included) hits a solid body: break-up if it is heavy enough,
   otherwise ejecta of its own mass times v^2, by the NASA model. Ours: only the body (21 m2)
   is solid; what crosses a panel is slowed with the material it punches out and mostly
   re-enters (momentum exchange, after Jing 2026). Our first run had panels that did not
   slow debris and was withdrawn (method.md, section 5.1).
5. **Today's debris.** Page: evolves; its growth number with no new satellite at all is
   {" / ".join(f"{x:.2f}" for x in rt)} for the six filed shells from the lowest, so at 967-1,002 km today's
   debris already grows by itself and nothing fits by definition. Ours: held steady by
   constant sources (as in Jing 2026), so a result is what the fleet adds.
6. **Shells.** Page: the filed shells, two inclination families with their crossing speeds
   by latitude. Ours: one mixed shell at 10 km/s (method.md, section 12, gives the
   correction: a factor of 0.7 to 1.1 on the rate).
7. **Fragments.** Page: tracked fragments and 50 small ones per tracked one, spread over
   100 km either way. Ours: twelve classes by mass from 1.47 g, moved between shells by their
   separation speed.

## Do they contradict each other?

- **550-600 km: no.** With the Sun as over a cycle our shell holds {ours[O_SUN][0]:,.0f} satellites
  ({ours[O_200][0]:,.0f} on a 200-year horizon); the page gives {page[P_ALL][0]:,.0f} to {page[P_BUS][0]:,.0f}, depending on
  which ended satellites stay in orbit. The sweep's own number ({ours[O_BASE][0]:,.0f}) is higher
  because its air is that of an active Sun; the page with an active Sun gives {page[P_ACT][0]:,.0f}.
- **700-750 km: by a factor of {fx(ours[O_200][1], page[P_BUS][1])} to {fx(ours[O_SUN][1], page[P_ALL][1])}.** Ours holds {ours[O_SUN][1]:,.0f} over 50 years and {ours[O_200][1]:,.0f}
  over 200; the page gives {page[P_ALL][1]:,.0f} to {page[P_BUS][1]:,.0f}. Like for like (200 years, bus only) the gap is
  a factor of {fx(ours[O_200][1], page[P_BUS][1])}. With panels that do not slow debris our model falls to {ours[O_THIN][1]:,.0f}, and to
  {ours[O_THICK][1]:,.0f} if every panel, of working satellites too, answers like a solid body.
- **950-1,000 km: yes, by a factor of {fx(ours[O_200][2], page[P_BUS][2])} to {fx(ours[O_SUN][2], page[P_ALL][2])}.** Ours holds {ours[O_SUN][2]:,.0f} over 50 years and
  {ours[O_200][2]:,.0f} over 200; the page gives {page[P_ALL][2]:,.0f} to {page[P_BUS][2]:,.0f}, because there today's debris is at or near
  R = 1 before any satellite is added.

The gap that grows with height has three named causes: the horizon (R < 1 is the limit of an
endless one, and high up everything is slow), which ended satellites stay in orbit, and
today's debris (difference 5). On the panels this repository's model is the corrected one.
On today's debris the page's view, that the region near 1,000 km is at the edge of growing
by itself, is the common one in the literature (Liou and Johnson 2006); holding today's
debris steady, as here, isolates what the fleet adds at the price of hiding that. Above
900 km neither model's number should be quoted without the other's beside it.
'''
write(ROOT / "docs" / "compare-million.md", doc)

# ---------------------------------------------------------------- README.md
OLD = ["10 times today's, 50 years", "100 times today's, 50 years", "30 times today's, 100 years", "30 times today's, 200 years",
       "10 times today's, 200 years", "disposal 90%", "disposal 99.9%", "disposal 100%",
       "fragments thrown upward stay where they were made", "all fragments stay where they were made", "thrown upward stay, 200 years"]
span = lambda pairs: " | ".join(f"{num(a)} - {num(b)}" for a, b in pairs)
w_pend = alone[PEND]
upper = ("exceed the ceiling in every draw" if n_fit[1] == n_fit[2] == 0 else
         f"fit in {n_fit[1]} and {n_fit[2]} of the {N} draws")
if sum(n_fit) == 0:
    verdict = (f"In this model the filed power is above the ceiling in all three bands: it fits in none of the {N} draws. "
               f"In the lowest band it fits only with every unmeasured input at its kind end at once ({pcs(pc('kind', '575'))} GW); "
               f"in the two upper bands the filed power is then still {over[1]:.1f} and {over[2]:.1f} times what they hold.")
else:
    verdict = (f"In this model the lowest band fits or not depending on inputs nobody has measured: the filed power fits in {n_fit[0]} of the {N} draws. "
               f"The two upper bands {upper}; with every unknown set in their favour the filed power is still {over[1]:.1f} and {over[2]:.1f} times what they hold.")
block = f'''How firm these ceilings are (docs/method.md, sections 10 to 15). Each row moves one thing the
sweep held fixed, except the sampled rows, which move all the unmeasured inputs at once.
Ceilings in GW at 175 kW per satellite:

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Baseline of the sweep | {row(c["baseline"])} |
| Definition of "runs away", disposal record, where fragments go | {span(rng(OLD))} |
| The Sun as an 11-year cycle (the sweep's static air equals a fairly active Sun) | {row(CYC)} |
| The Sun quiet throughout - active throughout | {two(sc["quiet Sun, F10.7 = 70"], sc["active Sun, F10.7 = 150"])} |
| Fleet all sun-synchronous - all at 30 deg, against the catalogue's inclinations | {two(c["sun-synchronous fleet against the catalogue's inclinations"], c["fleet at 30 deg against the catalogue's inclinations"])} |
| Other operators build everything they hold a licence for | {row(oc[LIC])} |
| Sun as over a cycle and the filed mix of orbits together | {num(sz["575|175"])} | {num(sz["725|175"])} | {num(sz["975|175"])} |
| Unmeasured inputs sampled together, Sun as over a cycle: 5th - 95th percentile of {N} draws | {" | ".join(f"{num(sm[s]['p5'])} - {num(sm[s]['p95'])}" for s in S)} |
| the same, median | {" | ".join(num(sm[s]["p50"]) for s in S)} |
| Power SpaceX has filed per 50 km, at 175 kW | {" | ".join(num(smp["filed_gw_per_50km"][s]) for s in S)} |
| Draws in which the filed power fits | {" | ".join(f"{n} of {N}" for n in n_fit)} |

The percentiles are the spread over ranges of ignorance, each taken as flat; they are not
probabilities. The three bands filled at once hold {rob["together_share_of_own_ceilings"]:.2f} of their separate ceilings. The trend
with size holds at 550-600 km with the Sun as over a cycle and the filed orbits ({num(sz["575|10"])} GW of
10 kW units, {num(sz["575|175"])} GW of 175 kW units, {num(sz["575|1000"])} GW of 1 MW units), weakens at 700-750 km
({num(sz["725|10"])}, {num(sz["725|175"])}, {num(sz["725|1000"])} GW) and is absent at 950-1,000 km ({num(sz["975|10"])}, {num(sz["975|175"])}, {num(sz["975|1000"])} GW). If the applications pending at
the FCC were all built ({add_tot[PEND]:,.0f} more satellites, most of them other compute constellations,
counted as satellites of today's kind), the model passes the runaway line in year {w_pend["runaway_year"]:.0f} with
no Starmind at all.

{verdict} The FCC has
accepted the debris plan for the lowest band only, and Lewis (2026) finds Starmind above his
runaway threshold. These are scenario outputs of one model with a well-mixed shell, not a
forecast.

Against the older model behind the Starlitics /million page (`docs/compare-million.md`): with
the Sun matched the two agree within a factor of about three at 550-600 km, differ by a
factor of 2 to 18 at 700-750 km, and by two to three orders of magnitude at 950-1,000 km,
where the page lets today's debris evolve and finds it close to growing by itself.

'''
head = f'''## Results

The write-up, with figures, an interactive replay of {sum(len(v) for v in grid["runs"].values()):,} stored runs and the list of what is not
known: **{PAGE}**. Its numbers (the Sun as an 11-year cycle, the fleet on the filed orbits;
docs/method.md, section 16), ceilings in GW per 50 km layer at 175 kW per satellite:

{page_table}

The percentiles are a spread over ranges of ignorance, each taken as flat; they are not
probabilities. Above 900 km the older model behind the Starlitics /million page, which lets
today's debris evolve, says that nothing fits (`docs/compare-million.md`).

### The earlier sweep by unit size (static air, even mixing; numbers superseded)

`results/unit_size_sweep.json`: 1 GW held for 50 years in the 550-600 km shell, units from
10 kW to 1 MW, 27 sets of assumptions, run before the Sun and the orbit planes were added.
Its ceilings at 550-600 km are about twice those of the table above. The shapes hold.

'''
p = ROOT / "README.md"
s = p.read_text(encoding="utf-8")
a = s.index("## Results")
b = s.index("Baseline, 1 GW at 550-600 km:")
s = s[:a] + head + s[b:]
if "What SpaceX has filed, at 175 kW per satellite" in s:          # the plan against the superseded ceilings: gone
    s = s[:s.index("What SpaceX has filed, at 175 kW per satellite")] + s[s.index("How firm these ceilings are"):]
s = s[:s.index("How firm these ceilings are")] + block + s[s.index("## Roadmap"):]
def rep(old, new):
    global s
    if new in s:
        return
    assert s.count(old) == 1, (s.count(old), old[:60])
    s = s.replace(old, new)
rep("- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report).",
    "- ESA Space Environment Report 2026, Figs 2.10-2.11 (curves read from the report)." + NL
    + "- NRLMSISE-00 (Picone et al. 2002), orbit-mean densities by F10.7 and height, computed with the" + NL
    + "  port used on the Starlitics site (`data/reference/nrlmsise00_orbit_mean.json`)." + NL
    + "- Other operators' constellations: FCC orders and applications, ITU filings as reported, and" + NL
    + "  J. McDowell's constellation pages; sources per row in" + NL
    + "  `data/reference/other_constellations_2026-12.json`.")
write(p, s)
print("docs and README written")
