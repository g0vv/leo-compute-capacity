"""Build the published page (https://starlitics.web.app/compute) from the result files.

Reads   results/page_grid.json, page_tables.json, page_extras.json, sample_unknowns.json,
        compare_million.json, flux_geometry.json, paired_runs.json, mass_resolution.json, finding_runs.json
        and the assets in web/page
Writes  <site>/compute/index.html with scripts, styles, pictures of the Earth, data.json (stored simulator
        runs), results.json (the numbers behind every figure and table); then web/build_radiator.py writes
        <site>/compute/radiator.html
Usage   .venv/Scripts/python web/build_page.py [site folder, default ../firebase/public]

See scripts/20_paired_runs.py and 24_finding_runs.py for the matched comparisons (web/finding.py draws them). Published inputs and assumptions
are documented separately from computed results.
"""
import base64, hashlib, html, json, math, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "firebase" / "public"
OUT = SITE / "compute"
DOT = 100
REPO = "https://github.com/g0vv/leo-compute-capacity"
DATE = "14 December 2026"
R = lambda n: json.loads((ROOT / "results" / n).read_text(encoding="utf-8"))
import os
DRAFT = os.environ.get("DRAFT_SAMPLE")          # layout tests only: a stand-in for the sampling while it still runs
grid, tabs, extras, mil, geo = (R(n) for n in ("page_grid.json", "page_tables.json", "page_extras.json", "compare_million.json", "flux_geometry.json"))
smp = json.loads(Path(DRAFT).read_text()) if DRAFT else R("sample_unknowns.json")
S = ["575", "725", "975"]
LAYER = {"575": "550–600 km", "725": "700–750 km", "975": "950–1,000 km"}
sys.path.insert(0, str(ROOT / "src"))
from leocc import page as model_page
import finding
import build_radiator
import shell

FILED = {str(int(k)): v for k, v in model_page.FILED.items()}
paired = R("paired_runs.json")
resolution = R("mass_resolution.json")
checks = {k: R(k + ".json") for k in ("check_starlink_losses", "benchmark_jing", "benchmark_lewis")}
KW = 175.0
SATS = {s: FILED[s][0][4] + FILED[s][1][4] for s in S}
THICK = {s: FILED[s][1][1] - FILED[s][0][0] for s in S}
FILED_GW = {s: SATS[s] * KW / 1e6 for s in S}
FILED50 = {s: FILED_GW[s] * 50 / max(50, THICK[s]) for s in S}       # per 50 km of height, which is what a layer of the model holds
SIZES = grid["sizes"]
esc = html.escape


def num(v):
    if v >= 100:
        return f"{v:,.0f}"
    if v >= 0.995:
        return f"{v:.1f}"
    return f"{v:.2f}"


def cap(preset, s, kw=175):
    return grid["ceilings"][f"{s}|{preset}|{kw}"]


def capt(c):
    return ("under " if c["how"] == "below" else "over " if c["how"] == "above" else "") + num(c["gw"])


B = {s: cap("baseline", s)["gw"] for s in S}
N = smp["n"]
sm = smp["summary"]
n_fit = {s: sum(bool(x) for x in smp["fits"][s]) for s in S}
ONE = tabs["ceiling_gw"]
TB = {s: ONE["baseline"][s]["gw"] for s in S}


def times(name, s):
    return ONE[name][s]["gw"] / TB[s]


def tx(x):
    """A factor in words: 'x1.4', 'x0.31'."""
    return "×" + (f"{x:.1f}" if x >= 0.95 else f"{x:.2f}")


# ---------------------------------------------------------------- the stored runs of the interactive figure
def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def inclinations():
    """Per layer: share of today's catalogued debris and dead objects in each 5 degree bin of inclination (GCAT)."""
    cache = ROOT / "results" / "debris_inclinations.json"
    path = ROOT / "data" / "external" / "gcat-currentcat.tsv"
    if cache.exists():
        return json.loads(cache.read_text())
    import pandas as pd
    with open(path, encoding="utf-8", errors="replace") as f:
        header = [c.strip() for c in f.readline().lstrip("#").rstrip("\n").split("\t")]
        stamp = f.readline().strip("# \n")
    df = pd.read_csv(path, sep="\t", skiprows=2, names=header, dtype=str, na_filter=False, quoting=3)
    for c in df.columns:
        df[c] = df[c].str.strip()
    df = df[df["ExpandedStatus"].str.startswith("In Earth orbit")]
    for c in ("Perigee", "Apogee", "Inc"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["Perigee", "Apogee", "Inc"])
    df = df[df["Active"].isin(["D", "C", "R", "P"])]
    alt = (df["Perigee"] + df["Apogee"]) / 2
    he = np.asarray(grid["h_edges"])
    out = []
    for k in range(len(he) - 1):
        hist = np.histogram(df["Inc"][(alt >= he[k]) & (alt < he[k + 1])].values, bins=np.arange(0, 185, 5))[0].astype(float)
        out.append(np.round(hist / max(hist.sum(), 1), 4).tolist())
    res = {"source": "GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY 4.0; currentcat " + stamp, "share_by_5deg": out}
    if not cache.exists():
        cache.write_text(json.dumps(res))
    return res


control = next(r for r in paired["rows"] if r["target_gw"] == 0 and r["case"] == "baseline")
runs = {}
today = None
for key, rows in grid["runs"].items():
    packed = []
    for r in rows:
        frag = np.asarray(r["frag"])
        if today is None:
            today = frag[0]
        series = np.stack([r["fleet"], r["dead"], r["killed"], r["breakups"]])
        packed.append({"g": r["gw"], "u": round(r["units"]), "r": r["runaway_year"],
                       "f": b64(np.clip(np.round(frag / DOT), 0, 65535), "<u2"), "s": b64(series, "<f4"),
                       "m": frag.sum(axis=1).astype(int).tolist()})
    runs[key] = packed
inc = inclinations()
data = {
    "control": [control["fragments"][year] for year in grid["years"]],
    "dot": DOT, "shells": grid["shells"], "sizes": SIZES, "powers": grid["powers"], "years": grid["years"],
    "h_edges": grid["h_edges"], "presets": grid["presets"], "runs": runs, "n_runs": sum(len(v) for v in runs.values()),
    "units": {k: {f: round(v[f], 1) for f in ("mass_kg", "array_m2", "radiator_m2", "body_m2", "mean_xs_m2", "lethal_m2")}
              for k, v in grid["units"].items()},
    "today": np.round(today).astype(int).tolist(), "inc": inc["share_by_5deg"], "ceilings": grid["ceilings"], "filed": FILED,
    "starlink": {"array_m2": 104.96, "body_m2": 11.07},
}
data_text = json.dumps(data, separators=(",", ":"))

# ---------------------------------------------------------------- figures (SVG, drawn from the numbers)
ICE, INK, DIM, FAINT, HAIR, FRAG, DEAD = "#7dccf2", "#eef1f5", "#9aa1ab", "#5b626d", "#2a2f37", "#ff8a6e", "#ffb347"


def lg(v, lo, hi, a, b):
    v = min(max(v, lo), hi)
    return a + (b - a) * (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))


