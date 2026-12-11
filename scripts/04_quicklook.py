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
    "bus_100kg": "Each satellite also carries 100 kg of fixed equipment",
    "bus_300kg": "Each satellite also carries 300 kg of fixed equipment",
    "radiator_survives": "Radiator survives hits by small debris",
    "radiator_edge_on": "Radiator flown edge-on to the debris",
    "body_grows_with_power": "Body grows in step with power (no economy of size)",
    "life_3yr": "Satellites replaced every 3 years",
    "life_8yr": "Satellites replaced every 8 years",
    "plates_shatter": "Panels break small debris into dust",
    "plates_clean_holes": "Small debris passes through panels and makes nothing new",
    "plates_stop_impactor": "Panels stop debris like a solid wall (upper bound)",
    "catalogue_50": "Only half of the 10 cm debris is tracked and can be avoided",
    "catalogue_95": "Nearly all of the 10 cm debris is tracked and can be avoided",
    "shell_725km": "Same fleet higher up, at 700-750 km",
    "shell_975km": "Same fleet higher up, at 950-1,000 km",
}
payload = {"gw": data["gw"], "sizes": data["sizes_kw"],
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
<p class="caveat">First run of the model, 11 December 2026. The inputs marked as assumed in the repository are not SpaceX
figures. The ceilings (third chart and the table) disagree with the one published fleet study; see the note under the
table. Read the shapes, not the decimals.</p>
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
satellite replaced. What tips a shell in this model is the fleet's own dead satellites: one disabled by small debris can
no longer dodge, keeps its large panels, and is counted as breaking up whenever a satellite body crosses a panel at
10 km/s. Higher up a dead satellite stays for years instead of months, so the ceiling falls steeply with height.</p>
<p class="caveat">This is the least certain part. Jing (2026) studies 88,000 satellites between 600 and 850 km, about
4 GW per shell, and finds 1.4 to 1.9 times today's dangerous debris after 15 years. At that density this model runs away
within 4 to 7 years. The two are not reconciled, so these ceilings may be far too low.</p>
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
