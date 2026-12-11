"""Quick look at the unit-size sweep: one self-contained page, web/quicklook.html.

Reads results/unit_size_sweep.json (scripts/03_unit_size_sweep.py). Every mark is placed from
those numbers; nothing is drawn by hand.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "results" / "unit_size_sweep.json").read_text())

LABELS = {
    "base": "Baseline assumptions",
    "strip_none": "A satellite or rocket body flies through a panel and loses nothing (baseline: 6% of its mass)",
    "strip_10pct": "... and loses 59% of its mass to fragments",
    "strip_all": "... and breaks up completely",
    "strip_10pct_alone": "... loses 59%, and only the lost part is slowed",
    "no_slowing": "Panels do not slow what flies through them (the first run's rule)",
    "bus_hit_keeps_control": "A satellite hit on its body can still be steered down",
    "radiator_survives": "Radiator survives hits by small debris",
    "radiator_uncontrolled": "A hit on the radiator leaves the satellite out of control",
    "radiator_edge_on": "Radiator edge-on to the Sun and lying flat (edge-on to the debris too)",
    "radiator_face_on": "Radiator edge-on to the Sun and standing across the direction of flight",
    "bus_100kg": "Each satellite also carries 100 kg of fixed equipment",
    "bus_300kg": "Each satellite also carries 300 kg of fixed equipment",
    "body_grows_with_power": "Body grows in step with power (no economy of size)",
    "life_3yr": "Satellites replaced every 3 years",
    "life_8yr": "Satellites replaced every 8 years",
    "catalogue_50": "Only half of the fragments under 10 kg are tracked and can be avoided",
    "catalogue_95": "Nearly all fragments under 10 kg are tracked and can be avoided",
    "heavy_catalogued": "Every fragment over 1 kg is tracked and can be avoided",
    "speed_13_6": "Objects meet at 13.6 km/s instead of 10",
    "fleet_one_plane": "The fleet shares one orbit plane (its satellites meet at 0.7 km/s)",
    "yield_3_5": "Break-ups make 3.5 times as many fragments",
    "sources_none": "Nothing replaces today's debris as it decays",
    "shell_675km": "Same fleet higher up, at 650-700 km",
    "shell_725km": "Same fleet higher up, at 700-750 km",
    "shell_825km": "Same fleet higher up, at 800-850 km",
    "shell_975km": "Same fleet higher up, at 950-1,000 km",
}
def load(name):
    path = ROOT / "results" / name
    return json.loads(path.read_text()) if path.exists() else None


def checks():
    """Rows of the table of checks: what, published or seen, this model."""
    rows = []
    jing = load("benchmark_jing.json")
    if jing:
        mine = [r for r in jing["rows"] if r["case"].startswith("as Jing") and r["case"].endswith("95%")]
        rows.append(["Jing (2026): satellite bodies broken up in 15 years in a fleet of 88,000, at 550 / 650 / 850 / 1,000 km",
                     " / ".join(f"{r['jing_breakups']:g}" for r in mine),
                     " / ".join(f"{r['breakups_per_88000']:.1f}" for r in mine) + " (with his assumptions)"])
    lewis = load("benchmark_lewis.json")
    if lewis:
        own = [r for r in lewis["rows"] if r["bin_km"] == 50.0 and r["v_kms"] == 10.0]
        his = [r for r in lewis["rows"] if r["bin_km"] == 10.0 and r["v_kms"] == 7.5]
        rows.append(["Lewis (2026): number of satellites at which a constellation alone at 700 km starts a runaway, "
                     "Starlink-like / Kuiper-like",
                     " / ".join(f"{r['lewis']:,}" for r in own),
                     " / ".join(f"{r['critical_number']:,.0f}" for r in own) + "; with his settings "
                     + " / ".join(f"{r['critical_number']:,.0f}" for r in his)])
    star = load("check_starlink_losses.json")
    if star:
        bus = star["rows"][1]
        rows.append([f"Starlinks lost to debris in 2025-2026 ({star['satellite_years']:,.0f} satellite-years)",
                     f"{star['attributed_to_debris']} seen",
                     f"{bus['expected_in_the_observed_years']:.1f} expected (chance of seeing none: "
                     f"{100 * bus['chance_of_seeing_none']:.0f}%)"])
    return rows


def plan():
    """Rows of the table of filed power against ceilings."""
    d = load("plan_against_ceiling.json")
    if not d:
        return []
    num = lambda v: f"{v:,.0f}" if v >= 100 else (f"{v:.1f}" if v >= 1 else f"{v:.2f}")
    return [[r["band"], f"{r['satellites']:,}", num(r["planned_gw"])] +
            [num(r["ceiling_gw"][k]["gw"]) for k in ("baseline", "favourable", "adverse")] for r in d["rows"]]


payload = {"gw": data["gw"], "sizes": data["sizes_kw"], "checks": checks(), "plan": plan(),
           "families": [{"key": k, "label": LABELS.get(k, k), "rows": v["rows"]} for k, v in data["families"].items()]}

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quick look: size of a compute satellite against the orbit</title>
<style>
.viz-root { color-scheme: light; --surface-1:#ffffff; --plane:#f9f9f9; --text-primary:#191919; --text-secondary:#666666;
  --grid:#e7e7e7; --axis:#c2c2c2; --series-1:#257de0; --ring:rgba(11,11,11,0.10);
  --seq-1:#84b9f3; --seq-2:#519ced; --seq-3:#257de0; --seq-4:#1b64be; --seq-5:#0e3d7e; --ink-1:#191919; --ink-2:#191919; --ink-3:#ffffff; --ink-4:#ffffff; --ink-5:#ffffff; }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) .viz-root { color-scheme: dark;
  --surface-1:#191919; --plane:#0b0b0b; --text-primary:#efefef; --text-secondary:#9c9c9c; --grid:#303030; --axis:#474747;
  --series-1:#338ced; --ring:rgba(255,255,255,0.10);
  --seq-1:#1757ac; --seq-2:#2370cd; --seq-3:#338ced; --seq-4:#6aabf1; --seq-5:#b6d5f8; --ink-1:#ffffff; --ink-2:#ffffff; --ink-3:#0b0b0b; --ink-4:#0b0b0b; --ink-5:#0b0b0b; } }
:root[data-theme="dark"] .viz-root { color-scheme: dark; --surface-1:#191919; --plane:#0b0b0b; --text-primary:#efefef;
  --text-secondary:#9c9c9c; --grid:#303030; --axis:#474747; --series-1:#338ced; --ring:rgba(255,255,255,0.10);
  --seq-1:#1757ac; --seq-2:#2370cd; --seq-3:#338ced; --seq-4:#6aabf1; --seq-5:#b6d5f8; --ink-1:#ffffff; --ink-2:#ffffff; --ink-3:#0b0b0b; --ink-4:#0b0b0b; --ink-5:#0b0b0b; }
body { margin:0; }
.viz-root { background:var(--plane); color:var(--text-primary); font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;
  padding:20px 16px 40px; min-height:100vh; box-sizing:border-box; }
.wrap { max-width:1080px; margin:0 auto; }
h1 { font-size:20px; margin:0 0 6px; font-weight:600; }
h2 { font-size:15px; margin:28px 0 4px; font-weight:600; }
p { margin:4px 0; color:var(--text-secondary); max-width:76ch; }
.caveat { border-left:3px solid var(--axis); padding:2px 0 2px 10px; margin:10px 0 0; }
.panels { display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:12px; margin-top:12px; }
.card { background:var(--surface-1); border:1px solid var(--ring); border-radius:8px; padding:12px 12px 8px; position:relative; }
.card h3 { font-size:13px; margin:0; font-weight:600; }
.card .sub { font-size:12px; color:var(--text-secondary); margin:2px 0 4px; }
svg { display:block; width:100%; height:auto; overflow:visible; }
svg text { fill:var(--text-secondary); font-size:11px; font-variant-numeric:tabular-nums; }
svg .lab { fill:var(--text-primary); font-size:11px; }
.hit { fill:transparent; cursor:default; outline:none; }
.tip { position:absolute; pointer-events:none; background:var(--surface-1); color:var(--text-primary); border:1px solid var(--ring);
  box-shadow:0 2px 8px rgba(0,0,0,.15); border-radius:6px; padding:6px 8px; font-size:12px; white-space:nowrap; display:none; z-index:2; }
table { border-collapse:separate; border-spacing:2px; width:100%; font-size:12px; font-variant-numeric:tabular-nums; }
#heat { table-layout:fixed; min-width:760px; } #heat th.row { width:38%; }
th { font-weight:500; color:var(--text-secondary); text-align:right; padding:4px 6px; }
th.row { text-align:left; font-weight:400; color:var(--text-primary); min-width:220px; }
td { text-align:right; padding:6px 6px; border-radius:3px; }
td.best { font-weight:700; }
th.l, td.l { text-align:left; vertical-align:top; } #checks th.row { width:46%; vertical-align:top; }
#plan th.row { width:18%; min-width:110px; }
.scroll { overflow-x:auto; }
.key { display:flex; align-items:center; gap:6px; font-size:12px; color:var(--text-secondary); margin:8px 0 2px; flex-wrap:wrap; }
.key i { width:22px; height:12px; border-radius:2px; display:inline-block; }
details { margin-top:10px; } summary { cursor:pointer; color:var(--text-secondary); font-size:12px; }
</style>
</head>
<body>
<div class="viz-root"><div class="wrap">
<h1>The same computing power, built from satellites of different size</h1>
<p id="lede"></p>
<p class="caveat">Second run of the model, 11 December 2026, after it was corrected and checked against two published
models and the Starlink losses of 2025-2026 (last table). The inputs marked as assumed in the repository are not SpaceX
figures, and three of them have never been measured by anyone. Read the shapes, not the decimals.</p>
<div class="panels" id="panels"></div>
<h2>Most power one 50 km shell can hold before debris runs away, in gigawatts</h2>
<p>Each row changes one assumption. The more a cell stands out from the page, the closer that satellite size is to the
best in its row; the best is in bold. A row that looks the same all the way across says the size hardly matters under that
assumption.</p>
<div class="key"><span>share of the row's best:</span><i style="background:var(--seq-1)"></i>under 50%
  <i style="background:var(--seq-2)"></i>50-70%<i style="background:var(--seq-3)"></i>70-85%
  <i style="background:var(--seq-4)"></i>85-95%<i style="background:var(--seq-5)"></i>95-100%</div>
<div class="card scroll"><table id="heat"></table></div>
<p class="caveat">"Runs away" means the number of fragments passes 30 times today's within 50 years, with every lost
satellite replaced and today's debris held steady. Near the ceiling at 550-600 km about half of the lasting debris comes
from satellite bodies broken up by fragments of 2 to 10 kg that are not in the catalogue, which is why fewer, larger
satellites hold more. Higher up the fleet's own dead satellites add to it: they stay for decades instead of a year or two.
The steps between neighbouring sizes (175 and 250 kW) come from sorting fragments into twelve classes by mass.</p>
<h2>What SpaceX has filed, against these ceilings</h2>
<p>Satellites per altitude band from SpaceX's letter to the FCC of 29 May 2026, counted at 175 kW each. The last two
columns set every unmeasured input to its kind end, then to its unkind end, all at once. They are bounds, not forecasts.
The FCC has accepted the debris plan for the lowest band only.</p>
<div class="card scroll"><table id="plan"></table></div>
<h2>How the model was checked</h2>
<p>Two published models and one set of events. The two models were built independently of this one, so agreement
within a factor of two or so checks the machinery. It does not check the inputs nobody has measured.</p>
<div class="card scroll"><table id="checks"></table></div>
<details><summary>Table of the three charts</summary><div class="card scroll"><table id="tv"></table></div></details>
</div></div>
<script>
const DATA = __DATA__;
const base = DATA.families.find(f => f.key === "base") || DATA.families[0];
document.getElementById("lede").textContent =
  `${DATA.gw} GW of compute held for 50 years in the 550-600 km shell, on top of today's satellites and debris. ` +
  `One satellite of 175 kW is the size of SpaceX's AI1. Across the charts the power stays the same; only the number ` +
  `and size of the satellites change (from ${Math.round(base.rows[0].units).toLocaleString("en")} of ${base.rows[0].unit_kw} kW ` +
  `to ${Math.round(base.rows[base.rows.length-1].units).toLocaleString("en")} of ${base.rows[base.rows.length-1].unit_kw} kW).`;

const fmt = (v, d) => v == null ? "runaway" : v.toLocaleString("en", {maximumFractionDigits: d, minimumFractionDigits: d});
const PANELS = [
  {title: "Computing power knocked out by debris", sub: "megawatts lost per year, out of " + (DATA.gw*1000).toLocaleString("en"),
   get: r => r.killed_mw_per_year, d: 1, unit: " MW per year"},
  {title: "Fleet satellites shattered in collisions", sub: "break-ups per 100 years",
   get: r => r.body_breakups_per_year == null ? null : r.body_breakups_per_year * 100, d: 1, unit: " per 100 years"},
  {title: "Most power the shell can hold", sub: "gigawatts before debris runs away",
   get: r => r.ceiling_gw, d: 1, unit: " GW"},
];
const NS = "http://www.w3.org/2000/svg";
const el = (n, a, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; return e; };
function niceStep(v) { const p = Math.pow(10, Math.floor(Math.log10(v / 4))); for (const m of [1, 2, 2.5, 5, 10]) if (m * p * 4 >= v) return m * p; return 10 * p; }

function panel(host, P) {
  const card = document.createElement("div"); card.className = "card";
  card.innerHTML = `<h3>${P.title}</h3><div class="sub">${P.sub}</div>`;
  const tip = document.createElement("div"); tip.className = "tip"; card.appendChild(tip);
  const W = 300, H = 190, L = 34, R = 14, T = 12, B = 34;
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": P.title + ", " + P.sub});
  const pts = base.rows.map(r => ({kw: r.unit_kw, v: P.get(r), n: r.units})).filter(p => p.v != null);
  const top = Math.max(...pts.map(p => p.v)), step = niceStep(top), nt = Math.ceil(top / step - 1e-9), ymax = nt * step;
  const x = kw => L + (Math.log10(kw) - 1) / 2 * (W - L - R), y = v => T + (1 - v / ymax) * (H - T - B);
  for (let i = 0; i <= nt; i++) { const v = step * i;
    svg.appendChild(el("line", {x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: i ? "var(--grid)" : "var(--axis)", "stroke-width": 1}));
    svg.appendChild(el("text", {x: L - 6, y: y(v) + 4, "text-anchor": "end"}, fmt(v, step < 1 ? 1 : 0))); }
  for (const kw of [10, 100, 1000]) svg.appendChild(el("text", {x: x(kw), y: H - B + 15, "text-anchor": "middle"}, kw.toLocaleString("en")));
  svg.appendChild(el("text", {x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle"}, "power of one satellite, kW"));
  svg.appendChild(el("polyline", {points: pts.map(p => x(p.kw) + "," + y(p.v)).join(" "), fill: "none", stroke: "var(--series-1)",
    "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round"}));
  for (const p of pts) {
    svg.appendChild(el("circle", {cx: x(p.kw), cy: y(p.v), r: 4, fill: "var(--series-1)", stroke: "var(--surface-1)", "stroke-width": 2}));
    if (p.kw === 175) { const i = pts.indexOf(p), rising = i > 0 && pts[i - 1].v < p.v;   // keep the label off the line
      svg.appendChild(el("text", {x: x(p.kw) + (rising ? -7 : 7), y: y(p.v) - 9, "text-anchor": rising ? "end" : "start", class: "lab"},
        "AI1: " + fmt(p.v, P.d))); }
    const hit = el("circle", {cx: x(p.kw), cy: y(p.v), r: 13, class: "hit", tabindex: 0,
      "aria-label": `${p.kw} kW satellites: ${fmt(p.v, P.d)}${P.unit}`});
    const show = () => { tip.innerHTML = `<b>${p.kw} kW</b> x ${Math.round(p.n).toLocaleString("en")} satellites<br>${fmt(p.v, P.d)}${P.unit}`;
      tip.style.display = "block"; const b = svg.getBoundingClientRect(), c = card.getBoundingClientRect(), s = b.width / W;
      let lx = b.left - c.left + x(p.kw) * s + 10; if (lx + tip.offsetWidth > c.width - 4) lx -= tip.offsetWidth + 20;
      tip.style.left = lx + "px"; tip.style.top = (b.top - c.top + y(p.v) * s - 40) + "px"; };
    const hide = () => { tip.style.display = "none"; };
    hit.addEventListener("mouseenter", show); hit.addEventListener("mouseleave", hide);
    hit.addEventListener("focus", show); hit.addEventListener("blur", hide);
    svg.appendChild(hit);
  }
  card.appendChild(svg); host.appendChild(card);
}
PANELS.forEach(P => panel(document.getElementById("panels"), P));

// heat table: ceiling by assumption and size
const heat = document.getElementById("heat");
let h = "<tr><th class='row'>one satellite, kW</th>" + DATA.sizes.map(s => `<th>${s.toLocaleString("en")}</th>`).join("") + "</tr>";
for (const f of DATA.families) {
  const vals = f.rows.map(r => r.ceiling_gw), best = Math.max(...vals);
  h += `<tr><th class='row'>${f.label}</th>` + f.rows.map(r => { const q = r.ceiling_gw / best;
    const k = q >= 0.95 ? 5 : q >= 0.85 ? 4 : q >= 0.7 ? 3 : q >= 0.5 ? 2 : 1;
    const txt = r.ceiling_bracketed ? fmt(r.ceiling_gw, r.ceiling_gw < 1 ? 2 : 1) : (r.ceiling_gw >= 400 ? "over 400" : "< 0.05");
    return `<td class="${r.ceiling_gw === best ? "best" : ""}" style="background:var(--seq-${k});color:var(--ink-${k})">${txt}</td>`; }).join("") + "</tr>";
}
heat.innerHTML = h;
document.getElementById("checks").innerHTML = "<tr><th class='row'>check</th><th class='l'>published or seen</th><th class='l'>this model</th></tr>" +
  DATA.checks.map(c => `<tr><th class='row'>${c[0]}</th><td class='l'>${c[1]}</td><td class='l'>${c[2]}</td></tr>`).join("");
document.getElementById("plan").innerHTML = "<tr><th class='row'>altitude band</th><th>satellites filed</th><th>power filed, GW</th>" +
  "<th>ceiling, baseline, GW</th><th>ceiling, every unknown kind</th><th>ceiling, every unknown unkind</th></tr>" +
  DATA.plan.map(r => `<tr><th class='row'>${r[0]}</th>` + r.slice(1).map(v => `<td>${v}</td>`).join("") + "</tr>").join("");
const tv = document.getElementById("tv");
tv.innerHTML = "<tr><th class='row'>one satellite, kW</th><th>satellites</th>" + PANELS.map(P => `<th>${P.title}, ${P.sub}</th>`).join("") + "</tr>" +
  base.rows.map(r => `<tr><th class='row'>${r.unit_kw}</th><td>${Math.round(r.units).toLocaleString("en")}</td>` +
    PANELS.map(P => `<td>${fmt(P.get(r), 2)}</td>`).join("") + "</tr>").join("");
</script>
</body>
</html>
"""

out = ROOT / "web" / "quicklook.html"
out.parent.mkdir(exist_ok=True)
out.write_text(PAGE.replace("__DATA__", json.dumps(payload)), encoding="utf-8")
print("written", out)