def text(x, y, s, anchor="start", fill=DIM, size=13, weight=400, extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{fill}" font-size="{size}" font-weight="{weight}" {extra}>{esc(str(s))}</text>'


def gwlab(v):
    return ("0.01" if v == 0.01 else "0.1" if v == 0.1 else f"{v:g}") + " GW"


def fig_plan():
    """Filed power against what each layer holds: 120 mixes, the baseline, the two corners."""
    W, rowh, top, L, Rm = 1000, 96, 34, 200, 40
    H = top + 3 * rowh + 34
    lo, hi = 0.02, 1000.0
    X = lambda v: lg(v, lo, hi, L, W - Rm)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Reference power and model thresholds">']
    for v in (0.1, 1, 10, 100, 1000):
        o.append(f'<line x1="{X(v):.1f}" y1="{top - 6}" x2="{X(v):.1f}" y2="{H - 30}" stroke="{HAIR}"/>')
        o.append(text(X(v), H - 12, gwlab(v), "middle"))
    o.append(text(L, 14, "computing power in one 50 km layer, satellites of 175 kW (each step is ten times more)", fill=DIM, size=12.5))
    rnd = np.random.default_rng(7)
    for k, s in enumerate(S):
        y = top + k * rowh + rowh / 2
        o.append(text(0, y - 8, LAYER[s], fill=INK, size=15, weight=600))
        o.append(text(0, y + 11, f"below limit in {n_fit[s]}/{N} trials", size=12.5))
        if k:
            o.append(f'<line x1="0" y1="{y - rowh / 2:.1f}" x2="{W}" y2="{y - rowh / 2:.1f}" stroke="{HAIR}"/>')
        ku, kk = cap("unkind", s), cap("kind", s)
        o.append(f'<line x1="{X(ku["gw"]):.1f}" y1="{y + 24:.1f}" x2="{X(kk["gw"]):.1f}" y2="{y + 24:.1f}" stroke="{FAINT}" stroke-width="1.5"/>')
        for c, lab, anchor, dx in ((ku, "preset unkind", "end", -6), (kk, "preset kind", "start", 6)):
            x = X(c["gw"])
            o.append(f'<line x1="{x:.1f}" y1="{y + 18:.1f}" x2="{x:.1f}" y2="{y + 30:.1f}" stroke="{DIM}" stroke-width="1.5" data-tip="{esc(lab)}: {capt(c)} GW"/>')
            o.append(text(x + dx, y + 28, f"{lab.split()[-1]} {capt(c)}", anchor, size=12))
        for v, fits in zip(smp["ceiling_gw"][s], smp["fits"][s]):
            yy = y - 4 + rnd.uniform(-13, 13)
            o.append(f'<circle cx="{X(v):.1f}" cy="{yy:.1f}" r="2.6" fill="{ICE}" fill-opacity="0.5" data-tip="one mix of the unknowns: threshold near {num(v)} GW; reference {"below limit" if fits else "hits limit"}"/>')
        xb = X(B[s])
        o.append(f'<circle cx="{xb:.1f}" cy="{y - 4:.1f}" r="7.5" fill="#0b0d11"/><circle cx="{xb:.1f}" cy="{y - 4:.1f}" r="5.5" fill="{ICE}" data-tip="baseline: threshold near {num(B[s])} GW"/>')
        o.append(text(xb, y - 26, f"base {num(B[s])} GW", "end", fill=INK, size=12.5, weight=600))
        xf = X(FILED50[s])
        o.append(f'<line x1="{xf:.1f}" y1="{y - 34:.1f}" x2="{xf:.1f}" y2="{y + 34:.1f}" stroke="{INK}" stroke-width="2" data-tip="group maxima: {SATS[s]:,} satellites between {FILED[s][0][0]} and {FILED[s][1][1]:,} km, {num(FILED50[s])} GW per 50 km of height at 175 kW each"/>')
        o.append(text(xf + 7, y - 24, f"ref. {num(FILED50[s])} GW", fill=INK, size=12.5, weight=600))
    o.append("</svg>")
    keys = (f'<div class="fig-keys"><span><svg viewBox="0 0 26 12"><circle cx="13" cy="6" r="5" fill="{ICE}"/></svg>baseline: 50-year threshold</span>'
            f'<span><svg viewBox="0 0 26 12"><circle cx="6" cy="6" r="2.6" fill="{ICE}" fill-opacity=".5"/><circle cx="14" cy="4" r="2.6" fill="{ICE}" fill-opacity=".5"/><circle cx="21" cy="8" r="2.6" fill="{ICE}" fill-opacity=".5"/></svg>{N} mixes of the unmeasured inputs</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="2" y1="6" x2="24" y2="6" stroke="{FAINT}" stroke-width="1.5"/><line x1="2" y1="1" x2="2" y2="11" stroke="{DIM}" stroke-width="1.5"/><line x1="24" y1="1" x2="24" y2="11" stroke="{DIM}" stroke-width="1.5"/></svg>preset unkind, preset kind</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="13" y1="0" x2="13" y2="12" stroke="{INK}" stroke-width="2"/></svg>reference from group maxima</span></div>')
    return keys + "".join(o)


def fig_size():
    """Ceiling by satellite size, one panel per layer."""
    W, H, pw, top, bot, gap, L0 = 1000, 330, 268, 46, 46, 60, 52
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="The most each layer holds, by the size of one satellite">']
    for k, s in enumerate(S):
        x0 = L0 + k * (pw + gap)
        vals = [cap(p, s, kw)["gw"] for p in ("unkind", "baseline", "kind") for kw in SIZES] + [SATS[s] * kw / 1e6 * 50 / max(50, THICK[s]) for kw in SIZES]
        lo = 10 ** math.floor(math.log10(max(min(vals), 0.02)))
        hi = 10 ** math.ceil(math.log10(min(max(vals), 1000)))
        X = lambda kw: lg(kw, 10, 1000, x0, x0 + pw)
        Y = lambda v: lg(v, lo, hi, H - bot, top)
        o.append(text(x0, 16, LAYER[s], fill=INK, size=15, weight=600))
        o.append(text(x0, 33, "50-year threshold, GW", size=12))
        d = lo
        while d <= hi * 1.0001:
            o.append(f'<line x1="{x0}" y1="{Y(d):.1f}" x2="{x0 + pw}" y2="{Y(d):.1f}" stroke="{HAIR}"/>')
            o.append(text(x0 - 7, Y(d) + 4, f"{d:g}", "end", size=12))
            d *= 10
        for kw, lab in ((10, "10 kW"), (100, "100 kW"), (1000, "1 MW")):
            o.append(text(X(kw), H - bot + 18, lab, "middle", size=12))
        o.append(text(x0 + pw / 2, H - 8, "power of one satellite", "middle", size=12))
        band = [(X(kw), Y(cap("kind", s, kw)["gw"])) for kw in SIZES] + [(X(kw), Y(cap("unkind", s, kw)["gw"])) for kw in reversed(SIZES)]
        o.append(f'<polygon points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in band)}" fill="{ICE}" fill-opacity="0.10" data-tip="between preset unkind and preset kind"/>')
        fl = [(X(kw), Y(SATS[s] * kw / 1e6 * 50 / max(50, THICK[s]))) for kw in SIZES]
        o.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in fl)}" fill="none" stroke="{INK}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        base = [(X(kw), Y(cap("baseline", s, kw)["gw"])) for kw in SIZES]
        o.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in base)}" fill="none" stroke="{ICE}" stroke-width="2"/>')
        for kw, (a, b) in zip(SIZES, base):
            c, ck, cu = cap("baseline", s, kw), cap("kind", s, kw), cap("unkind", s, kw)
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="6" fill="#0b0d11"/><circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{ICE}" data-tip="{kw if kw < 1000 else "1,000"} kW satellites: threshold near {capt(c)} GW (unkind {capt(cu)}, kind {capt(ck)}); reference at this size: {num(SATS[s] * kw / 1e6 * 50 / max(50, THICK[s]))} GW"/>')
        xa, ya = X(175), Y(cap("baseline", s, 175)["gw"])
        o.append(f'<line x1="{xa:.1f}" y1="{top}" x2="{xa:.1f}" y2="{H - bot}" stroke="{FAINT}" stroke-dasharray="2 3"/>')
        o.append(text(xa + 5, top + 12, "AI1", size=12))
        e = base[-1]
        o.append(text(e[0] + 8, e[1] + 4, capt(cap("baseline", s, 1000)), fill=INK, size=12.5, weight=600))
        o.append(text(base[0][0] - 2, base[0][1] - 10, capt(cap("baseline", s, 10)), "start", fill=INK, size=12.5, weight=600))
    o.append("</svg>")
    keys = (f'<div class="fig-keys"><span><svg viewBox="0 0 26 12"><line x1="0" y1="6" x2="26" y2="6" stroke="{ICE}" stroke-width="2"/><circle cx="13" cy="6" r="4" fill="{ICE}"/></svg>baseline</span>'
            f'<span><svg viewBox="0 0 26 12"><rect x="0" y="1" width="26" height="10" fill="{ICE}" fill-opacity=".14"/></svg>from preset unkind to preset kind</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="0" y1="6" x2="26" y2="6" stroke="{INK}" stroke-width="1.5" stroke-dasharray="5 4"/></svg>group maxima scaled to 50 km, at each size</span></div>')
    return keys + "".join(o)


def lost_by_size():
    """Share of the fleet lost to debris per year, by size, from the stored runs at 0.5 GW (baseline)."""
    out = {}
    for s in S:
        row = []
        for kw in SIZES:
            r = next(x for x in grid["runs"][f"{s}|baseline|{kw}"] if x["gw"] == 0.5)
            row.append(r["killed_share"])
        out[s] = row
    return out


LOST = lost_by_size()


