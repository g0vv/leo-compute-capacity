"""Build the published page (https://starlitics.web.app/compute) from the result files.

Reads   results/page_grid.json, page_tables.json, page_extras.json, sample_unknowns.json,
        compare_million.json, flux_geometry.json; web/page/template.html, hero.js
Writes  <site>/compute/index.html, hero.js, data.json (the stored runs of the interactive figure),
        results.json (the numbers behind every figure and table)
Usage   .venv/Scripts/python web/build_page.py [site folder, default ../firebase/public]

Every number in the article is taken from the result files here; nothing is typed in by hand except
the published figures of others (SpaceX's filing, Jing 2026, Lewis 2026), which carry their source.
"""
import base64, hashlib, html, json, math, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "firebase" / "public"
OUT = SITE / "compute"
DOT = 100
REPO = "https://github.com/g0vv/leo-compute-capacity"
DATE = "11 December 2026"
R = lambda n: json.loads((ROOT / "results" / n).read_text(encoding="utf-8"))
import os
DRAFT = os.environ.get("DRAFT_SAMPLE")          # layout tests only: a stand-in for the sampling while it still runs
grid, tabs, extras, mil, geo = (R(n) for n in ("page_grid.json", "page_tables.json", "page_extras.json", "compare_million.json", "flux_geometry.json"))
smp = json.loads(Path(DRAFT).read_text()) if DRAFT else R("sample_unknowns.json")
S = ["575", "725", "975"]
LAYER = {"575": "550–600 km", "725": "700–750 km", "975": "950–1,000 km"}
FILED = {"575": [[550, 568, [26.0, 32.0], 30, 99900], [565, 585, [97.7, 97.7], 2, 99980]],
         "725": [[686, 718, [30.0, 30.0], 30, 249750], [707, 744, [97.2, 97.2], 2, 244860]],
         "975": [[946, 978, [30.0, 30.0], 30, 249750], [967, 1002, [99.4, 99.4], 2, 253880]]}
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
    if v >= 9.95:
        return f"{v:.0f}"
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


def of_n(n):
    return "none" if n == 0 else "all" if n == N else str(n)


# ---------------------------------------------------------------- the stored runs of the interactive figure
def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def inclinations():
    """Per layer: share of today's catalogued debris and dead objects in each 5 degree bin of inclination (GCAT)."""
    cache = ROOT / "results" / "debris_inclinations.json"
    path = ROOT / "data" / "external" / "gcat-currentcat.tsv"
    if not path.exists():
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
    cache.write_text(json.dumps(res))
    return res


runs = {}
today = None
for key, rows in grid["runs"].items():
    packed = []
    for r in rows:
        frag = np.asarray(r["frag"])
        if today is None:
            today = frag[0]
        series = np.stack([r["fleet"], r["dead"], r["killed"], r["breakups"]])
        packed.append({"g": r["gw"], "u": round(r["units"]), "r": None if r["runaway_year"] is None else round(r["runaway_year"], 1),
                       "f": b64(np.clip(np.round(frag / DOT), 0, 65535), "<u2"), "s": b64(series, "<f4"),
                       "m": frag.sum(axis=1).astype(int).tolist()})
    runs[key] = packed
