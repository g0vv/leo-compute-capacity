"""The upper half of /compute: the finding, why it comes out so, and where it holds. Everything is drawn from
results/finding_runs.json (scripts/24), paired_runs.json (scripts/20) and mass_resolution.json (scripts/21).
Left is always the fleet of many small satellites, right the fleet of few big ones."""
import json
import math

CASES = {
    "baseline": ("Baseline", "Every uncertain input at its middle value. The body of a satellite grows more slowly than its power: 100 times the power, 22 times the body."),
    "radiator_survives": ("A hole in the radiator is survivable", "A fragment that punctures the radiator no longer ends the satellite."),
    "linear_body": ("Body grows in step with power", "100 times the power now takes 100 times the body, so a big satellite is no longer the smaller target."),
    "higher_yield": ("Break-ups make 3.5 times the fragments", "Every shattered object throws out 3.5 times as many pieces as NASA's standard model says."),
    "no_balance_terms": ("No topping-up of the background", "The terms that keep today's debris roughly level are switched off. Today's working satellites are still replaced."),
}
# Orders the model cannot settle: at 950-1,000 km splitting the mass classes flips the baseline (scripts/21),
# and with a survivable radiator the two fleets differ by less than that flip.
OPEN = {("baseline", 975), ("radiator_survives", 975)}


def table_of(paired):
    return {(r["case"], int(r["shell_km"]), int(r["unit_kw"])): r for r in paired["rows"] if r["target_gw"] == 1}


def facts(paired):
    """Numbers quoted in the text, with the claims they carry checked here."""
    t = table_of(paired)
    ratios = {}
    for case in CASES:
        for km in (575, 725, 975):
            a, b = t[case, km, 10], t[case, km, 1000]
            if a["stop_year"] is None and b["stop_year"] is None:
                ratios[case, km] = (b["excess_fragment_years"] / a["excess_fragment_years"], b["lost_mw_per_year"] / a["lost_mw_per_year"])
    assert all(p > 1 for _, p in ratios.values())
    assert all(ratios[c, 575][0] < 1 for c in CASES)
    return dict(ratios=ratios, power=(min(p for _, p in ratios.values()), max(p for _, p in ratios.values())), pairs=len(ratios), t=t)


def opening(runs, f):
    a, b = (next(r for r in runs["rows"] if r["shell_km"] == 575 and r["unit_kw"] == kw) for kw in (10, 1000))
    data = dict(edges=runs["h_edges_km"][:-1], sides=[dict(n=r["target_satellites"], kw=r["unit_kw"], fleet=r["fleet"], hits=r["hits"],
                extra=[[round(v) for v in row] for row in r["extra_by_shell"]]) for r in (a, b)])
    less, more = a["mean_extra"] / b["mean_extra"], b["lost_mw_per_year"] / a["lost_mw_per_year"]
    assert 4.8 < less < 5.2 and 58 <= round(more) <= 59

    def row(cls, title, unit, x, y, fmt):
        top = max(x, y)
        return (f'<div class="sr {cls}"><div class="l"><b>{fmt(x)}</b><i style="--w:{x / top:.4f}"></i></div><h2>{title}<small>{unit}</small></h2>'
                f'<div class="r"><i style="--w:{y / top:.4f}"></i><b>{fmt(y)}</b></div></div>')
    score = (row("frag", "Debris added", "fragments in orbit, 50-year mean", a["mean_extra"], b["mean_extra"], lambda v: f"{v:,.0f}")
             + row("pow", "Power lost to hits", "megawatts a year", a["lost_mw_per_year"], b["lost_mw_per_year"], lambda v: f"{v:.1f}"))
    live = [f'<p class="live"><b id="live-frag-{i}">0</b> fragments added<br><b id="live-hit-{i}">0</b> satellites lost to hits<br><b id="live-mw-{i}">0</b> MW gone with them</p>' for i in (0, 1)]
    return dict(data=json.dumps(data, separators=(",", ":")), score=score, live0=live[0], live1=live[1], times=f"{more:.0f}", a=a, b=b)


# ---------------------------------------------------------------- why
def squares(n, side, gap, cols, cls):
    rows = math.ceil(n / cols)
    w, h = cols * (side + gap) - gap, rows * (side + gap) - gap
    cells = "".join(f'<rect x="{(i % cols) * (side + gap):.2f}" y="{(i // cols) * (side + gap):.2f}" width="{side:.2f}" height="{side:.2f}"/>' for i in range(n))
    return f'<svg class="{cls}" viewBox="0 0 {w:.2f} {h:.2f}" style="--vw:{w:.1f}" aria-hidden="true">{cells}</svg>'


STAR = "0,-11 1.8,-2.9 9.5,-5.5 3.3,0 9.5,5.5 1.8,2.9 0,11 -1.8,2.9 -9.5,5.5 -3.3,0 -9.5,-5.5 -1.8,-2.9"