def fig_lost():
    W, H, L, Rm, top, bot = 760, 300, 62, 150, 30, 46
    X = lambda kw: lg(kw, 10, 1000, L, W - Rm)
    vals = [100 * v for s in S for v in LOST[s] if v]
    lo, hi = 10 ** math.floor(math.log10(min(vals))), 10 ** math.ceil(math.log10(max(vals)))
    Y = lambda v: lg(v, lo, hi, H - bot, top)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Share of the fleet lost to debris each year, by the size of one satellite" style="max-width:760px">']
    o.append(text(L, 14, "collision losses per year, % of target fleet", size=12.5))
    d = lo
    while d <= hi * 1.0001:
        o.append(f'<line x1="{L}" y1="{Y(d):.1f}" x2="{W - Rm}" y2="{Y(d):.1f}" stroke="{HAIR}"/>')
        o.append(text(L - 7, Y(d) + 4, f"{d:g}%", "end", size=12))
        d *= 10
    for kw, lab in ((10, "10 kW"), (100, "100 kW"), (1000, "1 MW")):
        o.append(text(X(kw), H - bot + 18, lab, "middle", size=12))
    o.append(text((L + W - Rm) / 2, H - 8, "power of one satellite", "middle", size=12))
    ends = []
    for s in S:
        pts = [(X(kw), Y(100 * v), kw, v) for kw, v in zip(SIZES, LOST[s]) if v]
        o.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b, _, _ in pts)}" fill="none" stroke="{ICE}" stroke-width="2"/>')
        for a, b, kw, v in pts:
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="5.5" fill="#0b0d11"/><circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{ICE}" data-tip="{LAYER[s]}, {kw if kw < 1000 else "1,000"} kW satellites: {100 * v:.2f}% of the fleet lost per year"/>')
        ends.append([pts[-1][1], s, pts[-1][0]])
    ends.sort()
    for i in range(1, len(ends)):                     # keep the labels at the line ends apart
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
    for y, s, x in ends:
        o.append(text(x + 10, y + 4, LAYER[s], fill=INK, size=12.5, weight=600))
    xa = X(175)
    o.append(f'<line x1="{xa:.1f}" y1="{top}" x2="{xa:.1f}" y2="{H - bot}" stroke="{FAINT}" stroke-dasharray="2 3"/>')
    o.append(text(xa + 5, top + 12, "AI1", size=12))
    o.append("</svg>")
    return "".join(o)


GROUP_TITLES = [("unmeasured", "Uncertain inputs"), ("sun", "The Sun"), ("orbits", "The orbits"), ("others", "Other operators"), ("definition", "Choices of the model")]


def sensitivity_label(name):
    return {
        "a body that flies through a panel loses nothing": "low stripping coefficient (0.001)",
        "a body that flies through a panel breaks up": "high stripping coefficient (1)",
        "panels do not slow what flies through them": "alternate thin-panel collision rule",
        "other operators build everything they hold a licence for": "other fleets in the licensed scenario",
        "a satellite hit on the bus can still be steered down": "control retained after sub-50 g bus hits",
        "a hit on the radiator leaves the satellite uncontrolled": "radiator hit leaves satellite uncontrolled",
    }.get(name, name.replace("runs away =", "cutoff =").replace("under 10 kg", "of 50 g to 10 kg"))


def fig_one():
    """One thing changed at a time: ceiling as a multiple of the baseline, one panel per layer."""
    names = [(g, [n for n, gg in tabs["groups"].items() if gg == g]) for g, _ in GROUP_TITLES]
    W, L, pw, gap, rh, gh, top = 1040, 404, 190, 22, 22, 30, 52
    H = top + sum(gh + rh * len(ns) for _, ns in names) + 30
    lo, hi = 0.07, 14.0
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="How far each change moves the ceiling">']
    X = [(lambda v, x0=L + k * (pw + gap): lg(v, lo, hi, x0, x0 + pw)) for k in range(3)]
    for k, s in enumerate(S):
        x0 = L + k * (pw + gap)
        o.append(text(x0, 16, LAYER[s], fill=INK, size=14, weight=600))
        o.append(text(x0, 33, f"baseline {num(TB[s])} GW = ×1", size=12))
        for v, lab in ((0.1, "×0.1"), (0.3, "×0.3"), (1, "×1"), (3, "×3"), (10, "×10")):
            o.append(f'<line x1="{X[k](v):.1f}" y1="{top - 6}" x2="{X[k](v):.1f}" y2="{H - 28}" stroke="{FAINT if v == 1 else HAIR}"/>')
            o.append(text(X[k](v), H - 10, lab, "middle", size=12))
    y = top
    for (g, ns), (_, title) in zip(names, GROUP_TITLES):
        o.append(text(0, y + 19, title.upper(), fill=DIM, size=11, weight=600, extra='letter-spacing="1"'))
        y += gh
        for n in ns:
            o.append(text(0, y + 15, sensitivity_label(n).capitalize(), fill="#d9dde3", size=13))
            for k, s in enumerate(S):
                c = ONE[n][s]
                f = c["gw"] / TB[s]
                x1, xv = X[k](1), X[k](f)
                edge = f < lo or f > hi or c["how"] != "bracketed"
                o.append(f'<line x1="{x1:.1f}" y1="{y + 11}" x2="{xv:.1f}" y2="{y + 11}" stroke="{INK}" stroke-width="2"/>')
                o.append(f'<circle cx="{xv:.1f}" cy="{y + 11}" r="4.5" fill="{"#0b0d11" if edge else INK}" stroke="{INK}" stroke-width="1.5" data-tip="{esc(sensitivity_label(n))}, {LAYER[s]}: {capt(c)} GW, {tx(f)} the baseline"/>')
                if abs(math.log(f)) > 0.07:
                    o.append(text(xv + (9 if f > 1 else -9), y + 15, tx(f), "start" if f > 1 else "end", size=11.5))
            y += rh
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- tables
def table(cap_html, head, rows, cls=""):
    h = "".join(f"<th{' class=l' if i == 0 else ''}>{c}</th>" for i, c in enumerate(head))
    body = ""
    for r in rows:
        if isinstance(r, str):
            body += f'<tr class="sub"><td colspan="{len(head)}">{r}</td></tr>'
        else:
            body += "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    return f'<div class="tw"><table class="{cls}"><caption>{cap_html}</caption><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'


def t_filed():
    rows = []
    for s in S:
        for g in FILED[s]:
            incl = f"{g[2][0]:g}°" if g[2][0] == g[2][1] else f"{g[2][0]:g}–{g[2][1]:g}°"
            kind = "sun-synchronous" if g[2][0] > 90 else "low inclination"
            rows.append([f"{g[0]}–{g[1]:,} km", f"{incl}, {kind}", g[3], f"{g[4]:,}", num(g[4] * KW / 1e6)])
        rows.append([f"<b>{FILED[s][0][0]}–{FILED[s][1][1]:,} km together</b>", "", "", f"<b>{SATS[s]:,}</b>", f"<b>{num(FILED_GW[s])}</b> ({num(FILED50[s])} per 50 km)"])
    return table("<b>Table 1.</b> The six groups of orbits in SpaceX's letter to the FCC of 29 May 2026 [1], and the computing power they would carry at 175 kW per satellite (our arithmetic). Group maxima sum to 1,198,120. The system cap is 1,000,000.",
                 ["Heights", "Orbits", "Planes per shell", "Group maximum", "GW at 175 kW"], rows)


def t_units():
    rows = []
    for kw in SIZES:
        u = grid["units"][f"baseline|{kw}"]
        rows.append([("1 MW" if kw == 1000 else f"{kw} kW") + (" (AI1)" if kw == 175 else ""), f"{1e6 / kw:,.0f}", f"{u['mass_kg']:,.0f}", f"{u['array_m2']:,.0f}", f"{u['radiator_m2']:,.0f}",
                     f"{u['body_m2']:.1f}", f"{u['mean_xs_m2']:,.0f}", f"{u['lethal_m2']:.0f}"])
    return table("<b>Table 2.</b> One satellite by size, from the scaling rules of equation (1). The model treats a fragment hit on the projected body or radiator as a loss.",
                 ["One satellite", "Satellites per GW", "Mass, kg", "Solar array, m²", "Radiator, m²", "Body, m²", "Mean cross-section, m²", "Lethal area, m²"], rows)


