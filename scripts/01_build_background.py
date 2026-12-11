"""Build today's LEO background population per altitude shell from GCAT.

Input  (not committed, download first; see data/external/README.md):
    data/external/gcat-currentcat.tsv   objects now in orbit, with status and orbit
    data/external/gcat-satcat.tsv       physical data (mass, span) for every object
Output (committed, CC-BY 4.0 derived table):
    data/reference/background_shells.csv

Source: GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY 4.0.

Classes
    active    payloads GCAT marks as active ('A')
    payload   payloads no longer active ('P')
    rocket    rocket bodies ('R')
    debris    debris and components ('D', 'C')

Usage:  .venv/Scripts/python scripts/01_build_background.py [min_km max_km shell_km]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "data" / "external"
OUT = ROOT / "data" / "reference" / "background_shells.csv"

lo, hi, step = (float(a) for a in (sys.argv[1:4] if len(sys.argv) >= 4 else (300, 1100, 50)))


def read(name):
    with open(EXT / name, encoding="utf-8", errors="replace") as f:
        header = f.readline().lstrip("#").rstrip("\n").split("\t")
        stamp = f.readline().strip("# \n")
    df = pd.read_csv(EXT / name, sep="\t", skiprows=2, names=header, dtype=str, na_filter=False, quoting=3)
    df.columns = [c.strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].str.strip()
    return df, stamp


cur, stamp_cur = read("gcat-currentcat.tsv")
sat, stamp_sat = read("gcat-satcat.tsv")

cur = cur[cur["ExpandedStatus"].str.startswith("In Earth orbit")].copy()
for c in ("Perigee", "Apogee", "Inc"):
    cur[c] = pd.to_numeric(cur[c], errors="coerce")
cur = cur.dropna(subset=["Perigee", "Apogee"])
cur["alt"] = (cur["Perigee"] + cur["Apogee"]) / 2
cur = cur[(cur["alt"] >= lo) & (cur["alt"] < hi)]

phys = sat[["JCAT", "Mass", "DryMass", "Span", "Diameter", "Length"]].copy()
for c in ("Mass", "DryMass", "Span", "Diameter", "Length"):
    phys[c] = pd.to_numeric(phys[c], errors="coerce")
m = cur.merge(phys, on="JCAT", how="left")
# mass in orbit: dry mass where GCAT gives it, else catalogue mass
m["kg"] = m["DryMass"].where(m["DryMass"] > 0, m["Mass"])
m["size_m"] = m[["Span", "Diameter", "Length"]].max(axis=1)

cls = {"A": "active", "P": "payload", "R": "rocket", "D": "debris", "C": "debris"}
m["cls"] = m["Active"].map(cls)
m = m.dropna(subset=["cls"])
m["starlink"] = m["Name"].str.startswith("Starlink")

edges = np.arange(lo, hi + step, step)
m["shell"] = np.digitize(m["alt"], edges) - 1

rows = []
for k in range(len(edges) - 1):
    s = m[m["shell"] == k]
    row = {"h_lo_km": edges[k], "h_hi_km": edges[k + 1]}
    for c in ("active", "payload", "rocket", "debris"):
        g = s[s["cls"] == c]
        kg = g["kg"][g["kg"] > 0]
        row[f"n_{c}"] = len(g)
        row[f"kg_median_{c}"] = round(float(kg.median()), 1) if len(kg) else np.nan
        row[f"kg_total_{c}"] = round(float(kg.sum()), 0)
        row[f"kg_known_share_{c}"] = round(len(kg) / len(g), 3) if len(g) else np.nan
    row["n_active_starlink"] = int((s["starlink"] & (s["cls"] == "active")).sum())
    row["inc_median_deg"] = round(float(s["Inc"].median()), 1) if len(s) else np.nan
    rows.append(row)

out = pd.DataFrame(rows)
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as f:
    f.write(f"# Derived from GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY 4.0.\n")
    f.write(f"# currentcat: {stamp_cur}; satcat: {stamp_sat}. Mean altitude = (perigee+apogee)/2.\n")
    out.to_csv(f, index=False)

tot = out[[c for c in out.columns if c.startswith("n_")]].sum()
print(out[["h_lo_km", "n_active", "n_active_starlink", "n_payload", "n_rocket", "n_debris",
           "kg_median_active", "kg_median_payload", "kg_median_rocket", "kg_median_debris"]].to_string(index=False))
print("totals:", dict(tot))
print("written:", OUT)