def star_level(share):
    """Height below which this share of the star's area lies, so that a part-filled star is filled by area."""
    pts = [tuple(map(float, p.split(","))) for p in STAR.split()]

    def area(poly):
        return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]))) / 2

    def below(y):
        out = []
        for p, q in zip(pts, pts[1:] + pts[:1]):
            if p[1] >= y:
                out.append(p)
            if (p[1] >= y) != (q[1] >= y):
                k = (y - p[1]) / (q[1] - p[1])
                out.append((p[0] + k * (q[0] - p[0]), y))
        return out
    lo, hi = -11.0, 11.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if area(below(mid)) / area(pts) > share else (lo, mid)
    return lo


def bursts(n, cols, cell=44):
    """One star per satellite shattered, all at one size; the last one is filled only as far as the count goes."""
    whole, part = int(n), n - int(n)
    total = max(1, round(n))
    at = lambda i: f'transform="translate({(i % cols + .5) * cell:.1f} {(i // cols + .5) * cell:.1f}) scale({cell / 26:.3f})"'
    marks = "".join(f'<polygon points="{STAR}" {at(i)}/>' for i in range(total if whole else 0))
    if not whole:
        y = star_level(part)
        marks = (f'<clipPath id="share"><rect x="-12" y="{y:.2f}" width="24" height="24"/></clipPath><g {at(0)}><polygon points="{STAR}" class="ghost"/>'
                 f'<polygon points="{STAR}" clip-path="url(#share)"/></g>')
    cols = min(cols, total)
    rows = math.ceil(total / cols)
    return f'<svg class="burst" viewBox="0 0 {cols * cell} {rows * cell}" style="--vw:{cols * cell}" aria-hidden="true">{marks}</svg>'


SPEED = 11.68                        # km/s, fleet against everything else at 550-600 km (results/flux_geometry.json)


def piece(r):
    """Smallest mass, kg, that brings 40 J/g to one of these satellites (13.3 kg per kW, equation 1)."""
    return 40e3 * r["unit_kw"] * 40 / 3 / (0.5 * (SPEED * 1000) ** 2)


def why(f, o):
    a, b = f["t"]["baseline", 575, 10], f["t"]["baseline", 575, 1000]
    ha, hb = o["a"]["hits_per_year"], o["b"]["hits_per_year"]
    na, nb = round(ha), round(hb)
    side = 46.0
    tiny = side / 10                                   # a hundredth of the power, a hundredth of the area
    return f'''
<div class="reason">
  <div class="rl">{bursts(a["breakups"], 7)}<b class="fig-n frag">{a["breakups"]:.0f}</b><span>small satellites shattered in 50 years</span></div>
  <div class="rm"><h3>Small ones shatter</h3>
    <p>A satellite breaks up when a fragment brings 40 joules for every gram of it. At {SPEED:.1f} km/s, a piece of about <b>{piece(a) * 1000:.0f} grams</b> does that to a satellite of 133 kg. One of 13 tonnes takes about <b>{piece(b):.0f} kilograms</b>. Pieces that heavy are few, and most are tracked, so they can be dodged.</p>
    <p>Each break-up throws out the fragments that hit the next satellite.</p></div>
  <div class="rr">{bursts(b["breakups"], 7)}<b class="fig-n frag">{b["breakups"]:.2f}</b><span>big satellites shattered in 50 years: about a one-in-seven chance that a single one does</span></div>
</div>
<div class="reason">
  <div class="rl">{squares(na, tiny, 3.2, 13, "units")}<b class="fig-n pow">{na} × 10 kW</b><span>knocked out every year, {ha * .01:.1f} MW in all</span></div>
  <div class="rm"><h3>Big ones cost more to lose</h3>
    <p>Most hits are too weak to shatter anything. They hole the radiator or damage the body, and the satellite is finished. The small fleet loses {na} satellites a year and the big one {nb}, so big ones are hit less often.</p>
    <p>But each big satellite takes <b>a hundred times the power</b> with it. Area here is power, drawn to one scale.</p></div>
  <div class="rr">{squares(nb, side, 5, 6, "units")}<b class="fig-n pow">{nb} × 1 MW</b><span>knocked out every year, {hb:.0f} MW in all. Over 50 years that is more than the whole gigawatt.</span></div>
</div>'''


# ---------------------------------------------------------------- does it hold
def cell(f, case, km):
    t = f["t"]
    a, b = t[case, km, 10], t[case, km, 1000]
    sa, sb = a["stop_year"], b["stop_year"]
    if sa and sb:
        return "none", "both stopped", f"30× the starting debris, years {sa:.0f} and {sb:.0f}"
    if sa or sb:
        big = sa is not None
        return ("less" if big else "more"), ("small fleet stopped" if big else "big fleet stopped"), f"30× the starting debris, year {(sa or sb):.0f}"
    d, p = f["ratios"][case, km]
    power = f"{p:.0f}× the power lost"
    if (case, km) in OPEN:
        return "none", "too close to call", power
    if d < 1:
        return "less", f"{100 * (1 - d):.0f}% less debris", power
    return "more", f"{d:.0f}× the debris" if d >= 3 else f"{d:.1f}× the debris", power