def t_geometry():
    rows = []
    for band, s in zip(geo["bands"], S):
        for grp, v in geo["bands"][band].items():
            t = v["tracked fragments"]
            rows.append([LAYER[s], grp.split(" group")[0].replace("deg", "°").replace("30 °", "about 30°"), f"{t['density']:.2f}", f"{t['speed_mean_kms']:.1f}", f"{t['speed_of_impacts_kms']:.1f}", f"{t['rate_against_model']:.2f}"])
    return table("<b>Table 3.</b> How a satellite of each filed group meets the tracked fragments of its own layer, from the inclinations of what is in orbit today (GCAT [11], by the method of Kessler [6]). A well-mixed layer at 10 km/s would give 1.00 in the last column.",
                 ["Layer", "Group", "Density met, times even mixing", "Mean speed, km/s", "Speed of impacts, km/s", "Collision rate, times a mixed layer at 10 km/s"], rows)


def t_checks():
    rows = [
        ["pySSEM compatibility mode [10], five random states", "the same model", "largest difference 3×10<sup>−15</sup> of the largest rate"],
        ["Jing 2026 [3]: satellite bodies broken up in 15 years in a fleet of 88,000, at 550 / 650 / 850 / 1,000 km", "10.5 / 12.5 / 26.2 / 11.6", "7.3 / 8.3 / 15.4 / 12.6 at 95% catalogue coverage. At 80% the counts are 12.9 / 18.8 / 93.0 / 53.5."],
        ["Lewis 2026 [4]: number of satellites at which a constellation alone at 700 km starts a runaway, Starlink-like / Kuiper-like", "16,824 / 40,272", "19,805 / 44,871 (40,625 / 92,097 with his bin width and speed)"],
        ["Reported sudden Starlink losses in 2025–26, estimated 17,750 satellite-years [15]", "Five sudden losses, none attributed to debris in the reviewed reports", "2.2 expected for bus hits and 23 for the whole area, assuming complete attribution and a proxy flux"],
    ]
    return table("<b>Table 4.</b> Code and scenario comparisons. Only the compatibility test uses the same equations as the reference. The comparisons use separate configurations from the main runs.",
                 ["Check", "Published or seen", "This model"], rows, cls="wrap")


def t_one():
    rows = []
    for g, title in GROUP_TITLES:
        rows.append(title)
        for n, gg in tabs["groups"].items():
            if gg == g:
                rows.append([sensitivity_label(n).capitalize()] + [f"{capt(ONE[n][s])} ({tx(times(n, s))})" for s in S])
    return table(f"<b>Table 5.</b> The numbers of Figure 4: the most each layer holds, in GW, with one thing changed from the baseline ({' / '.join(num(TB[s]) for s in S)} GW).",
                 ["One change", LAYER["575"], LAYER["725"], LAYER["975"]], rows)


PLAIN = {"body_hit_uncontrolled": "whether a hit on the body ends control", "radiator_hit_uncontrolled": "whether a hit on the radiator ends control",
         "radiator_attitude": "how the radiator is flown", "catalogued": "tracking coverage in the selected mass range",
         "catalogued_below_kg": "the mass above which every fragment is tracked", "strip": "what a panel tears off an object flying through",
         "yield_factor": "fragments made per break-up", "pmd": "the disposal record", "frag_spread": "where the fragments of a break-up go",
         "group": "which of the two filed groups the satellite is in"}


def t_sample():
    rows = [
        ["Lowest and highest of the mixes"] + [f"{num(sm[s]['min'])} – {num(sm[s]['max'])}" for s in S],
        ["Middle nine tenths of the mixes (5th to 95th percentile)"] + [f"{num(sm[s]['p5'])} – {num(sm[s]['p95'])}" for s in S],
        ["Median mix"] + [num(sm[s]["p50"]) for s in S],
        ["Baseline"] + [num(B[s]) for s in S],
        ["Reference, scaled to 50 km"] + [num(FILED50[s]) for s in S],
        ["Trials below the 30× limit at the reference load"] + [f"{n_fit[s]} of {N}" for s in S],
        ["Largest absolute rank correlations"] + [", ".join(f"{PLAIN[n]} ({r:+.2f})" for n, r in list(sm[s]["rank_correlation_with_the_ceiling"].items())[:3]) for s in S],
    ]
    return table(f"<b>Table 6.</b> {N} mixes of the unmeasured inputs (Latin hypercube, fixed seed), using uniform continuous inputs except for the stripped fraction (log-uniform from 0.001 to 1), with discrete options in equal intervals. Each trial uses one inclination family, while the baseline mixes both. Tested loads are rounded to 35.0, 74.6 and 78.7 GW. The search floors values at 0.05 GW and reports the lower endpoint after six bisections. Ceilings in GW at 175 kW. The baseline sits towards the kind side of several ranges (the NASA model's number of fragments, 99% disposal), which is why most mixes fall below it. The last row gives the rank correlation of each input with the ceiling. These percentiles describe the sample only.",
                 ["", LAYER["575"], LAYER["725"], LAYER["975"]], rows, cls="wrap")


def t_million():
    ours50 = [TB[s] * 1e6 / KW for s in S]
    ours200 = [ONE["within 200 years instead of 50"][s]["gw"] * 1e6 / KW for s in S]
    p = mil["page_satellites"]
    f = lambda v: " | ".join(f"{x:,.0f}" for x in v)
    rows = [
        "This page (one 50 km layer, satellites of 175 kW)",
        ["Debris stays under 30 times today's for 50 years"] + [f"{x:,.0f}" for x in ours50],
        ["The same for 200 years"] + [f"{x:,.0f}" for x in ours200],
        "/million (the two filed shells of each band, added; the same satellite)",
        ["One fragment leads to fewer than one new one, for ever (R &lt; 1), Sun as a cycle"] + [f"{x:,.0f}" for x in p["R < 1, Sun as a cycle"]],
        ["The same, if only a hit on the body leaves a satellite dead in orbit"] + [f"{x:,.0f}" for x in p["R < 1, Sun as a cycle, bus only"]],
        ["The fleet keeps flying to 2100 (losses replaced, at most 15 dodges a day)"] + [f"{x:,.0f}" for x in p["keeps flying to 2100"]],
    ]
    return table("<b>Table 7.</b> Satellites of 175 kW that each band holds, by this page's model and by the model behind the /million page of this site, using different criteria and shell widths.",
                 ["", LAYER["575"], LAYER["725"], LAYER["975"]], rows)


# ---------------------------------------------------------------- the text
def eq(body, no):
    return f'<div class="eq"><span class="m">{body}</span><span class="no">({no})</span></div>'


def frac(a, b):
    return f'<span class="frac"><span>{a}</span><span>{b}</span></span>'


def c(*ns):
    return "".join(f'<a class="cite" href="#r{n}">[{n}]</a>' for n in ns)


def h2(n, idd, t):
    return f'<h2 id="{idd}"><span class="n">{n}</span>{t}</h2>'


def h3(n, t):
    return f'<h3><span class="n">{n}</span>{t}</h3>'


def movers(s, k=3):
    names = sorted((n for n in ONE if n != "baseline"), key=lambda n: -abs(math.log(max(times(n, s), 1e-6))))[:k]
    return "; ".join(f"{sensitivity_label(n)} ({tx(times(n, s))})" for n in names)


c10, c175, c1000 = (cap("baseline", "575", k) for k in (10, 175, 1000))
grow = {s: cap("baseline", s, 1000)["gw"] / cap("baseline", s, 10)["gw"] for s in S}
l10, l175, l1000 = (100 * LOST["575"][SIZES.index(k)] for k in (10, 175, 1000))
EX = extras["lost_share_per_year"]
nf = tabs["no_fleet"]["left to itself"]
he = grid["h_edges"]
hi_start = sum(v for h, v in zip(he, nf["by_shell_start"]) if h >= 900)
hi_end = sum(v for h, v in zip(he, nf["by_shell_end"]) if h >= 900)
lo_start = sum(v for h, v in zip(he, nf["by_shell_start"]) if h < 600)
lo_end = sum(v for h, v in zip(he, nf["by_shell_end"]) if h < 600)
tog = tabs["together_share_of_own_ceilings"]
ps = mil["page_satellites"]
ours50 = {s: TB[s] * 1e6 / KW for s in S}
ours200 = {s: ONE["within 200 years instead of 50"][s]["gw"] * 1e6 / KW for s in S}
ratio975 = ours200["975"] / max(ps["R < 1, Sun as a cycle, bus only"][2], 1)

pairs = {(r["case"], int(r["shell_km"]), r["unit_kw"]): r for r in paired["rows"] if r["target_gw"] == 1}
counter = next(r for r in paired["rows"] if r["case"] == "kind_pmd99")
assert counter["stop_year"] is None and counter["times"][-1] == 50
small, large = (pairs["baseline", 575, k] for k in (10, 1000))


def mean_added(case, shell, kw):
    return pairs[case, shell, kw]["excess_fragment_years"] / paired["years"]