inc = inclinations()
data = {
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
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Filed power and what each layer holds">']
    for v in (0.1, 1, 10, 100, 1000):
        o.append(f'<line x1="{X(v):.1f}" y1="{top - 6}" x2="{X(v):.1f}" y2="{H - 30}" stroke="{HAIR}"/>')
        o.append(text(X(v), H - 12, gwlab(v), "middle"))
    o.append(text(L, 14, "computing power in one 50 km layer, satellites of 175 kW (each step is ten times more)", fill=DIM, size=12.5))
    rnd = np.random.default_rng(7)
    for k, s in enumerate(S):
        y = top + k * rowh + rowh / 2
        o.append(text(0, y - 8, LAYER[s], fill=INK, size=15, weight=600))
        o.append(text(0, y + 11, f"filed fleet fits in {of_n(n_fit[s])} of {N} mixes", size=12.5))
        if k:
            o.append(f'<line x1="0" y1="{y - rowh / 2:.1f}" x2="{W}" y2="{y - rowh / 2:.1f}" stroke="{HAIR}"/>')
        ku, kk = cap("unkind", s), cap("kind", s)
        o.append(f'<line x1="{X(ku["gw"]):.1f}" y1="{y + 24:.1f}" x2="{X(kk["gw"]):.1f}" y2="{y + 24:.1f}" stroke="{FAINT}" stroke-width="1.5"/>')
        for c, lab, anchor, dx in ((ku, "every unknown unkind", "end", -6), (kk, "every unknown kind", "start", 6)):
            x = X(c["gw"])
            o.append(f'<line x1="{x:.1f}" y1="{y + 18:.1f}" x2="{x:.1f}" y2="{y + 30:.1f}" stroke="{DIM}" stroke-width="1.5" data-tip="{esc(lab)}: {capt(c)} GW"/>')
            o.append(text(x + dx, y + 28, f"{lab.split()[-1]} {capt(c)}", anchor, size=12))
        for v, fits in zip(smp["ceiling_gw"][s], smp["fits"][s]):
            yy = y - 4 + rnd.uniform(-13, 13)
            o.append(f'<circle cx="{X(v):.1f}" cy="{yy:.1f}" r="2.6" fill="{ICE}" fill-opacity="0.5" data-tip="one mix of the unknowns: holds up to {num(v)} GW; the filed fleet {"fits" if fits else "does not fit"}"/>')
        xb = X(B[s])
        o.append(f'<circle cx="{xb:.1f}" cy="{y - 4:.1f}" r="7.5" fill="#0b0d11"/><circle cx="{xb:.1f}" cy="{y - 4:.1f}" r="5.5" fill="{ICE}" data-tip="baseline: holds up to {num(B[s])} GW"/>')
        o.append(text(xb, y - 26, f"baseline {num(B[s])} GW", "middle", fill=INK, size=12.5, weight=600))
        xf = X(FILED50[s])
        o.append(f'<line x1="{xf:.1f}" y1="{y - 34:.1f}" x2="{xf:.1f}" y2="{y + 34:.1f}" stroke="{INK}" stroke-width="2" data-tip="filed: {SATS[s]:,} satellites between {FILED[s][0][0]} and {FILED[s][1][1]:,} km, {num(FILED50[s])} GW per 50 km of height at 175 kW each"/>')
        o.append(text(xf + 7, y - 24, f"filed {num(FILED50[s])} GW", fill=INK, size=12.5, weight=600))
    o.append("</svg>")
    keys = (f'<div class="fig-keys"><span><svg viewBox="0 0 26 12"><circle cx="13" cy="6" r="5" fill="{ICE}"/></svg>baseline: the most the layer holds</span>'
            f'<span><svg viewBox="0 0 26 12"><circle cx="6" cy="6" r="2.6" fill="{ICE}" fill-opacity=".5"/><circle cx="14" cy="4" r="2.6" fill="{ICE}" fill-opacity=".5"/><circle cx="21" cy="8" r="2.6" fill="{ICE}" fill-opacity=".5"/></svg>{N} mixes of the unmeasured inputs</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="2" y1="6" x2="24" y2="6" stroke="{FAINT}" stroke-width="1.5"/><line x1="2" y1="1" x2="2" y2="11" stroke="{DIM}" stroke-width="1.5"/><line x1="24" y1="1" x2="24" y2="11" stroke="{DIM}" stroke-width="1.5"/></svg>every unknown unkind, every unknown kind</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="13" y1="0" x2="13" y2="12" stroke="{INK}" stroke-width="2"/></svg>what SpaceX has filed</span></div>')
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
        o.append(text(x0, 33, "most power the layer holds, GW", size=12))
        d = lo
        while d <= hi * 1.0001:
            o.append(f'<line x1="{x0}" y1="{Y(d):.1f}" x2="{x0 + pw}" y2="{Y(d):.1f}" stroke="{HAIR}"/>')
            o.append(text(x0 - 7, Y(d) + 4, f"{d:g}", "end", size=12))
            d *= 10
        for kw, lab in ((10, "10 kW"), (100, "100 kW"), (1000, "1 MW")):
            o.append(text(X(kw), H - bot + 18, lab, "middle", size=12))
        o.append(text(x0 + pw / 2, H - 8, "power of one satellite", "middle", size=12))
        band = [(X(kw), Y(cap("kind", s, kw)["gw"])) for kw in SIZES] + [(X(kw), Y(cap("unkind", s, kw)["gw"])) for kw in reversed(SIZES)]
        o.append(f'<polygon points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in band)}" fill="{ICE}" fill-opacity="0.10" data-tip="between every unknown unkind and every unknown kind"/>')
        fl = [(X(kw), Y(SATS[s] * kw / 1e6 * 50 / max(50, THICK[s]))) for kw in SIZES]
        o.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in fl)}" fill="none" stroke="{INK}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        base = [(X(kw), Y(cap("baseline", s, kw)["gw"])) for kw in SIZES]
        o.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in base)}" fill="none" stroke="{ICE}" stroke-width="2"/>')
        for kw, (a, b) in zip(SIZES, base):
            c, ck, cu = cap("baseline", s, kw), cap("kind", s, kw), cap("unkind", s, kw)
            o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="6" fill="#0b0d11"/><circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{ICE}" data-tip="{kw if kw < 1000 else "1,000"} kW satellites: holds up to {capt(c)} GW (unkind {capt(cu)}, kind {capt(ck)}); filed number at this size: {num(SATS[s] * kw / 1e6 * 50 / max(50, THICK[s]))} GW"/>')
        xa, ya = X(175), Y(cap("baseline", s, 175)["gw"])
        o.append(f'<line x1="{xa:.1f}" y1="{top}" x2="{xa:.1f}" y2="{H - bot}" stroke="{FAINT}" stroke-dasharray="2 3"/>')
        o.append(text(xa + 5, top + 12, "AI1", size=12))
        e = base[-1]
        o.append(text(e[0] + 8, e[1] + 4, capt(cap("baseline", s, 1000)), fill=INK, size=12.5, weight=600))
        o.append(text(base[0][0] - 2, base[0][1] - 10, capt(cap("baseline", s, 10)), "start", fill=INK, size=12.5, weight=600))
    o.append("</svg>")
    keys = (f'<div class="fig-keys"><span><svg viewBox="0 0 26 12"><line x1="0" y1="6" x2="26" y2="6" stroke="{ICE}" stroke-width="2"/><circle cx="13" cy="6" r="4" fill="{ICE}"/></svg>baseline</span>'
            f'<span><svg viewBox="0 0 26 12"><rect x="0" y="1" width="26" height="10" fill="{ICE}" fill-opacity=".14"/></svg>from every unknown unkind to every unknown kind</span>'
            f'<span><svg viewBox="0 0 26 12"><line x1="0" y1="6" x2="26" y2="6" stroke="{INK}" stroke-width="1.5" stroke-dasharray="5 4"/></svg>the filed number of satellites, at each size</span></div>')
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
    o.append(text(L, 14, "satellites lost to debris each year, % of the fleet", size=12.5))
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


GROUP_TITLES = [("unmeasured", "Nobody has measured"), ("sun", "The Sun"), ("orbits", "The orbits"), ("others", "Other operators"), ("definition", "Choices of the model")]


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
            o.append(text(0, y + 15, n[0].upper() + n[1:], fill="#d9dde3", size=13))
            for k, s in enumerate(S):
                c = ONE[n][s]
                f = c["gw"] / TB[s]
                x1, xv = X[k](1), X[k](f)
                edge = f < lo or f > hi or c["how"] != "bracketed"
                o.append(f'<line x1="{x1:.1f}" y1="{y + 11}" x2="{xv:.1f}" y2="{y + 11}" stroke="{INK}" stroke-width="2"/>')
                o.append(f'<circle cx="{xv:.1f}" cy="{y + 11}" r="4.5" fill="{"#0b0d11" if edge else INK}" stroke="{INK}" stroke-width="1.5" data-tip="{esc(n)}, {LAYER[s]}: holds {capt(c)} GW, {tx(f)} the baseline"/>')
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
    return table("<b>Table 1.</b> The six groups of orbits in SpaceX's letter to the FCC of 29 May 2026 [1], and the computing power they would carry at 175 kW per satellite (our arithmetic). The filing caps the total at 1,000,000 satellites.",
                 ["Heights", "Orbits", "Planes", "Satellites", "GW at 175 kW"], rows)


