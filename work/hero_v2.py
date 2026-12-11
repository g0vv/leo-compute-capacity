"""Hero figure, version 2: packs the stored runs into web/hero-v2.html (one file, opens from disk).

Inputs: work/hero_grid.json (stored runs), work/hero_ceilings.json (optional), GCAT's current
catalogue (inclinations of what is in orbit, CC-BY 4.0), the site's land outline (Natural Earth).
"""
import base64, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT.parent / "firebase" / "public"
DOT = 100                      # objects per dot

grid = json.loads((ROOT / "work" / (sys.argv[1] if len(sys.argv) > 1 else "hero_grid.json")).read_text())
h_edges = np.asarray(grid["h_edges"])


def inclinations():
    """Per shell: share of today's catalogued debris and dead objects in each 5 degree bin of inclination."""
    path = ROOT / "data" / "external" / "gcat-currentcat.tsv"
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
    df = df[df["Active"].isin(["D", "C", "R", "P"])]                       # everything that is not a working satellite
    alt = (df["Perigee"] + df["Apogee"]) / 2
    out = []
    for k in range(len(h_edges) - 1):
        inc = df["Inc"][(alt >= h_edges[k]) & (alt < h_edges[k + 1])].values
        hist = np.histogram(inc, bins=np.arange(0, 185, 5))[0].astype(float)
        out.append(np.round(hist / max(hist.sum(), 1), 4).tolist())
    return out, stamp


def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


runs = {}
for key, rows in grid["runs"].items():
    packed = []
    for r in rows:
        frag = np.clip(np.round(np.asarray(r["frag"]) / DOT), 0, 65535)          # [year, shell], dots
        series = np.stack([r["fleet"], r["dead"], r["killed"], r["breakups"]])   # [4, year]
        packed.append({"g": r["gw"], "u": round(r["units"]), "r": None if r["runaway_year"] is None else round(r["runaway_year"], 1),
                       "f": b64(frag, "<u2"), "s": b64(series, "<f4"),
                       "m": np.round(np.asarray(r["frag"]).sum(axis=1), 0).astype(int).tolist()})
    runs[key] = packed
today = np.asarray(next(iter(grid["runs"].values()))[0]["frag"])[0]
inc, stamp = inclinations()
ceil_path = ROOT / "work" / "hero_ceilings.json"
units = {k: {f: round(v[f], 1) for f in ("mass_kg", "array_m2", "radiator_m2", "body_m2", "mean_xs_m2", "lethal_m2")}
         for k, v in grid["units"].items()}
data = {
    "dot": DOT, "shells": grid["shells"], "sizes": grid["sizes"], "powers": grid["powers"], "years": grid["years"],
    "h_edges": grid["h_edges"], "presets": grid["presets"], "runs": runs, "units": units,
    "today": np.round(today).astype(int).tolist(), "inc": inc, "gcat": stamp,
    "ceilings": json.loads(ceil_path.read_text()) if ceil_path.exists() else {},
    # SpaceX letter to the FCC, 29 May 2026: [lowest km, highest km, inclination, planes, satellites]
    "filed": {"575": [[550, 568, [26, 32], 30, 99900], [565, 585, [97.7, 97.7], 2, 99980]],
              "725": [[686, 718, [30, 30], 30, 249750], [707, 744, [97.2, 97.2], 2, 244860]],
              "975": [[946, 978, [30, 30], 30, 249750], [967, 1002, [99.4, 99.4], 2, 253880]]},
    "starlink": {"array_m2": 104.96, "body_m2": 11.07},
}
land = json.loads((SITE / "land.json").read_text())["d"]
html = (ROOT / "work" / "hero_v2_template.html").read_text(encoding="utf-8")
html = html.replace("__DATA__", json.dumps(data, separators=(",", ":"))).replace("__LAND__", land)
out = ROOT / "web" / "hero-v2.html"
out.write_text(html, encoding="utf-8")
print("written", out, round(out.stat().st_size / 1e6, 2), "MB; runs", sum(len(v) for v in runs.values()))