def resolution_check():
    """Compare the same endpoints after splitting each mass bin below 50 kg."""
    refined = {(r["case"], int(r["shell_km"]), r["unit_kw"]): r for r in resolution["rows"]}
    rows = []
    for shell, case in ((575, "baseline"), (725, "baseline"), (725, "linear_body"), (975, "baseline")):
        name = "Baseline" if case == "baseline" else "Proportional"
        cells = [f'{LAYER[str(shell)]}<br><span>{name}</span>']
        for dataset in (pairs, refined):
            values = [dataset[case, shell, kw]["excess_fragment_years"] / paired["years"] for kw in (10, 1000)]
            cells.append("<br>".join(f'<b>{v:,.0f}</b>' if v == min(values) else f'{v:,.0f}' for v in values))
        rows.append([cells[0], "10 kW<br>1 MW", *cells[1:]])
    return table("Mean extra fragments over 50 years. <b>Bold</b> marks the lower count in each pair.",
                 ["Layer and design", "Unit", "12 classes", "23 classes"], rows, "resolution")


ARTICLE = f'''
<div class="col">
<h2 id="abstract">Abstract</h2>
<div class="abstract">
<p><b>At 550–600 km, larger satellites leave fewer fragments in our baseline simulation, but the operator has to replace more power after collisions.</b></p>
<p>We compare 100,000 satellites of 10 kW with 1,000 of 1 MW. Both fleets target 1 GW. Over 50 years, the smaller units add an average of {mean_added("baseline",575,10):,.0f} fragments above a control without the fleet. The larger units add {mean_added("baseline",575,1000):,.0f}. The annual capacity lost in collisions rises from {small["lost_mw_per_year"]:.2f} to {large["lost_mw_per_year"]:.2f} MW.</p>
<p>At 700–750 km the ranking depends on how the body of the satellite grows with power. Change that one assumption and the smaller units leave fewer fragments. Neither the ranking nor the absolute counts have been verified in orbit.</p>
</div>
</div>

<div class="col">
<h3 id="grid-check">Which results hold up?</h3>
<p>We repeated the comparison with 23 mass classes instead of 12, splitting each class below 50 kg at its geometric midpoint. The 175 kW reference design stays fixed as we change how body area grows with power.</p>
{resolution_check()}
<p><b>At 550–600 km</b> the large units leave fewer fragments on both grids in the baseline. <b>At 700–750 km</b> the sign changes with the body area assumption on both grids.</p>
<p><b>At 950–1,000 km</b> the grid alone reverses the order. We cannot reliably rank these two sizes at that altitude. Among all eight sizes on the original baseline grid, 175 kW gives the lowest count there.</p>
<details class="data" id="reproduce"><summary>How to reproduce the comparison</summary>
<p>We subtract the fragment count in a matching run without the compute fleet at each year, integrate the difference by the trapezoid rule and divide by 50 years. One extra fragment lasting ten years counts as much as ten lasting one year. This measures net abundance across 300–1,100 km. It does not weight fragments by mass, orbit or collision risk.</p>
<p>Power replaced is the annual mean of satellites lost in collisions times unit power. It excludes routine retirement. Online power is the annual integral of the working fleet times unit power divided by 50 years. Replacement takes time, so equal targets do not guarantee equal delivered power. GW measures electrical power for computing. We do not estimate operations per second.</p>
<p>Each sensitivity case changes one assumption. The high-yield case scales breakup tables. Removing background balancing still leaves launches to maintain existing active satellites. The <a href="/compute/results.json">download</a> includes the annual series under <code>paired_runs</code>. Run <code>scripts/20_paired_runs.py</code> to reproduce them and <code>scripts/21_mass_resolution.py</code> for the mass grid check. The latter uses three unit sizes and a separate control on the finer grid.</p>
</details>

{h2(1, "question", "The question")}
<p>With the scaling in equation (1), a gigawatt requires 4.8 km² of solar array and about 0.9 km² of radiator at any unit size. The number of compact bodies and the power lost in a single failure change. We compare these effects at fixed target power, then sweep power until the model reaches a chosen stress threshold.</p>
<p>Lewis {c(4)} estimates critical constellation sizes. Jing {c(3)} studies large structures and debris encounters. Turyshev {c(19)} estimates the maintenance needs of orbital data centres. Our contribution here is a reproducible comparison of unit sizes, collision losses and excess debris under the same power target and solar cycle. We have not established priority for this approach.</p>

{h2(2, "filed", "What has been filed")}
<p>The FCC order of 25 November 2026 covers up to one million satellites, subject to conditions {c(2)}. The six maxima in the May letter {c(1)} sum to {sum(SATS.values()):,}. They cannot all be deployed together under that cap. Each pair is a separate stress test. SpaceX did not specify the GW figures in this table.</p>
</div>
{t_filed()}
<div class="col">
<p>We multiply each pair of maxima by 175 kW and scale by 50 / max(50, band width in km). The widths are 35, 58 and 56 km. This proxy keeps the lowest band intact and dilutes the wider bands. It ignores the distribution within each band. The FCC accepted the debris plan for the satellites below 600 km. Operation above 600 km requires an updated plan and approval {c(2)}.</p>
<p>Our model combines figures from different sources for SpaceX’s AI1, including 175 kW of computing on average, a 210 kW solar array at 250 W/m², a deployable liquid radiator of 160 m², 75 kW per tonne, a body of at most 21 m² {c(1, 16)}. SpaceX's own collision table in the May letter uses 3,000 kg and 800 m² {c(1)}. Design life, the attitude of the radiator against the direction of flight and what happens after a puncture are not published.</p>

{h2(3, "satellite", "From power to a satellite")}
<p>One design choice, the average computing power <var>P</var> of a unit, is turned into what a debris model needs:</p>
{eq(f'<i>A</i><sub>array</sub> = 1.2 <i>P</i> / 250 W m<sup>−2</sup>, &nbsp; <i>A</i><sub>radiator</sub> = 0.914 m² kW<sup>−1</sup> · <i>P</i>, &nbsp; <i>m</i> = 13.3 kg kW<sup>−1</sup> · <i>P</i>, &nbsp; <i>A</i><sub>body</sub> = 21 m² · (<i>P</i> / 175 kW)<sup>2/3</sup>', 1)}
<p>We interpret 75 kW per tonne using average power. At 175 kW we get 2,333 kg and a mean projected area of 521 m². These differ from the May collision table. The baseline uses the September body limit of 21 m² as a reference and assumes that body area grows as power raised to 2/3. The comparison above tests linear growth as well.</p>
</div>
{t_units()}
<div class="col">

{h2(4, "model", "The model")}
{h3("4.1", "Populations in layers")}
<p>Low orbit from 300 to 1,100 km is cut into 16 layers of 50 km. In each layer the model follows the number <var>N</var> of objects of each kind: the fleet and its dead satellites, today's active satellites and their dead, dead payloads, rocket bodies, and fragments in twelve classes of mass from 1.47 g upward. For every kind and layer:</p>
{eq(f'{frac("d<i>N</i>", "d<i>t</i>")} = sources + launches + drag in from above − drag out below − retirement − lost in collisions + made by collisions', 2)}
<p>The model follows the source and sink approach used by MOCAT-pySSEM {c(10)}. The production runs use our own collision and fragment rules. The pySSEM test exercises a separate compatibility mode.</p>
{h3("4.2", "Collisions")}
<p>Two kinds of object in the same layer of volume <var>V</var> collide at the rate</p>
{eq(f'<i>R</i> = {frac("<i>σ v</i>", "<i>V</i>")} <i>N</i><sub>1</sub> <i>N</i><sub>2</sub>', 3)}
<p>Here <var>σ</var> is the joint cross-section and <var>v</var> is relative speed {c(7)}. For body collisions within the same population the rate includes a factor of ½. One manoeuvrable satellite facing a catalogued object leaves 1% of the nominal collision rate. For two manoeuvrable objects the model multiplies their residual rates, leaving 0.01%. This assumes independent avoidance. Fragments below 50 g are untrackable in the model. The baseline treats 80% of fragments from 50 g to under 10 kg and all heavier ones as catalogued.</p>
{h3("4.3", "Break-ups")}
<p>The NASA Standard Breakup Model {c(5)} gives the number of fragments larger than <var>d</var> metres from a collision that involves a mass <var>M</var>:</p>
{eq('<i>N</i>(&gt;<i>d</i>) = 0.1 <i>M</i><sup> 0.75</sup> <i>d</i><sup> −1.71</sup>', 4)}
<p>A collision is catastrophic, and <var>M</var> is the mass of both objects, when the lighter one brings 40 joules per gram of the heavier. Otherwise it leaves a crater and <var>M</var> is the projectile's mass times the square of the speed in km/s. We use 1.47 g as a lower mass cutoff and 50 g as a proxy for the tracking boundary. We allocate ESA’s estimated 1–10 cm and larger populations to mass classes {c(12)}. A fragment’s size alone does not determine its mass, so the simulated count differs from a strict count above 1 cm.</p>
{h3("4.4", "What a hit does to a compute satellite")}
<p>A compute satellite is a compact body inside thin plates. Its cross-section is split accordingly.</p>
<div class="tw"><table><thead><tr><th class="l">What is hit</th><th class="l">By what</th><th class="l">Outcome</th></tr></thead><tbody>
<tr><td>Body</td><td class="l">something heavy enough for 40 J/g</td><td class="l">both break up</td></tr>
<tr><td>Body</td><td class="l">a lighter fragment</td><td class="l">the satellite ends. In the baseline it stays in orbit, uncontrolled <b>(unmeasured)</b></td></tr>
<tr><td>Radiator</td><td class="l">a modelled fragment</td><td class="l">the satellite fails and disposal is attempted <b>(unmeasured)</b>; the fragment is slowed</td></tr>
<tr><td>Solar array</td><td class="l">a fragment</td><td class="l">a hole; the satellite lives; the fragment is slowed</td></tr>
<tr><td>Any plate</td><td class="l">the body of a satellite or rocket</td><td class="l">that object loses a share of its mass to fragments <b>(unmeasured)</b> and flies on; the plate's owner ends</td></tr>
</tbody></table></div>
<p>These outcomes are assumptions. In particular, changing the control-loss fraction for body hits affects only fragments below 50 g. Larger non-catastrophic projectiles leave the struck satellite uncontrolled. A controlled retirement can still fail.</p>
{h3("4.5", "Thin plates slow what flies through them")}
<p>A fragment punches a disc of its own size out of a plate and shares its momentum with it. With <var>χ</var> the mass of the disc over the mass of the fragment and <var>β</var> = <var>χ</var> / (1 + <var>χ</var>), the two move on at</p>
{eq('<i>u</i> = √( <i>v</i><sub>c</sub><sup>2</sup> − <i>β</i> (1 − <i>β</i>) <i>v</i><sub>rel</sub><sup>2</sup> )', 5)}
<p>Here <var>v</var><sub>c</sub> is circular speed. This approximation to momentum exchange can put some pieces onto re-entry trajectories {c(3,13)}. We lack validation for complete spacecraft crossing thin panels. Fragments outside the altitude grid also disappear from the count without necessarily re-entering.</p>
{h3("4.6", "The air and the Sun")}
<p>Drag takes objects down at</p>
{eq(f'{frac("d<i>a</i>", "d<i>t</i>")} = − <i>ρ</i> {frac("<i>C</i><sub>d</sub> <i>A</i>", "<i>m</i>")} √(<i>μ a</i>)', 6)}
<p>The density <var>ρ</var> of the air at these heights follows the Sun. It is taken from NRLMSISE-00 {c(9)}, averaged round the orbit, with the solar flux running through an 11-year cycle,</p>
{eq('<i>F</i><sub>10.7</sub>(<i>t</i>) = 70 + 80 sin<sup>2</sup>( π (<i>t</i> + 7.5) / 11 )', 7)}
<p>two years past a maximum at the start, as in late 2026. An earlier run of this model used the static air of a textbook table {c(14)}, which turned out to equal a fairly active Sun held for ever, and a well-mixed layer; it gave a ceiling of 24.5 GW at 550–600 km where this page gives {num(B["575"])}. Those numbers are withdrawn.</p>
{h3("4.7", "Orbits and the direction of the debris")}
<p>At 30° inclination, a circular orbit stays within roughly 30° of the equator. Near-polar orbits reach much higher latitudes. We estimate encounter rates from the inclinations of catalogued objects {c(11)} using Kessler’s method {c(6)}.</p>
</div>
{t_geometry()}
<div class="col">
<p>We approximate the fleet as a 50/50 mix of inclination families. We average the two effective density factors and the two impact speeds separately. Small fragments inherit the tracked population’s geometry. The model does not resolve individual orbital planes or the inclinations of new fragments.</p>
{h3("4.8", "Starting population and the 30× threshold")}
<p>We combine the GCAT snapshot of 10 December 2026 {c(11)} and an ESA model profile {c(12)}. Balancing terms use mean drag over a solar cycle. They add sources or remove a fraction of a population, including new fragments. They do not freeze the background. In our baseline control, with existing satellites replenished and no compute fleet, the count moves from {control["fragments"][0]:,.0f} to {control["fragments"][-1]:,.0f} by year 50.</p>
<p>The target ramps up over five years. Retirement removes one fifth of the working fleet per year on average. Disposal succeeds for 99% of retirements in the baseline. Launches respond to shortfalls on a three-month timescale without a launch capacity limit.</p>
<p>The run stops if the <b>total</b> fragment count across 300–1,100 km reaches 30 times its initial value within 50 years. We call the largest tested target below that cutoff the <b>ceiling</b>. It is a scenario threshold. Crossing it does not demonstrate a self-sustaining cascade. Staying below it gives no assurance of safety. Figure 4 also tests 10×, 100× and a longer horizon.</p>

{h2(5, "checks", "What the model was checked against")}
</div>
{t_checks()}
<div class="col">
<p>For Jing we use a 50 km layer at matching nominal density and scale counts to 88,000 satellites. The comparison uses static air, full end-of-life disposal and a shared tracking rule for old and new debris. It can still leave dead satellites. At the 850 km reference point, changing tracking coverage from 95% to 80% changes our count from 15.4 to 93.0. For Lewis, matching his bin width and speed yields thresholds roughly 2.3–2.4 times his.</p>
<p>The Starlink check weights flux by the current distribution of all active satellites. The reports can miss damage that led to early retirement. Zero attributed events cannot identify the vulnerable area or prove that solar array strikes are harmless.</p>

{h2(6, "results", "Results")}
{h3("6.1", "Stress tests at 175 kW per satellite")}
</div>
<figure><div class="fig">{fig_plan()}</div>
<figcaption><b>Figure 1.</b> Model thresholds and separate power references derived from group maxima. Small dots show {N} sampled scenarios per layer. The large dot uses the baseline. The bracket joins two selected presets. Neither end is a proven bound.</figcaption></figure>
<div class="col">
<p>For 175 kW units the baseline thresholds are {num(B["575"])}, {num(B["725"])} and {num(B["975"])} GW in ascending altitude order. Each reference exceeds its corresponding threshold. All {N} sampled configurations reach 30× at the reference load in each band. This sample cannot establish impossibility.</p>
<p>For example, the low layer at 35 GW stays below 30× even after changing the Kind preset’s disposal success from 99.9% to 99%. It ends at {counter["fragments"][-1] / counter["fragments"][0]:.1f}× the initial count. Passing this test can still leave a great deal of debris.</p>
<p>When each of the three target powers is scaled by the same fraction of its separate threshold, the joint run stays below 30× up to roughly {100 * tog:.0f}%. This particular allocation uses the middle layer’s impact speed for all three layers. Other allocations could give different results.</p>
</div>
{t_sample()}
<div class="col">
{h3("6.2", "The size of one satellite")}
</div>
<figure><div class="fig">{fig_size()}</div>
<figcaption><b>Figure 2.</b> Threshold versus unit power. The dashed line converts scaled group maxima to power at each size. Shading spans two selected presets.</figcaption></figure>
<div class="col">
<p>At 550–600 km the baseline threshold for larger units is {"higher" if grow["575"] > 1.15 else "about the same"}: {capt(c10)} GW in units of 10 kW, {capt(c175)} GW in units of 175 kW, {capt(c1000)} GW in units of 1 MW ({tx(grow["575"])} from the smallest to the largest). With larger units there are fewer bodies per GW. At 700–750 km the same step gives {tx(grow["725"])} and at 950–1,000 km {tx(grow["975"])}. At high altitudes, slow drag can leave derelicts exposed for decades.</p>
<p>These are threshold comparisons. For loss rates at a common target of 0.5 GW, see Figure 3.</p>
</div>
<figure><div class="fig">{fig_lost()}</div>
<figcaption><b>Figure 3.</b> Satellites lost in collisions each year, as a share of the target fleet (mean of years 20 to 30, a fleet of 0.5 GW, baseline). Each one is replaced. The solar array and the radiator grow with the power, and with them the area in which one hit ends the satellite.</figcaption></figure>
<div class="col">
<p>In units of 10 kW the lowest layer loses {l10:.2f}% of its satellites to debris each year, at AI1's size {l175:.2f}%, in units of 1 MW {l1000:.1f}%. How the radiator is flown matters as much as size: at AI1's size {100 * EX["575"]["edge_on"]:.2f}% a year if it lies edge-on to the debris and {100 * EX["575"]["face_on"]:.2f}% if it stands across the direction of flight. We treat the reported orientation relative to the Sun {c(17)} as indirect evidence. It does not fix the orientation relative to incoming debris.</p>
{h3("6.3", "What moves the ceiling")}
</div>
<figure><div class="fig">{fig_one()}</div>
<figcaption><b>Figure 4.</b> One thing changed at a time. Each dot is the ceiling with that change, as a multiple of the baseline of its layer; each step of the scale is ten times. An open dot is beyond the range searched.</figcaption></figure>
<details class="data"><summary>The numbers of Figure 4</summary>{t_one()}</details>
<div class="col">
<p>The three largest levers at 550–600 km: {movers("575")}. At 950–1,000 km: {movers("975")}. The Sun moves the lowest layer by {tx(times("the Sun quiet throughout (F10.7 = 70)", "575"))} to {tx(times("the Sun active throughout (F10.7 = 150)", "575"))} and the highest by {tx(times("the Sun quiet throughout (F10.7 = 70)", "975"))} to {tx(times("the Sun active throughout (F10.7 = 150)", "975"))}. The horizon matters more the higher the layer: over 200 years instead of 50 the ceiling is {tx(times("within 200 years instead of 50", "575"))} at 550–600 km and {tx(times("within 200 years instead of 50", "975"))} at 950–1,000 km, because high up everything is slow.</p>

{h2(7, "unknown", "What we do not know")}
<p>Ordered roughly by how far each can move the answer. The factors are from Figure 4, for the layers at 550–600, 700–750 and 950–1,000 km.</p>
<ol class="unk">
<li><b>Can a damaged satellite still manoeuvre?</b> Work on smaller satellites {c(8)} cannot establish this for AI1. The baseline assumes a loss of control after a small fragment strikes the body.
<span class="eff">If it retains control after impacts below 50 g, with normal disposal reliability, {tx(times("a satellite hit on the bus can still be steered down", "575"))} / {tx(times("a satellite hit on the bus can still be steered down", "725"))} / {tx(times("a satellite hit on the bus can still be steered down", "975"))}.</span></li>
<li><b>Tracking coverage and delay.</b> Tracking depends on size, shape and observing conditions. The sensitivity test changes coverage for 50 g to 10 kg. There is no separate detection delay.
<span class="eff">Half tracked: {tx(times("half of the fragments under 10 kg are catalogued", "575"))} / {tx(times("half of the fragments under 10 kg are catalogued", "725"))} / {tx(times("half of the fragments under 10 kg are catalogued", "975"))}. 95% tracked: {tx(times("95% of the fragments under 10 kg are catalogued", "575"))} / {tx(times("95% of the fragments under 10 kg are catalogued", "725"))} / {tx(times("95% of the fragments under 10 kg are catalogued", "975"))}.</span></li>
<li><b>Thin panels.</b> The alternate rule changes fragmentation and failure outcomes as well as momentum transfer. Its effect cannot be assigned to slowing alone.
<span class="eff">With the alternate rule, {tx(times("panels do not slow what flies through them", "575"))} / {tx(times("panels do not slow what flies through them", "725"))} / {tx(times("panels do not slow what flies through them", "975"))}. With a high stripping coefficient, {tx(times("a body that flies through a panel breaks up", "575"))} / {tx(times("a body that flies through a panel breaks up", "725"))} / {tx(times("a body that flies through a panel breaks up", "975"))}.</span></li>
<li><b>How many fragments a modern satellite makes when it breaks up.</b>The NASA model was fitted to older spacecraft. The multiplier 3.5 is a sensitivity test. We have no measured yield for an AI1 breakup.
<span class="eff">With 3.5 times the fragments: {tx(times("break-ups make 3.5 times the fragments", "575"))} / {tx(times("break-ups make 3.5 times the fragments", "725"))} / {tx(times("break-ups make 3.5 times the fragments", "975"))}.</span></li>
<li><b>The radiator of AI1.</b> Its redundancy, vulnerability to punctures and orientation relative to debris all affect loss rates. The exposure factors are assumptions.
<span class="eff">It moves the operator's losses ({100 * EX["575"]["edge_on"]:.2f}% to {100 * EX["575"]["face_on"]:.2f}% of the fleet a year at 550–600 km) more than the ceiling ({tx(times("radiator lying flat, edge-on to the debris", "575"))} to {tx(times("radiator standing across the direction of flight", "575"))}); if a hit on it also ends control: {tx(times("a hit on the radiator leaves the satellite uncontrolled", "575"))} / {tx(times("a hit on the radiator leaves the satellite uncontrolled", "725"))} / {tx(times("a hit on the radiator leaves the satellite uncontrolled", "975"))}.</span></li>
<li><b>How reliably a million satellites are steered down at the end of service.</b>The baseline takes 99%, as Lewis does. Nothing of this size has been operated.
<span class="eff">At 90%: {tx(times("90% of satellites brought down at the end of life", "575"))} / {tx(times("90% of satellites brought down at the end of life", "725"))} / {tx(times("90% of satellites brought down at the end of life", "975"))}.</span></li>
<li><b>The Sun of the next fifty years.</b>The cycle of equation (7) is an average one. A run of weak cycles thins the air and keeps debris up.
<span class="eff">Quiet throughout: {tx(times("the Sun quiet throughout (F10.7 = 70)", "575"))} / {tx(times("the Sun quiet throughout (F10.7 = 70)", "725"))} / {tx(times("the Sun quiet throughout (F10.7 = 70)", "975"))}. Active throughout: {tx(times("the Sun active throughout (F10.7 = 150)", "575"))} / {tx(times("the Sun active throughout (F10.7 = 150)", "725"))} / {tx(times("the Sun active throughout (F10.7 = 150)", "975"))}.</span></li>
<li><b>Small fragments.</b> The initial distribution comes from an ESA model. Converting size to mass, grouping by mass and assigning a single representative mass can change which impacts cause breakups.</li>
<li><b>The top boundary.</b> No objects descend from above 1,100 km. Ejecta above that boundary leave the simulation.</li>
<li><b>Fragment orbits.</b> The model omits inclination families and represents eccentric orbits by a single layer. Fragments can revisit their source altitude.</li>
<li><b>Other operators.</b> The additional licensed-fleet scenario uses a dated list and represents each spacecraft with the background design. It does not cover all future deployments.</li>
<li><b>Satellite design.</b> The scaling assumes no fixed mass per unit. The collision area also sets drag for derelicts, so changing radiator exposure affects both processes.</li>
<li><b>Missing processes.</b> The model lacks explicit explosions, launch constraints, common-mode avoidance failures and long-term atmospheric trends.</li>
</ol>

{h2(8, "million", "Two models on one site")}
<p><a href="/million">A million more</a> uses other collision rules and a different stability test. The results near 1,000 km diverge sharply.</p>
</div>
{t_million()}
<div class="col">
<p>At 950–1,000 km the 200-year threshold here is about {ours200["975"]:,.0f} satellites. The older model’s reproduction test gives about {ps["R < 1, Sun as a cycle"][2]:.0f} or {ps["R < 1, Sun as a cycle, bus only"][2]:.0f} using two different impact assumptions. These figures add separate shell estimates for comparison. They cannot establish a joint capacity.</p>
<p>With the background balancing terms removed but existing active satellites still replaced, our count above 900 km falls to {hi_end / hi_start:.2f} of its initial value after 200 years. The older model, long-term studies {c(18)} and these runs use different environments. Both results require further checks, including a higher upper boundary. Neither is a bound on real orbital capacity.</p>

{h2(9, "limits", "What this does not show")}
<ul>
<li>It does not show that a million satellites cannot fly. It shows where one model puts the limit of each layer, and how wide the uncertainty is.</li>
<li>It is not a forecast of what SpaceX will build. The filing is an envelope, and the satellite is known only from published figures.</li>
<li>It does not say when a collision will happen. The model counts expected numbers in well-mixed layers, not events.</li>
<li>The spread of the {N} mixes is not a probability. Its percentiles describe the chosen parameter ranges and sampling rules.</li>
</ul>

{h2(10, "data", "Data and code")}
<p>The model outputs, comparison runs and reference calculations are in <a href="/compute/results.json">results.json</a>. The interactive figure replays {data["n_runs"]:,} stored runs of the model (<a href="/compute/data.json">data.json</a>); the browser interpolates stored snapshots between two-year samples and the stopping time. The project repository is at <a href="{REPO}">{REPO.replace("https://", "")}</a>. The catalogue of objects in orbit is GCAT (J. McDowell, CC-BY 4.0).</p>

{h2("", "refs", "References")}
<ol class="refs">
<li id="r1">SpaceX, <a href="https://api-prod.fcc.gov/icfs-attachment/exp/api/v1/52755717cf894b1068ecb8a42f851ce9">letter to the FCC of 29 May 2026</a> supplementing its application, ICFS File No. SAT-LOA-20260108-00016 (table of orbital shells; collision-risk table).</li>
<li id="r2">Federal Communications Commission, Space Bureau, Memorandum Opinion and Order and Authorization <a href="https://docs.fcc.gov/public/attachments/DA-26-1273A1.pdf">DA 26-1273</a>, “SpaceX Orbital Data Center System”, 25 November 2026.</li>
<li id="r3">J. Jing, “Kilometre-scale orbital data centres may clear debris by avoiding rocket bodies and defunct satellites”, preprint, Research Square, 28 October 2026, <a href="https://doi.org/10.21203/rs.3.rs-11500348/v1">doi:10.21203/rs.3.rs-11500348/v1</a>.</li>
<li id="r4">H. G. Lewis, “Critical sizes of satellite constellations”, preprint, <a href="https://arxiv.org/abs/2607.29644">arXiv:2607.29644</a>, 2026.</li>
<li id="r5">N. L. Johnson, P. H. Krisko, J.-C. Liou, P. D. Anz-Meador, “NASA's new breakup model of EVOLVE 4.0”, Advances in Space Research 28 (9), 1377–1384, 2001.</li>
<li id="r6">D. J. Kessler, “Derivation of the collision probability between orbiting objects: the lifetimes of Jupiter's outer moons”, Icarus 48, 39–48, 1981.</li>
<li id="r7">D. J. Kessler, B. G. Cour-Palais, “Collision frequency of artificial satellites: the creation of a debris belt”, Journal of Geophysical Research 83 (A6), 2637–2646, 1978.</li>
<li id="r8">J. Williamsen, J. Heagy, P. Mancini, H. Yi, C. Au-Yeung, D. Pechkis, R. Stellingwerf, “Lethal debris creation following untracked orbital debris impacts on a smallsat constellation”, Institute for Defense Analyses, 2023.</li>
<li id="r9">J. M. Picone, A. E. Hedin, D. P. Drob, A. C. Aikin, “NRLMSISE-00 empirical model of the atmosphere”, Journal of Geophysical Research 107 (A12), 1468, 2002.</li>
<li id="r10">MOCAT-pySSEM, MIT Astrodynamics, Space Robotics and Controls Laboratory, pypi.org/project/pyssem (version 0.1.dev465).</li>
<li id="r11">J. McDowell, General Catalog of Artificial Space Objects (GCAT), planet4589.org/space/gcat, release of 10 December 2026, CC-BY 4.0.</li>
<li id="r12">ESA Space Debris Office, <a href="https://www.esa.int/articles/esa-space-environment-report-2026">ESA Space Environment Report 2026</a> (reference population of the MASTER model, figures 2.10–2.11).</li>
<li id="r13">A. J. Piekutowski, “Formation and description of debris clouds produced by hypervelocity impact”, NASA Contractor Report 4707, 1996.</li>
<li id="r14">D. A. Vallado, Fundamentals of Astrodynamics and Applications, table 8-4 (exponential atmosphere).</li>
<li id="r15">SpaceX, half-yearly constellation reports to the FCC, July 2021 to July 2026; J. McDowell, Starlink statistics, planet4589.org/space/con/star/stats.html.</li>
<li id="r16">SpaceX, <a href="https://new.spacex.com/spacexai/starmind">Starmind page</a> and <a href="https://api-prod.fcc.gov/icfs-attachment/exp/api/v1/a81df57a93db4f10ac9c39bfa8373c08">letter to the FCC of 16 September 2026</a> (envelope of the satellite: arrays under 1,500 m², radiator under 200 m², bus under 21 m², under 4,000 kg).</li>
<li id="r17">E. Musk, remarks of 8 June 2026 as summarised by Dealroom on 9 June 2026: a double-sided radiator, “oriented knife-edge to the Sun”, about 1,400 W/m². A paraphrase; the recording was not transcribed for this page.</li>
<li id="r18">J.-C. Liou, N. L. Johnson, “Risks in space from orbiting debris”, Science 311, 340–341, 2006.</li>
<li id="r19">S. G. Turyshev, <a href="https://arxiv.org/abs/2608.27499">Operations, Maintenance, and Industrial Scaling of MW-Class Orbital Data Centers</a>, preprint, 2026.</li>
</ol>
</div>
'''