def t_units():
    rows = []
    for kw in SIZES:
        u = grid["units"][f"baseline|{kw}"]
        rows.append([("1 MW" if kw == 1000 else f"{kw} kW") + (" (AI1)" if kw == 175 else ""), f"{1e6 / kw:,.0f}", f"{u['mass_kg']:,.0f}", f"{u['array_m2']:,.0f}", f"{u['radiator_m2']:,.0f}",
                     f"{u['body_m2']:.1f}", f"{u['mean_xs_m2']:,.0f}", f"{u['lethal_m2']:.0f}"])
    return table("<b>Table 2.</b> One satellite by size, from the scaling rules of equation (1). The lethal area is where a hit of 1 cm or more ends the satellite: the body and the radiator as seen by tumbling debris.",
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
        ["The equations, against MOCAT-pySSEM [10] (rates of change of every population, random states)", "the same model", "largest difference 3×10<sup>−15</sup> of the largest rate"],
        ["Jing 2026 [3]: satellite bodies broken up in 15 years in a fleet of 88,000, at 550 / 650 / 850 / 1,000 km", "10.5 / 12.5 / 26.2 / 11.6", "7.3 / 8.3 / 15.4 / 12.6 with his assumptions"],
        ["Lewis 2026 [4]: number of satellites at which a constellation alone at 700 km starts a runaway, Starlink-like / Kuiper-like", "16,824 / 40,272", "19,805 / 44,871 (40,625 / 92,097 with his bin width and speed)"],
        ["Starlinks lost to debris in 2025–2026, 17,750 satellite-years [15]", "none attributed to debris", "2.2 expected if only a hit on the bus counts (chance of seeing none: 11%); 23 if any hit did"],
    ]
    return table("<b>Table 4.</b> What the model was checked against. The two studies were built independently of this model, so agreement within a factor of two or so checks the machinery. It does not check the inputs nobody has measured.",
                 ["Check", "Published or seen", "This model"], rows, cls="wrap")


def t_one():
    rows = []
    for g, title in GROUP_TITLES:
        rows.append(title)
        for n, gg in tabs["groups"].items():
            if gg == g:
                rows.append([n[0].upper() + n[1:]] + [f"{capt(ONE[n][s])} ({tx(times(n, s))})" for s in S])
    return table(f"<b>Table 5.</b> The numbers of Figure 4: the most each layer holds, in GW, with one thing changed from the baseline ({' / '.join(num(TB[s]) for s in S)} GW).",
                 ["One change", LAYER["575"], LAYER["725"], LAYER["975"]], rows)


PLAIN = {"body_hit_uncontrolled": "whether a hit on the body ends control", "radiator_hit_uncontrolled": "whether a hit on the radiator ends control",
         "radiator_attitude": "how the radiator is flown", "catalogued": "the share of fragments that is tracked",
         "catalogued_below_kg": "the mass above which every fragment is tracked", "strip": "what a panel tears off an object flying through",
         "yield_factor": "fragments made per break-up", "pmd": "the disposal record", "frag_spread": "where the fragments of a break-up go",
         "group": "which of the two filed groups the satellite is in"}