def holds(f, layers):
    head = "".join(f"<th scope='col'>{layers[str(k)]}</th>" for k in (575, 725, 975))
    body = ""
    for case, (name, _) in CASES.items():
        cells = ""
        for km in (575, 725, 975):
            kind, big, small = cell(f, case, km)
            on = case == "baseline" and km == 575
            cells += f'<td data-km="{layers[str(km)]}"><button type="button" class="{kind}" data-case="{case}" data-km="{km}" aria-pressed="{str(on).lower()}"><b>{big}</b><span>{small}</span></button></td>'
        body += f"<tr><th scope='row'>{name}</th>{cells}</tr>"
    return f'<table class="holds"><thead><tr><th><span>What changes</span></th>{head}</tr></thead><tbody>{body}</tbody></table>'


def weak(f, resolution):
    """The assumptions that carry the result, with what each one moves."""
    t, r = f["t"], f["ratios"]
    assert 0.15 < r["baseline", 725][0] < 0.22
    soft, hard = t["radiator_survives", 575, 1000]["lost_mw_per_year"], t["baseline", 575, 1000]["lost_mw_per_year"]
    fine = {(x["case"], int(x["shell_km"]), x["unit_kw"]): x["excess_fragment_years"] / 50 for x in resolution["rows"] if x["stop_year"] is None}
    coarse = {k: v["excess_fragment_years"] / 50 for k, v in t.items() if v["stop_year"] is None}
    assert fine["baseline", 975, 1000] < fine["baseline", 975, 10] and coarse["baseline", 975, 1000] > coarse["baseline", 975, 10]
    items = [
        ("Nobody has published what a hole does to these radiators",
         f"We assume one puncture ends the satellite. If it does not, the big fleet loses {soft:.1f} MW a year instead of {hard:.1f}. That is still {r['radiator_survives', 575][1]:.0f} times what the small fleet loses in the same test. Turning the radiator could keep most tracked debris off it: see the <a href='/compute/radiator'>second study</a>."),
        ("The body of a megawatt satellite is a guess",
         f"We scale it from the 175 kW design SpaceX has described. If the body grows in step with power, big satellites leave {r['linear_body', 725][0]:.0f} times the debris of small ones at 700–750 km, not a fifth of it."),
        ("Above 950 km the model cannot rank them",
         "Sorting fragments into 23 mass classes instead of 12 turns the baseline order round. Read every debris result in the right-hand column of the table as open. The power result stands."),
        ("A count is not a risk",
         "Every fragment from 1.5 grams up counts the same, whatever its mass, speed or height. The figure says how much debris there is, not how dangerous it is."),
        ("Equal targets, nearly equal power",
         f"Lost satellites take time to replace. On average {t['baseline', 575, 10]['mean_online_mw']:.0f} MW of the small fleet is working and {t['baseline', 575, 1000]['mean_online_mw']:.0f} MW of the big one. Above 950 km the gap grows to {t['baseline', 975, 10]['mean_online_mw']:.0f} against {t['baseline', 975, 1000]['mean_online_mw']:.0f}."),
        ("No one has flown such a fleet",
         "The collision code agrees with an independent model to rounding error in a shared test. That checks the arithmetic. It cannot check a fleet that does not exist."),
    ]
    return "".join(f"<li><b>{h}</b>{p}</li>" for h, p in items)


def series(paired):
    """Yearly counts behind the chart: control per case, then both fleets per case and height."""
    out = {"control": {}, "runs": {}, "text": {k: v[1] for k, v in CASES.items()}, "name": {k: v[0] for k, v in CASES.items()}}
    for r in paired["rows"]:
        if r["case"] not in CASES:
            continue
        if not r["target_gw"]:
            out["control"][r["case"]] = [round(v) for v in r["fragments"]]
        elif r["unit_kw"] in (10, 1000):
            out["runs"].setdefault(f'{r["case"]}|{int(r["shell_km"])}', {})[int(r["unit_kw"])] = dict(
                t=r["times"], f=[round(v) for v in r["fragments"]], stop=r["stop_year"], mean=(r.get("excess_fragment_years") or 0) / 50,
                lost=r.get("lost_mw_per_year"), online=r.get("mean_online_mw"))
    return json.dumps(out, separators=(",", ":"))


def all_sizes(paired, layers):
    """Every tested unit size in the baseline, for the fold-out table."""
    t, rows = table_of(paired), ""
    for kw in (10, 25, 50, 100, 175, 250, 500, 1000):
        rows += f"<tr><td>{'1 MW' if kw == 1000 else f'{kw} kW'}</td>" + "".join(
            f'<td>{t["baseline", k, kw]["excess_fragment_years"] / 50:,.0f}</td><td>{t["baseline", k, kw]["lost_mw_per_year"]:.2f}</td>' for k in (575, 725, 975)) + "</tr>"
    head = "".join(f'<th colspan="2">{layers[str(k)]}</th>' for k in (575, 725, 975))
    return (f'<div class="tw"><table><thead><tr><th>One satellite</th>{head}</tr><tr><th></th>' + "<th>fragments added</th><th>MW lost a year</th>" * 3
            + f"</tr></thead><tbody>{rows}</tbody></table></div>")