# ---------------------------------------------------------------- write
results = {
    "mass_resolution": resolution, "paired_runs": paired, "checks": checks, "made": DATE, "page": "https://starlitics.web.app/compute", "unit_kw": KW,
    "total_satellite_cap": 1_000_000, "sum_of_group_maxima": sum(SATS.values()),
    "reference_note": "Separate maxima at assumed unit power. Scale by 50 / max(50, band width in km). No joint deployment implied.",
    "filed": {s: {"groups": FILED[s], "satellites": SATS[s], "gw_at_175_kw": FILED_GW[s], "gw_per_50_km": FILED50[s]} for s in S},
    "ceilings_gw": grid["ceilings"], "units": grid["units"], "lost_share_per_year_by_size": {s: dict(zip(map(str, SIZES), LOST[s])) for s in S},
    "lost_share_per_year_by_radiator_attitude": EX, "one_change_at_a_time": tabs, "sampled_unknowns": smp,
    "flux_geometry": geo["bands"], "million_page": mil["page_satellites"],
}
template = (ROOT / "web" / "page" / "template.html").read_text(encoding="utf-8")
finding_runs = R("finding_runs.json")
results["finding_runs"] = finding_runs
facts = finding.facts(paired)
top = finding.opening(finding_runs, facts)
fills = {"TIMES": top["times"], "SCORE": top["score"], "LIVE0": top["live0"], "LIVE1": top["live1"], "FINDING": top["data"], "WHY": finding.why(facts, top),
         "HOLDS": finding.holds(facts, LAYER), "PAIRS": str(facts["pairs"]), "PMIN": f'{facts["power"][0]:.0f}', "PMAX": f'{facts["power"][1]:.0f}',
         "SIZES": finding.all_sizes(paired, LAYER), "SERIES": finding.series(paired), "WEAK": finding.weak(facts, resolution),
         "NRUNS": f'{data["n_runs"]:,}', "NAV": shell.nav("/compute"), "ICON": shell.ICON, "NEXT": shell.NEXT_RADIATOR, "ARTICLE": ARTICLE,
         "BYTES": str(len(data_text.encode())), "NSIZE": str(len(SIZES) - 1), "NPOWER": str(len(grid["powers"]) - 1), "DATE": DATE,
         "REPO": REPO, "REPO_TEXT": REPO.replace("https://", "")}