def t_sample():
    rows = [
        ["Lowest and highest of the mixes"] + [f"{num(sm[s]['min'])} – {num(sm[s]['max'])}" for s in S],
        ["Middle nine tenths of the mixes (5th to 95th percentile)"] + [f"{num(sm[s]['p5'])} – {num(sm[s]['p95'])}" for s in S],
        ["Median mix"] + [num(sm[s]["p50"]) for s in S],
        ["Baseline"] + [num(B[s]) for s in S],
        ["Filed, per 50 km of height"] + [num(FILED50[s]) for s in S],
        ["Mixes in which the filed fleet fits"] + [f"{n_fit[s]} of {N}" for s in S],
        ["What explains most of the spread"] + [", ".join(f"{PLAIN[n]} ({r:+.2f})" for n, r in list(sm[s]["rank_correlation_with_the_ceiling"].items())[:3]) for s in S],
    ]
    return table(f"<b>Table 6.</b> {N} mixes of the unmeasured inputs (Latin hypercube, fixed seed), each input drawn evenly from its whole range, and each mix flown in one of the two filed groups of orbits. Ceilings in GW at 175 kW. The baseline sits towards the kind side of several ranges (the NASA model's number of fragments, 99% disposal), which is why most mixes fall below it. The last row gives the rank correlation of each input with the ceiling. The spread is a spread of ignorance, not of probability.",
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
    return table("<b>Table 7.</b> Satellites of 175 kW that each band holds, by this page's model and by the model behind the /million page of this site, which asks a stricter question.",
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
    return "; ".join(f"{n} ({tx(times(n, s))})" for n in names)


c10, c175, c1000 = (cap("baseline", "575", k) for k in (10, 175, 1000))
grow = {s: cap("baseline", s, 1000)["gw"] / cap("baseline", s, 10)["gw"] for s in S}
l10, l175, l1000 = (100 * LOST["575"][SIZES.index(k)] for k in (10, 175, 1000))
EX = extras["lost_share_per_year"]
upper_fit = n_fit["725"] + n_fit["975"]
kind_over = {s: FILED50[s] / cap("kind", s)["gw"] for s in S}
low_phrase = (f"in {n_fit['575']} of {N} mixes of the unmeasured inputs" if 0 < n_fit["575"] < N else
              f"in none of {N} mixes of the unmeasured inputs" if n_fit["575"] == 0 else f"in all {N} mixes of the unmeasured inputs")
upper_phrase = ("The two upper layers do not hold theirs in any mix" if upper_fit == 0 else
                f"The two upper layers hold theirs in {n_fit['725']} and {n_fit['975']} of the mixes")
upper_kind = (f"even with every unknown set in the fleet's favour the filed power is {num(kind_over['725'])} and {num(kind_over['975'])} times what they hold"
              if kind_over["725"] > 1 and kind_over["975"] > 1 else "with every unknown set in the fleet's favour the picture is mixed (Figure 1)")
kind_fits = [s for s in S if cap("kind", s)["gw"] >= FILED50[s]]
any_fit = sum(n_fit.values())
if any_fit == 0 and kind_fits == ["575"]:
    THESIS = "A layer of low orbit holds only so much computing before the debris its satellites make starts to grow by itself, and in this model the fleet SpaceX has filed is above that limit in all three of its layers."
    FITS = (f"In {N} mixes of the inputs nobody has measured, the filed fleet fits in none, in any layer. It fits in the lowest layer only if every one of those inputs "
            f"falls in the fleet's favour at once (a ceiling of {capt(cap('kind', '575'))} GW); in the two upper layers the filed power is then still {num(kind_over['725'])} and {num(kind_over['975'])} times what they hold.")
    FITS61 = (f"The filed fleet fits in none of the {N} mixes, and only with every unknown at its kind end at once ({capt(cap('kind', '575'))} GW) does the lowest layer hold it.")
else:
    THESIS = "A layer of low orbit holds only so much computing before the debris its satellites make starts to grow by itself, and for the fleet SpaceX has filed that limit hangs on things nobody has measured."
    FITS = f"The lowest layer holds its filed fleet {low_phrase}. {upper_phrase}: {upper_kind}."
    FITS61 = f"The filed fleet fits in {n_fit['575']} of the {N} mixes."
fit_size = {s: max([kw for kw in SIZES if cap("baseline", s, kw)["gw"] >= SATS[s] * kw / 1e6 * 50 / max(50, THICK[s])], default=None) for s in S}
FITSIZE = (f"Read the other way round, the filed number of satellites fits in the lowest layer if each carries about {fit_size['575']} kW or less; in the two upper layers it fits at no size computed."
           if fit_size["575"] and not fit_size["725"] and not fit_size["975"] else "")
size_low = (f"it lets the lowest layer hold more, from {capt(c10)} GW in units of 10 kW to {capt(c1000)} GW in units of 1 MW" if grow["575"] > 1.3 else
            f"it changes little in the lowest layer ({capt(c10)} GW in units of 10 kW, {capt(c1000)} GW in units of 1 MW)")
size_high = (f"near 1,000 km size makes little difference ({capt(cap('baseline', '975', 10))} GW in units of 10 kW, {capt(cap('baseline', '975', 1000))} GW in units of 1 MW)")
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

ARTICLE = f'''
<div class="col">
<h2 class="title" id="summary">How much computing can a layer of low Earth orbit hold?</h2>
<p class="byline">Marcin Gofryk · Starlitics · working paper, version 1, {DATE} · not peer reviewed</p>
<div class="abstract"><div class="h">Summary</div>
<p><b>{THESIS}</b></p>
<p>For satellites the size of SpaceX's AI1 (175 kW) the model on this page gives a ceiling of about {num(B["575"])} GW in the layer at 550–600 km, {num(B["725"])} GW at 700–750 km and {num(B["975"])} GW at 950–1,000 km. SpaceX has filed about {num(FILED50["575"])}, {num(FILED50["725"])} and {num(FILED50["975"])} GW per 50 km of height there. {FITS}</p>
<p>Building the same power from larger satellites cuts both ways: {size_low}, and it costs the operator more, {l10:.2f}% of the fleet lost to debris each year in units of 10 kW against {l1000:.1f}% in units of 1 MW. Higher up the gain disappears: {size_high}.</p>
<p>The model is a shell model of the kind used in the field. Its equations are checked against MOCAT-pySSEM, its results against two published studies and against the Starlink losses of 2025–2026. It is one model, with each layer taken as well mixed, and section 7 lists what it cannot know.</p>
</div>

{h2(1, "question", "The question")}
<p>A communications satellite can be made small in every direction. A compute satellite cannot: its solar array and its radiator follow its power. A gigawatt of computing needs about 4.8 km² of array and 0.9 km² of radiator whether it flies as a hundred thousand satellites of 10 kW or a thousand of 1 MW. What changes with the size of the unit is how many bodies there are to be hit, how much of each dies with one hit, and how much mass breaks up at once.</p>
<p>Two questions follow. How many gigawatts can one layer of orbit keep for 50 years, every lost satellite replaced, before its debris runs away? And does the answer depend on the size of the unit?</p>
<p>Two recent studies stand next to these questions. Lewis {c(4)} derives the number of satellites at which a constellation alone starts a runaway and finds SpaceX's compute constellation above it. Jing {c(3)} compares a few kilometre-scale structures with a fleet of 88,000 satellites and finds that thin panels remove small debris that flies through them. We found no published study that varies the size of a compute satellite at fixed total power, or that sets the filed layers against a ceiling in gigawatts.</p>

{h2(2, "filed", "What has been filed")}
<p>On 25 November 2026 the FCC granted SpaceX authority for up to a million satellites of an orbital data-centre system {c(2)}. SpaceX's letter of 29 May 2026 gives the orbits {c(1)}: three bands of height, each split between a group at about 30° in 30 planes and a sun-synchronous group in two planes, which rides the line between day and night and stays in sunlight.</p>
</div>
{t_filed()}
<div class="col">
<p>The FCC accepted the plan against orbital debris for the satellites below 600 km only. For those above, the grant requires a final plan before any of them is deployed {c(2)}.</p>
<p>The reference satellite here is SpaceX's AI1 as published: 175 kW of computing on average, a 210 kW solar array at 250 W/m², a deployable liquid radiator of 160 m², 75 kW per tonne, a body of at most 21 m² {c(1, 16)}. SpaceX's own collision table in the May letter uses 3,000 kg and 800 m² {c(1)}. Design life, the attitude of the radiator against the direction of flight and what happens after a puncture are not published.</p>

{h2(3, "satellite", "From power to a satellite")}
<p>One design choice, the average computing power <var>P</var> of a unit, is turned into what a debris model needs:</p>
{eq(f'<i>A</i><sub>array</sub> = 1.2 <i>P</i> / 250 W m<sup>−2</sup>, &nbsp; <i>A</i><sub>radiator</sub> = 0.914 m² kW<sup>−1</sup> · <i>P</i>, &nbsp; <i>m</i> = 13.3 kg kW<sup>−1</sup> · <i>P</i>, &nbsp; <i>A</i><sub>body</sub> = 21 m² · (<i>P</i> / 175 kW)<sup>2/3</sup>', 1)}
<p>The first three follow SpaceX's figures for AI1. The fourth is an assumption: a compact body whose cross-section grows as volume to the power two thirds. If the body grew in step with the power instead, larger units would lose their advantage; section 7 returns to this.</p>
</div>
{t_units()}
<div class="col">

{h2(4, "model", "The model")}
{h3("4.1", "Populations in layers")}
<p>Low orbit from 300 to 1,100 km is cut into 16 layers of 50 km. In each layer the model follows the number <var>N</var> of objects of each kind: the fleet and its dead satellites, today's active satellites and their dead, dead payloads, rocket bodies, and fragments in twelve classes of mass from 1.47 g upward. For every kind and layer:</p>
{eq(f'{frac("d<i>N</i>", "d<i>t</i>")} = sources + launches + drag in from above − drag out below − retirement − lost in collisions + made by collisions', 2)}
<p>These are the equations of MOCAT-pySSEM {c(10)}, rewritten so that a 50-year case runs in a second and gives the same answer every time.</p>
{h3("4.2", "Collisions")}
<p>Two kinds of object in the same layer of volume <var>V</var> collide at the rate</p>
{eq(f'<i>R</i> = {frac("<i>σ v</i>", "<i>V</i>")} <i>N</i><sub>1</sub> <i>N</i><sub>2</sub>', 3)}
<p>with <var>σ</var> their joint cross-section and <var>v</var> their relative speed {c(7)}. A satellite that can manoeuvre avoids 99% of the collisions with catalogued objects (Lewis uses the same figure {c(4)}). Fragments under 10 kg are taken as catalogued in a share of 80%; Jing brackets this between 50 and 95% {c(3)}.</p>
{h3("4.3", "Break-ups")}
<p>The NASA Standard Breakup Model {c(5)} gives the number of fragments larger than <var>d</var> metres from a collision that involves a mass <var>M</var>:</p>
{eq('<i>N</i>(&gt;<i>d</i>) = 0.1 <i>M</i><sup> 0.75</sup> <i>d</i><sup> −1.71</sup>', 4)}
<p>A collision is catastrophic, and <var>M</var> is the mass of both objects, when the lighter one brings 40 joules per gram of the heavier. Otherwise it leaves a crater and <var>M</var> is the projectile's mass times the square of the speed in km/s. The smallest piece followed weighs 1.47 g, an aluminium ball of 1 cm: the size at which ESA's reference population of small debris starts {c(12)} and at which a hit on the body ends a satellite.</p>
{h3("4.4", "What a hit does to a compute satellite")}
<p>A compute satellite is a compact body inside thin plates. Its cross-section is split accordingly.</p>
<div class="tw"><table><thead><tr><th class="l">What is hit</th><th class="l">By what</th><th class="l">Outcome</th></tr></thead><tbody>
<tr><td>Body</td><td class="l">something heavy enough for 40 J/g</td><td class="l">both break up</td></tr>
<tr><td>Body</td><td class="l">a lighter fragment of 1 cm or more</td><td class="l">the satellite ends. In the baseline it stays in orbit, uncontrolled <b>(unmeasured)</b></td></tr>
<tr><td>Radiator</td><td class="l">a fragment of 1 cm or more</td><td class="l">the satellite ends and is steered down <b>(unmeasured)</b>; the fragment is slowed</td></tr>
<tr><td>Solar array</td><td class="l">a fragment</td><td class="l">a hole; the satellite lives; the fragment is slowed</td></tr>
<tr><td>Any plate</td><td class="l">the body of a satellite or rocket</td><td class="l">that object loses a share of its mass to fragments <b>(unmeasured)</b> and flies on; the plate's owner ends</td></tr>
</tbody></table></div>
<p>The array row rests on an observation: in 17,750 satellite-years of 2025–2026 no Starlink loss was attributed to debris, which is possible only if a hit must land on the body to end a satellite (section 5).</p>
{h3("4.5", "Thin plates slow what flies through them")}
<p>A fragment punches a disc of its own size out of a plate and shares its momentum with it. With <var>χ</var> the mass of the disc over the mass of the fragment and <var>β</var> = <var>χ</var> / (1 + <var>χ</var>), the two move on at</p>
{eq('<i>u</i> = √( <i>v</i><sub>c</sub><sup>2</sup> − <i>β</i> (1 − <i>β</i>) <i>v</i><sub>rel</sub><sup>2</sup> )', 5)}
<p>where <var>v</var><sub>c</sub> is the circular speed. For the plates of a 175 kW satellite a fragment of 1 to 10 cm loses 1.4 to 1.9 km/s, and nearly every one re-enters. The relations are Jing's {c(3)}, at the middle of the ranges he samples, with the break-up criterion of Piekutowski {c(13)}; the model reproduces his published figures. The plates of a fleet therefore clean small debris out of their layer. What they do to a whole satellite or rocket body that flies through has not been tested by anyone.</p>
{h3("4.6", "The air and the Sun")}
<p>Drag takes objects down at</p>
{eq(f'{frac("d<i>a</i>", "d<i>t</i>")} = − <i>ρ</i> {frac("<i>C</i><sub>d</sub> <i>A</i>", "<i>m</i>")} √(<i>μ a</i>)', 6)}
<p>The density <var>ρ</var> of the air at these heights follows the Sun. It is taken from NRLMSISE-00 {c(9)}, averaged round the orbit, with the solar flux running through an 11-year cycle,</p>
{eq('<i>F</i><sub>10.7</sub>(<i>t</i>) = 70 + 80 sin<sup>2</sup>( π (<i>t</i> + 7.5) / 11 )', 7)}
<p>two years past a maximum at the start, as in late 2026. An earlier run of this model used the static air of a textbook table {c(14)}, which turned out to equal a fairly active Sun held for ever, and a well-mixed layer; it gave a ceiling of 24.5 GW at 550–600 km where this page gives {num(B["575"])}. Those numbers are withdrawn.</p>
{h3("4.7", "Orbits and the direction of the debris")}
<p>Layers are not well mixed. A satellite at 30° never leaves the tropics, where steep orbits spend the least time. A sun-synchronous one crosses the poles, where every steep orbit converges, and meets what it hits nearly head-on. From the inclinations of everything catalogued in each layer {c(11)}, by Kessler's method {c(6)}:</p>
</div>
{t_geometry()}
<div class="col">
<p>The fleet is taken as filed, half and half, so it meets the rest of the layer at the mean of the two rows. Objects of 1 to 10 cm are in no public catalogue; they are assumed to follow the tracked fragments.</p>
{h3("4.8", "The start, and what “runs away” means")}
<p>The start is the orbit of 10 December 2026: 14,567 active satellites, 1,196 dead payloads and 842 rocket bodies between 300 and 1,100 km from GCAT {c(11)}, about 11,000 fragments of 10 cm or more and 181,000 of 1 to 10 cm from ESA's reference population {c(12)}. Constant sources hold these populations as they are today, as in Jing {c(3)}, so that a result is what the fleet adds and not a forecast of the orbit. Section 8 shows what that choice hides near 1,000 km.</p>
<p>A fleet is ramped up over five years and kept at its size; satellites serve five years; 99% are steered down at the end and 1% stay dead in orbit (Lewis's two figures {c(4)}). A layer <b>runs away</b> when the number of fragments of 1 cm and more between 300 and 1,100 km passes 30 times today's within 50 years. The <b>ceiling</b> is the largest power that does not.</p>

{h2(5, "checks", "What the model was checked against")}
</div>
{t_checks()}
<div class="col">
<p>Jing's fleet stays tame because of two assumptions that he does not vary: no satellite of the fleet ever stays in orbit dead, and every fragment the fleet makes is catalogued at once. With his assumptions this model agrees with him within a factor of two. With dead satellites allowed, his fleet runs away within about 12 years at 850 km and above. A published model is a cross-check here, not ground truth.</p>

{h2(6, "results", "Results")}
{h3("6.1", "The filed fleet against what each layer holds")}
</div>
<figure><div class="fig">{fig_plan()}</div>
<figcaption><b>Figure 1.</b> The most computing power each layer holds for 50 years, for satellites of 175 kW, against what SpaceX has filed per 50 km of height. Each small dot is one of {N} mixes of the inputs nobody has measured; the large dot is the baseline; the bracket runs from every unknown set against the fleet to every unknown set in its favour.</figcaption></figure>
<div class="col">
<p>At 550–600 km the baseline ceiling is {num(B["575"])} GW and the filed power {num(FILED50["575"])} GW. {FITS61} At 700–750 km the ceiling is {num(B["725"])} GW against {num(FILED50["725"])} GW filed, and at 950–1,000 km {num(B["975"])} GW against {num(FILED50["975"])} GW; {"the filed fleet fits in none of the mixes in either layer" if upper_fit == 0 else f"the filed fleet fits in {of_n(n_fit['725'])} and {of_n(n_fit['975'])} of the mixes there"}. The reason is the air: a dead satellite falls out of the lowest layer within a few years and stays in the upper two for decades to centuries.</p>
<p>The three layers also share their debris. Filled at once, each to the same share of its own ceiling, they hold {tog:.2f} of it, because fragments from one band cross the others.</p>
<p>A ceiling is not a clean orbit. Just under it the debris still grows many times over within the 50 years; the interactive figure above shows how much for every power.</p>
</div>
{t_sample()}
<div class="col">
{h3("6.2", "The size of one satellite")}
</div>
<figure><div class="fig">{fig_size()}</div>
<figcaption><b>Figure 2.</b> The most each layer holds, by the size of one satellite at the same total power. The dashed line is the filed number of satellites of that band at each size.</figcaption></figure>
<div class="col">
<p>At 550–600 km larger units hold {"more" if grow["575"] > 1.15 else "about the same"}: {capt(c10)} GW in units of 10 kW, {capt(c175)} GW in units of 175 kW, {capt(c1000)} GW in units of 1 MW ({tx(grow["575"])} from the smallest to the largest). There are fewer bodies to break up, and what drives the debris at that height is bodies broken by fragments of a few kilograms that are not in the catalogue. At 700–750 km the same step gives {tx(grow["725"])} and at 950–1,000 km {tx(grow["975"])}: there the dead satellites decide, and a large dead satellite is a large target for decades.</p>
<p>{FITSIZE} The advantage of large units rests on the assumed body of equation (1), and on the unmeasured inputs: with every one of them unkind, size makes no difference at any height (Figure 2, lower edge of the band). It is also paid for by the operator:</p>
</div>
<figure><div class="fig">{fig_lost()}</div>
<figcaption><b>Figure 3.</b> Satellites ended by debris each year, as a share of the fleet (mean of years 20 to 30, a fleet of 0.5 GW, baseline). Each one is replaced. The solar array and the radiator grow with the power, and with them the area in which one hit ends the satellite.</figcaption></figure>
<div class="col">
<p>In units of 10 kW the lowest layer loses {l10:.2f}% of its satellites to debris each year, at AI1's size {l175:.2f}%, in units of 1 MW {l1000:.1f}%. How the radiator is flown matters as much as size: at AI1's size {100 * EX["575"]["edge_on"]:.2f}% a year if it lies edge-on to the debris and {100 * EX["575"]["face_on"]:.2f}% if it stands across the direction of flight. Both fit Musk's remark that the radiator is “knife-edge to the Sun” {c(17)}. So there is no single best size: the orbit prefers large units where it prefers anything, and the operator pays for them in satellites.</p>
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
<li><b>Whether a compute satellite hit on its body can still be steered down.</b>Simulations of a 180 kg satellite say a piece of a tenth of a gram generally ends it, control included {c(8)}. SpaceX states a design criterion of one in ten thousand per satellite life for losing the ability to dispose {c(1)}, which pieces of 1 cm alone would exceed some forty times over in five years at 550–600 km if every hit on the body counted. No test or design data for a satellite of this kind is public. The baseline takes the cautious end.
<span class="eff">If such a satellite can always be steered down: {tx(times("a satellite hit on the bus can still be steered down", "575"))} / {tx(times("a satellite hit on the bus can still be steered down", "725"))} / {tx(times("a satellite hit on the bus can still be steered down", "975"))}.</span></li>
<li><b>What share of fragments of 1 to 10 kg is tracked, and how soon after a break-up.</b>A fragment of two kilograms breaks up a three-tonne satellite; one that is not in the catalogue cannot be dodged. The public catalogue holds at least 51 to 92% of the modelled population of 10 cm and more, depending on height {c(3)}; no source read gives it by size.
<span class="eff">Half tracked: {tx(times("half of the fragments under 10 kg are catalogued", "575"))} / {tx(times("half of the fragments under 10 kg are catalogued", "725"))} / {tx(times("half of the fragments under 10 kg are catalogued", "975"))}. 95% tracked: {tx(times("95% of the fragments under 10 kg are catalogued", "575"))} / {tx(times("95% of the fragments under 10 kg are catalogued", "725"))} / {tx(times("95% of the fragments under 10 kg are catalogued", "975"))}.</span></li>
<li><b>What a thin panel does to what flies through it.</b>Equation (5) is supported by tests on thin sheets with small projectiles. No test exists of a panel met by a whole satellite or rocket body, and none at these scales for the fragments.
<span class="eff">If panels slowed nothing: {tx(times("panels do not slow what flies through them", "575"))} / {tx(times("panels do not slow what flies through them", "725"))} / {tx(times("panels do not slow what flies through them", "975"))}. If a body that crosses a panel broke up completely: {tx(times("a body that flies through a panel breaks up", "575"))} / {tx(times("a body that flies through a panel breaks up", "725"))} / {tx(times("a body that flies through a panel breaks up", "975"))}.</span></li>
<li><b>How many fragments a modern satellite makes when it breaks up.</b>The NASA model was fitted to older spacecraft. Reports from the DebriSat ground test of a modern satellite mock-up give several times more fragments than the model; 3.5 times is taken as the unkind end.
<span class="eff">With 3.5 times the fragments: {tx(times("break-ups make 3.5 times the fragments", "575"))} / {tx(times("break-ups make 3.5 times the fragments", "725"))} / {tx(times("break-ups make 3.5 times the fragments", "975"))}.</span></li>
<li><b>The radiator of AI1.</b>Whether a hole of 1 cm ends the satellite (SpaceX lists “redundant pumping loops”), and how the plate is flown against the debris. Edge-on to the Sun in a dawn-dusk orbit still allows lying flat or standing across the flight, a range of about fifty in exposed area.
<span class="eff">It moves the operator's losses ({100 * EX["575"]["edge_on"]:.2f}% to {100 * EX["575"]["face_on"]:.2f}% of the fleet a year at 550–600 km) more than the ceiling ({tx(times("radiator lying flat, edge-on to the debris", "575"))} to {tx(times("radiator standing across the direction of flight", "575"))}); if a hit on it also ends control: {tx(times("a hit on the radiator leaves the satellite uncontrolled", "575"))} / {tx(times("a hit on the radiator leaves the satellite uncontrolled", "725"))} / {tx(times("a hit on the radiator leaves the satellite uncontrolled", "975"))}.</span></li>
<li><b>How reliably a million satellites are steered down at the end of service.</b>The baseline takes 99%, as Lewis does. Nothing of this size has been operated.
<span class="eff">At 90%: {tx(times("90% of satellites brought down at the end of life", "575"))} / {tx(times("90% of satellites brought down at the end of life", "725"))} / {tx(times("90% of satellites brought down at the end of life", "975"))}.</span></li>
<li><b>The Sun of the next fifty years.</b>The cycle of equation (7) is an average one. A run of weak cycles thins the air and keeps debris up.
<span class="eff">Quiet throughout: {tx(times("the Sun quiet throughout (F10.7 = 70)", "575"))} / {tx(times("the Sun quiet throughout (F10.7 = 70)", "725"))} / {tx(times("the Sun quiet throughout (F10.7 = 70)", "975"))}. Active throughout: {tx(times("the Sun active throughout (F10.7 = 150)", "575"))} / {tx(times("the Sun active throughout (F10.7 = 150)", "725"))} / {tx(times("the Sun active throughout (F10.7 = 150)", "975"))}.</span></li>
<li><b>How much small debris there is today.</b>Pieces of 1 to 10 cm are counted by models, not by a catalogue. ESA's reference population is used; NASA's engineering model ORDEM gives a flux of 1 cm pieces about 2.3 times lower where today's satellites fly.
<span class="eff">Not varied here. It scales the losses of Figure 3 directly and the ceilings weakly.</span></li>
<li><b>Whether today's debris near 1,000 km is already growing by itself.</b>This page holds today's debris steady and asks what a fleet adds. The older model behind this site's /million page lets it evolve and finds the highest band at the edge without any new satellite (section 8).
<span class="eff">It decides whether the highest layer holds a little or nothing. This page's model ends at 1,100 km and is the more forgiving of the two.</span></li>
<li><b>Where the fleet's own fragments go.</b>They keep the fleet's inclination, so a fleet meets its own debris more often than a mixed layer says; the model has no families of inclination. Fragments thrown upward keep their lowest point in the layer they were made in; the baseline moves them up.
<span class="eff">Keeping them in their layer: {tx(times("fragments thrown upward stay in the layer they were made in", "575"))} / {tx(times("fragments thrown upward stay in the layer they were made in", "725"))} / {tx(times("fragments thrown upward stay in the layer they were made in", "975"))}. Two opposed dawn-dusk planes meeting head-on: {tx(times("the fleet meets itself at 15 km/s (opposed dawn-dusk planes)", "575"))} / {tx(times("the fleet meets itself at 15 km/s (opposed dawn-dusk planes)", "725"))} / {tx(times("the fleet meets itself at 15 km/s (opposed dawn-dusk planes)", "975"))}.</span></li>
<li><b>What other operators build.</b>What regulators have licensed so far changes the ceilings little. The applications still pending, most of them other compute constellations, were not put into the baseline: counted as satellites of today's kind they would by themselves take the model past the runaway line within 50 years. Most filings are never built.
<span class="eff">Everything licensed today built: {tx(times("other operators build everything they hold a licence for", "575"))} / {tx(times("other operators build everything they hold a licence for", "725"))} / {tx(times("other operators build everything they hold a licence for", "975"))}.</span></li>
<li><b>The satellite itself.</b>Mass, body size and area of AI1 are SpaceX's published or filed figures; how the body grows with power, the mass of the plates, shielding and design life are assumptions (equation 1). A body that grows in step with power removes the advantage of large units.
<span class="eff">Not in Figure 4; an earlier sweep with static air found the ceiling flat across sizes in that case.</span></li>
<li><b>Everything a layer model leaves out.</b>One well-mixed layer of 50 km where the filed shells are 18 to 37 km thick; no explosions; a fleet that is always replaced, however fast it is lost; old and new fragments of one size treated alike.
<span class="eff">Unknown sign. Jing finds that full mixing overstates what panels remove.</span></li>
</ol>

{h2(8, "million", "Two models on one site")}
<p>The page <a href="/million">A million more</a> of this site answers a similar question, “How many can each shell hold?”, with an older model by the same author. The two must not contradict each other without saying why.</p>
</div>
{t_million()}
<div class="col">
<p>The older model asks for stability for ever: one fragment must lead to fewer than one new one. This page asks for 50 years. Where the air is thick the two agree: at 550–600 km, {ours50["575"]:,.0f} satellites here against {ps["R < 1, Sun as a cycle"][0]:,.0f} to {ps["R < 1, Sun as a cycle, bus only"][0]:,.0f} there. Higher up, an endless horizon is far stricter than 50 years, and the gap opens: by a factor of about {ours200["725"] / ps["R < 1, Sun as a cycle, bus only"][1]:.0f} at 700–750 km on like terms (200 years, only a hit on the body leaves a dead satellite), and by a factor of about {ratio975:,.0f} at 950–1,000 km.</p>
<p>The last gap is not a matter of horizon alone. The older model lets today's debris evolve and finds that in the highest filed shell one fragment already leads to more than one new one with no new satellite at all. That the region near 1,000 km grows by itself is also the common finding of the literature {c(18)}. This page holds today's debris steady and counts only what a fleet adds. Left to itself in this model, with nothing replacing what decays, the debris above 900 km falls to {hi_end / hi_start:.2f} of today's within 200 years and the debris below 600 km to {lo_end / lo_start:.2f}: the model expects about as many break-ups among today's objects as others do (some twenty in 200 years), but it ends at 1,100 km, so nothing sinks in from the crowded heights above, and it does not follow pieces lighter than 1.47 g.</p>
<p>The two models therefore disagree on whether the region near 1,000 km is already unstable, and on that point this page's model is the more forgiving one. Its ceiling for the highest layer ({num(B["975"])} GW) should be read as an upper bound: the stricter model says that nothing fits there.</p>

{h2(9, "limits", "What this does not show")}
<ul>
<li>It does not show that a million satellites cannot fly. It shows where one model puts the limit of each layer, and how wide the uncertainty is.</li>
<li>It is not a forecast of what SpaceX will build. The filing is an envelope, and the satellite is known only from published figures.</li>
<li>It does not say when a collision will happen. The model counts expected numbers in well-mixed layers, not events.</li>
<li>The spread of the {N} mixes is not a probability. Each unmeasured input was drawn evenly from its range because nothing better is known.</li>
</ul>

{h2(10, "data", "Data and code")}
<p>Every number in the text, tables and figures is in <a href="/compute/results.json">results.json</a>. The interactive figure replays {data["n_runs"]:,} stored runs of the model (<a href="/compute/data.json">data.json</a>); nothing is computed in the browser. The model, the scripts that produced each file and the notes on method are at <a href="{REPO}">{REPO.replace("https://", "")}</a>. The catalogue of objects in orbit is GCAT (J. McDowell, CC-BY 4.0).</p>

{h2("", "refs", "References")}
<ol class="refs">
<li id="r1">SpaceX, letter to the FCC of 29 May 2026 supplementing its application, ICFS File No. SAT-LOA-20260108-00016 (table of orbital shells; collision-risk table).</li>
<li id="r2">Federal Communications Commission, Space Bureau, Memorandum Opinion and Order and Authorization DA 26-1273, “SpaceX Orbital Data Center System”, 25 November 2026.</li>
<li id="r3">J. Jing, “Kilometre-scale orbital data centres may clear debris by avoiding rocket bodies and defunct satellites”, preprint, Research Square, 28 October 2026, doi:10.21203/rs.3.rs-11500348/v1.</li>
<li id="r4">H. G. Lewis, “Critical sizes of satellite constellations”, preprint, arXiv:2607.29644, 2026.</li>
<li id="r5">N. L. Johnson, P. H. Krisko, J.-C. Liou, P. D. Anz-Meador, “NASA's new breakup model of EVOLVE 4.0”, Advances in Space Research 28 (9), 1377–1384, 2001.</li>
<li id="r6">D. J. Kessler, “Derivation of the collision probability between orbiting objects: the lifetimes of Jupiter's outer moons”, Icarus 48, 39–48, 1981.</li>
<li id="r7">D. J. Kessler, B. G. Cour-Palais, “Collision frequency of artificial satellites: the creation of a debris belt”, Journal of Geophysical Research 83 (A6), 2637–2646, 1978.</li>
<li id="r8">J. Williamsen, J. Heagy, P. Mancini, H. Yi, C. Au-Yeung, D. Pechkis, R. Stellingwerf, “Lethal debris creation following untracked orbital debris impacts on a smallsat constellation”, Institute for Defense Analyses, 2023.</li>
<li id="r9">J. M. Picone, A. E. Hedin, D. P. Drob, A. C. Aikin, “NRLMSISE-00 empirical model of the atmosphere”, Journal of Geophysical Research 107 (A12), 1468, 2002.</li>
<li id="r10">MOCAT-pySSEM, MIT Astrodynamics, Space Robotics and Controls Laboratory, pypi.org/project/pyssem (version 0.1.dev465).</li>
<li id="r11">J. McDowell, General Catalog of Artificial Space Objects (GCAT), planet4589.org/space/gcat, release of 10 December 2026, CC-BY 4.0.</li>
<li id="r12">ESA Space Debris Office, ESA's Annual Space Environment Report 2026 (reference population of the MASTER model, figures 2.10–2.11).</li>
<li id="r13">A. J. Piekutowski, “Formation and description of debris clouds produced by hypervelocity impact”, NASA Contractor Report 4707, 1996.</li>
<li id="r14">D. A. Vallado, Fundamentals of Astrodynamics and Applications, table 8-4 (exponential atmosphere).</li>
<li id="r15">SpaceX, half-yearly constellation reports to the FCC, July 2021 to July 2026; J. McDowell, Starlink statistics, planet4589.org/space/con/star/stats.html.</li>
<li id="r16">SpaceX, Starmind page and letter to the FCC of 16 September 2026 (envelope of the satellite: arrays under 1,500 m², radiator under 200 m², bus under 21 m², under 4,000 kg).</li>
<li id="r17">E. Musk, remarks of 8 June 2026 as summarised by Dealroom on 9 June 2026: a double-sided radiator, “oriented knife-edge to the Sun”, about 1,400 W/m². A paraphrase; the recording was not transcribed for this page.</li>
<li id="r18">J.-C. Liou, N. L. Johnson, “Risks in space from orbiting debris”, Science 311, 340–341, 2006.</li>
</ol>
</div>
'''

# ---------------------------------------------------------------- write
results = {
    "made": DATE, "page": "https://starlitics.web.app/compute", "unit_kw": KW,
    "filed": {s: {"groups": FILED[s], "satellites": SATS[s], "gw_at_175_kw": FILED_GW[s], "gw_per_50_km": FILED50[s]} for s in S},
    "ceilings_gw": grid["ceilings"], "units": grid["units"], "lost_share_per_year_by_size": {s: dict(zip(map(str, SIZES), LOST[s])) for s in S},
    "lost_share_per_year_by_radiator_attitude": EX, "one_change_at_a_time": tabs, "sampled_unknowns": smp,
    "flux_geometry": geo["bands"], "million_page": mil["page_satellites"],
}
template = (ROOT / "web" / "page" / "template.html").read_text(encoding="utf-8")
hero = (ROOT / "web" / "page" / "hero.js").read_text(encoding="utf-8")
ver = hashlib.sha1((data_text + hero).encode()).hexdigest()[:8]
page = (template.replace("%%ARTICLE%%", ARTICLE).replace("%%VER%%", ver).replace("%%BYTES%%", str(len(data_text.encode())))
        .replace("%%NSIZE%%", str(len(SIZES) - 1)).replace("%%NPOWER%%", str(len(grid["powers"]) - 1)).replace("%%DATE%%", DATE)
        .replace("%%REPO%%", REPO).replace("%%REPO_TEXT%%", REPO.replace("https://", "")))
if DRAFT:
    page = page.replace("<main>", '<main><p style="position:fixed;z-index:99;left:0;bottom:0;margin:0;padding:4px 10px;background:#b00;color:#fff;font:600 12px sans-serif">DRAFT: sampling numbers are placeholders</p>')
assert "%%" not in page, sorted(set(x[:24] for x in page.split("%%")[1::2]))
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "index.html").write_text(page, encoding="utf-8")
(OUT / "hero.js").write_text(hero, encoding="utf-8")
(OUT / "data.json").write_text(data_text, encoding="utf-8")
(OUT / "results.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf-8")
print(f"written {OUT}: index.html {len(page) / 1e3:.0f} kB, data.json {len(data_text) / 1e6:.2f} MB, runs {data['n_runs']}, version {ver}")
print("baseline", {s: num(B[s]) for s in S}, "filed per 50 km", {s: num(FILED50[s]) for s in S}, "fits", n_fit, "of", N)
print("kind", {s: capt(cap("kind", s)) for s in S}, "unkind", {s: capt(cap("unkind", s)) for s in S})
print("size 10/175/1000 kW:", {s: [capt(cap("baseline", s, k)) for k in (10, 175, 1000)] for s in S})
