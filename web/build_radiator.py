"""Build /compute/radiator: the radiator study as a page. Same order as /compute: the finding, why, where it holds, the paper.

Reads   results/radiator_roll.json (scripts/22), results/radiator_stream.json (scripts/25), web/page/radiator.html
Writes  <site>/compute/radiator.html and radiator-results.json. Run by web/build_page.py, or alone:
        python web/build_radiator.py [path to the site's public folder]
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shell

ROOT = Path(__file__).resolve().parents[1]
DATE, REPO = "14 December 2026", "https://github.com/g0vv/leo-compute-capacity"
R = lambda name: json.loads((ROOT / "results" / name).read_text(encoding="utf-8"))
INK, ICE, FRAG, AMBER, DIM = "#eef1f5", "#7dccf2", "#ff8a6e", "#ffb347", "#9aa1ab"


def side_view(plate, normal, sun, dirs, area, n=110):
    """The plate and a stream of fragments seen from the side, flight to the right: the geometry of the opening picture."""
    L = math.sqrt(area)
    e = np.cross(normal, sun)
    rng = np.random.default_rng(22)
    K, W, H = 10, 400, 210
    X = lambda v: W / 2 + K * v[1]
    Y = lambda v: H / 2 - K * v[0]
    passing, hits, dots = [], [], []
    for d in dirs[:n]:
        a = np.cross(d, [1, 0, 0] if abs(d[0]) < .9 else [0, 1, 0])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        r, f = 10.5 * math.sqrt(rng.random()), 2 * math.pi * rng.random()
        p = a * r * math.cos(f) + b * r * math.sin(f)
        s = -p @ normal / (d @ normal)
        x = p + s * d
        hit = abs(x @ sun) < L / 2 and abs(x @ e) < L / 2
        start, end = p - 60 * d, (x if hit else p + 60 * d)
        (hits if hit else passing).append(f"M{X(start):.1f} {Y(start):.1f}L{X(end):.1f} {Y(end):.1f}")
        if hit:
            dots.append(f'<circle cx="{X(x):.1f}" cy="{Y(x):.1f}" r="2.6"/>')
    corners = " ".join(f"{X(v):.1f},{Y(v):.1f}" for v in (L / 2 * (i * sun + j * e) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))))
    return (f'<svg class="side" viewBox="0 0 {W} {H}" style="--vw:{W}" role="img" aria-label="{plate} plate seen from the side with {len(hits)} of {n} fragments hitting it">'
            f'<path d="{"".join(passing)}" stroke="{FRAG}" stroke-opacity=".28" fill="none"/><polygon points="{corners}" fill="#93a0ac" stroke="#fff" stroke-width="1.2"/>'
            f'<path d="{"".join(hits)}" stroke="{FRAG}" stroke-opacity=".85" fill="none"/><g fill="{AMBER}">{"".join(dots)}</g></svg>'), len(hits), n


def kilowatts(v, cols=8, side=24, gap=4):
    """One square per kilowatt, the last one cut to the fraction left over."""
    n = math.ceil(v)
    w, h = cols * (side + gap) - gap, math.ceil(n / cols) * (side + gap) - gap
    cells = "".join(f'<rect x="{(i % cols) * (side + gap)}" y="{(i // cols) * (side + gap)}" width="{side * min(1, v - i):.1f}" height="{side}"/>' for i in range(n))
    return f'<svg class="units" viewBox="0 0 {w} {h}" style="--vw:{w}" aria-hidden="true">{cells}</svg>'


def seasons(ref):
    """Exposure and absorbed heat through the year for one and the same 160 m2 plate."""
    out, W, H = "", 440, 250
    for title, unit, key, top, ticks in (("Seen by tracked debris", "m²", "seasonal_exposure_m2", 160, (0, 50, 100, 150)), ("Earth's heat absorbed", "kW", "seasonal_ir_kw", 35, (0, 10, 20, 30))):
        L, B, T = 40, 30, 34
        X = lambda i: L + (W - L - 8) * i / 48
        Y = lambda v: H - B - (H - B - T) * v / top
        body = f'<text x="0" y="14" fill="{INK}" font-size="15" font-weight="600">{title}, {unit}</text>'
        body += "".join(f'<path d="M{L} {Y(v):.1f}H{W - 8}" stroke="#23272e"/><text x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{v}</text>' for v in ticks)
        body += "".join(f'<text x="{X(i):.1f}" y="{H - 8}" text-anchor="{a}">{t}</text>' for i, t, a in ((0, "March", "start"), (12, "June", "middle"), (24, "Sept", "middle"), (36, "Dec", "middle"), (48, "March", "end")))
        for row, co, name in zip(ref[key], (ICE, INK), ("flat", "standing")):
            pts = row + row[:1]
            body += f'<path d="M{"L".join(f"{X(i):.1f} {Y(v):.1f}" for i, v in enumerate(pts))}" fill="none" stroke="{co}" stroke-width="2.4"/>'
            up = (key == "seasonal_ir_kw") == (name == "flat")
            body += f'<text x="{X(24):.1f}" y="{Y(max(pts)) - 9 if up or name == "standing" else Y(max(pts)) - 12:.1f}" text-anchor="middle" fill="{co}" font-size="14" font-weight="600">{name}</text>'
        out += f'<svg viewBox="0 0 {W} {H}" font-size="13" fill="{DIM}" role="img" aria-label="{title} through the year">{body}</svg>'
    return f'<div class="pairfig">{out}</div>'


def from_above(az):
    """Share of the flux by direction, seen from above, flight upwards."""
    share, step, top = az["share"], az["step_deg"], max(az["share"])
    W, H, cx, cy, rad = 440, 300, 220, 232, 190
    P = lambda deg, r: (cx + r * math.sin(math.radians(deg)), cy - r * math.cos(math.radians(deg)))
    body = ""
    for i, v in enumerate(share):
        a = az["start_deg"] + i * step
        if v <= 0:
            continue
        r = rad * math.sqrt(v / top)                                            # area of a wedge, not its length, carries the share
        (x0, y0), (x1, y1) = P(a, r), P(a + step, r)
        body += f'<path d="M{cx} {cy}L{x0:.1f} {y0:.1f}A{r:.1f} {r:.1f} 0 0 1 {x1:.1f} {y1:.1f}Z" fill="{FRAG}" fill-opacity=".85" stroke="#000" stroke-width=".8"/>'
    for a, t in ((-90, "90° left"), (-60, "60°"), (-30, "30°"), (0, "dead ahead"), (30, "30°"), (60, "60°"), (90, "90° right")):
        x, y = P(a, rad + (14 if a else 12))
        anchor = "middle" if abs(a) < 20 else ("end" if a < 0 else "start")
        body += f'<text x="{min(max(x, 2 if a > 0 else 46), W - 50 if a > 0 else W):.0f}" y="{y + 4:.0f}" text-anchor="{anchor}">{t}</text>'
    body += f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{INK}"/><text x="{cx}" y="{cy + 22}" text-anchor="middle" fill="{INK}">the satellite, flying up the page</text>'
    return f'<svg class="fit" viewBox="0 0 {W} {H}" font-size="13" fill="{DIM}" role="img" aria-label="Directions debris comes from, seen from above">{body}</svg>'


def build(site):
    roll, stream = R("radiator_roll.json"), R("radiator_stream.json")
    ref, scan, m = roll["runs"]["reference"], roll["runs"]["roll_scan"], stream["moment"]
    need = next(x for x in roll["matched"] if x["temperature_c"] == 60 and x["ir_load"] == "peak")
    (area_f, area_s), (seen_f, seen_s) = need["physical_m2"], need["exposure"][0]["effective_m2"]
    (same_f, same_s), (heat_f, heat_s) = ref["exposure_m2"], ref["ir_kw"]
    less, more, even = 1 - seen_f / seen_s, area_f / area_s - 1, stream["breakeven_isotropic_share"]["60 C, peak"]
    assert round(100 * less) == 87 and f"{100 * more:.1f}" == "6.7" and 0.95 < even < 0.96
    assert abs(area_f * stream["yearly_share"][0] - seen_f) < 1e-6
    within = stream["elevation"]["within"]
    normal = {k: np.array(m[k]) for k in ("flat", "standing", "sun")}
    dirs = np.array(m["directions"])
    side_s, hit_s, n = side_view("Standing", normal["standing"], normal["sun"], dirs, area_s)
    side_f, hit_f, _ = side_view("Flat", normal["flat"], normal["sun"], dirs, area_f)

    # the same plate turned in steps of 5 degrees, then sized for its own mean heat load at 60 C (equation 3)
    emitted = 2 * .9 * 5.670374419e-8 * 333.15 ** 4
    sized = [175000 / (emitted - q * 1000 / 160) for q in scan["ir_kw"]]
    mean_need = next(x for x in roll["matched"] if x["temperature_c"] == 60 and x["ir_load"] == "mean")["physical_m2"]
    assert abs(sized[0] - mean_need[0]) < .1 and abs(sized[-1] - mean_need[1]) < .1
    data = dict(moment=dict(flat=m["flat"], standing=m["standing"], sun=m["sun"], u=m["argument_of_latitude_deg"]), directions=m["directions"][:1000],
                yearly=stream["yearly_share"], area=[area_f, area_s], even=even, scan=dict(deg=scan["roll_deg"], seen=[e * a / 160 for e, a in zip(scan["exposure_m2"], sized)], need=sized))

    def row(cls, title, unit, x, y, fmt):
        top = max(x, y)
        return (f'<div class="sr {cls}"><div class="l"><b>{fmt(x)}</b><i style="--w:{x / top:.4f}"></i></div><h2>{title}<small>{unit}</small></h2>'
                f'<div class="r"><i style="--w:{y / top:.4f}"></i><b>{fmt(y)}</b></div></div>')
    score = row("frag", "Seen by debris", "square metres, yearly mean", seen_s, seen_f, lambda v: f"{v:.0f}") + row("pow", "Radiator to build", "square metres for the same cooling", area_s, area_f, lambda v: f"{v:.0f}")

    why = f'''
<div class="reason">
  <div class="rl">{side_s}<b class="fig-n frag">{100 * stream["yearly_share"][1]:.0f}%</b><span>of a standing radiator faces the stream, averaged over a year</span></div>
  <div class="rm"><h3>Debris flies level</h3>
    <p>At one height everything moves along near-circular orbits, so nothing climbs or falls much. <b>{100 * within["5"]:.0f}%</b> of the tracked stream arrives within 5 degrees of level, {100 * within["1"]:.0f}% within one degree.</p>
    <p>A standing plate takes it full on. A flat one turns its edge to it. These are the same two plates as above, seen from the side.</p></div>
  <div class="rr">{side_f}<b class="fig-n frag">{100 * stream["yearly_share"][0]:.0f}%</b><span>of a flat one does. Keeping its edge to the Sun makes it lean, so not zero.</span></div>
</div>
<div class="reason">
  <div class="rl">{kilowatts(heat_s)}<b class="fig-n pow">{heat_s:.1f} kW</b><span>of the Earth's warmth soaks into a standing plate of 160 m²</span></div>
  <div class="rm"><h3>The flat one looks at a warm planet</h3>
    <p>A radiator cools by glowing in the infrared. The Earth glows back. Lying flat, one whole face looks down at it and takes in <b>{heat_f - heat_s:.0f} kW</b> more.</p>
    <p>To shed the same 175 kilowatts at 60 °C it has to be a little larger: {area_f:.0f} m² in place of {area_s:.0f}. Each square is one kilowatt.</p></div>
  <div class="rr">{kilowatts(heat_f)}<b class="fig-n pow">{heat_f:.1f} kW</b><span>into a flat one of the same size</span></div>
</div>'''

    weak = "".join(f"<li><b>{h}</b>{p}</li>" for h, p in [
        ("The dangerous sizes are not in the catalogue", "Directions come from objects of about 10 cm and up. Holes are made by pieces of millimetres and centimetres. An ESA model study from 2001 found those also keep within about 5 degrees of level, but for another orbit and another decade [4]."),
        ("Meteoroids ignore the plane", "Natural grains come from deep space, not from orbits around the Earth, so they do not arrive level. The same study has them making most of the holes in aluminium 20 microns to 1 millimetre deep. Turning the plate does little against those."),
        ("Exposed area is not risk", "We count how much of the plate faces the stream. We do not say how many pieces arrive, which of them get through, or whether the cooling survives."),
        ("Nobody has shown a satellite can fly this", "The solar arrays, the body and the antennas have needs of their own. Both attitudes here are geometry, not a flight plan."),
        ("The plate is ideal", "It is thin, evenly warm and alone. There is no reflected sunlight, no shadow from the rest of the satellite, no pipes and no drag."),
        ("The saving changes with the season", f"The same 160 m² plate, laid flat, shows debris anything from {min(ref['seasonal_exposure_m2'][0]):.1f} to {max(ref['seasonal_exposure_m2'][0]):.0f} m² during the year. Shift the orbit by an hour of local time and the yearly saving goes from 88% to 86%."),
    ])

    def table(head, rows):
        return ('<div class="tw"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")
    runs = roll["runs"]

    def save(*keys):
        v = sorted({f'{100 * (1 - runs[k]["exposure_m2"][0] / runs[k]["exposure_m2"][-1]):.1f}' for k in keys})
        return (v[0] if len(v) == 1 else f"{v[0]}–{v[-1]}") + "%"
    t_same = table(["One plate of 160 m²", "Standing", "Flat"], [["Seen by tracked debris, yearly mean", f"{same_s:.1f} m²", f"{same_f:.1f} m²"], ["Earth infrared absorbed, yearly mean", f"{heat_s:.1f} kW", f"{heat_f:.1f} kW"]])
    t_need = table(["Plate temperature", "Standing", "Flat", "Extra area", "Seen by debris", "Even at"], [
        [f'{x["temperature_c"]} °C', f'{x["physical_m2"][1]:.1f} m²', f'{x["physical_m2"][0]:.1f} m²', f'+{100 * x["area_increase_fraction"]:.1f}%', f'−{100 * x["exposure"][0]["reduction_fraction"]:.1f}%', f'{100 * stream["breakeven_isotropic_share"][str(x["temperature_c"]) + " C, peak"]:.0f}%']
        for x in roll["matched"] if x["ir_load"] == "peak"])
    t_iso = table(["Share of the flux that is isotropic", "Standing", "Flat", "Change"], [
        [f'{100 * e["isotropic_fraction"]:.0f}%', f'{e["effective_m2"][1]:.1f} m²', f'{e["effective_m2"][0]:.1f} m²', f'{"−" if e["reduction_fraction"] > 0 else "+"}{100 * abs(e["reduction_fraction"]):.1f}%'] for e in need["exposure"]])
    nodes = roll["checks"]["nodes"]
    t_check = table(["Check, plate of 160 m²", "Saving"], [["Reference: 360 strips of latitude, 48 dates", save("reference")], ["Twice as many strips", save("fine")], ["Half as many strips, 12 dates", save("coarse")], ["Debris only, without separated parts", save("debris_only")],
                     ["Band of 20 / 5 / 1 km instead of 50", save("band_20", "band_5", "band_1")], ["Ascending node at 17 h / 19 h", save("hour_early", "hour_late")], ["Height of 565 / 585 km", save("at_565", "at_585")],
                     [f'Second method: {nodes[-1]["relative_nodes"]} relative nodes, no strips', f'{100 * (1 - nodes[-1]["exposure_m2"][0] / nodes[-1]["exposure_m2"][1]):.1f}%']])

    fills = dict(NAV=shell.nav("/compute"), ICON=shell.ICON, DATE=DATE, REPO=REPO, REPO_TEXT=REPO.replace("https://", ""), SCORE=score, WHY=why, WEAK=weak, DATA=json.dumps(data, separators=(",", ":")),
                 LESS=f"{100 * less:.0f}", MORE=f"{100 * more:.1f}", EVEN=f"{100 * even:.0f}", AREA_S=f"{area_s:.0f}", AREA_F=f"{area_f:.0f}", SIDE_S=f"{math.sqrt(area_s):.1f}", SIDE_F=f"{math.sqrt(area_f):.1f}", SEEN_S=f"{seen_s:.1f}", SEEN_F=f"{seen_f:.1f}",
                 SAME_S=f"{same_s:.1f}", SAME_F=f"{same_f:.1f}", HEAT_D=f"{heat_f - heat_s:.1f}", HALF=f'{100 * need["exposure"][2]["reduction_fraction"]:.0f}', RADIAL=f'{100 * ref["fixed_RTN_m2"][0] / 160:.1f}',
                 W1=f'{100 * within["1"]:.0f}', W5=f'{100 * within["5"]:.0f}', A60=f'{100 * stream["azimuth"]["within_of_ahead"]["60"]:.0f}', LAT=f'{math.degrees(math.asin(math.sin(math.radians(97.7)) * math.sin(math.radians(m["argument_of_latitude_deg"])))):.0f}',
                 DRAWN_S=f'{100 * m["seen_share"][1]:.0f}', DRAWN_F=f'{100 * m["seen_share"][0]:.0f}', YEAR_S=f'{100 * stream["yearly_share"][1]:.0f}', YEAR_F=f'{100 * stream["yearly_share"][0]:.0f}', OBJECTS=f'{ref["objects"]:,}',
                 T_SAME=t_same, T_NEED=t_need, T_ISO=t_iso, T_CHECK=t_check, SEASONS=seasons(ref), ABOVE=from_above(stream["azimuth"]), MEANAREA=f'{100 * next(x for x in roll["matched"] if x["temperature_c"] == 60 and x["ir_load"] == "mean")["area_increase_fraction"]:.1f}')
    out = Path(site) / "compute"
    ver = shell.copy_assets(out, extra=fills["DATA"])
    cite = lambda text: re.sub(r" \[(\d)\]", r'&nbsp;<a class="c" href="#r\1">[\1]</a>', text)
    page = cite((ROOT / "web" / "page" / "radiator.html").read_text(encoding="utf-8"))
    fills["WEAK"] = cite(weak)
    for k, v in {**fills, "VER": ver}.items():
        page = page.replace(f"%%{k}%%", v)
    assert "%%" not in page, page[page.index("%%"):][:60]
    (out / "radiator.html").write_text(page, encoding="utf-8")
    (out / "radiator-results.json").write_text(json.dumps(dict(roll=roll, stream=stream), separators=(",", ":")), encoding="utf-8")
    print(f"written {out / 'radiator.html'}: {len(page.encode()) / 1000:.0f} kB; side views {hit_s} and {hit_f} of {n}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "firebase" / "public")