ver = shell.copy_assets(OUT, extra=data_text)
page = template
for name, value in fills.items():
    page = page.replace(f"%%{name}%%", value)
page = page.replace("%%VER%%", ver)
if DRAFT:
    page = page.replace("<main>", '<main><p style="position:fixed;z-index:99;left:0;bottom:0;margin:0;padding:4px 10px;background:#b00;color:#fff;font:600 12px sans-serif">DRAFT: sampling numbers are placeholders</p>')
assert "%%" not in page, sorted(set(x[:24] for x in page.split("%%")[1::2]))
(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / "data.json").write_text(data_text, encoding="utf-8")
(OUT / "results.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf-8")
print(f"written {OUT}: index.html {len(page) / 1e3:.0f} kB, data.json {len(data_text) / 1e6:.2f} MB, runs {data['n_runs']}, version {ver}")
print("baseline", {s: num(B[s]) for s in S}, "filed per 50 km", {s: num(FILED50[s]) for s in S}, "fits", n_fit, "of", N)
print("kind", {s: capt(cap("kind", s)) for s in S}, "unkind", {s: capt(cap("unkind", s)) for s in S})
print("size 10/175/1000 kW:", {s: [capt(cap("baseline", s, k)) for k in (10, 175, 1000)] for s in S})
build_radiator.build(OUT.parent)
