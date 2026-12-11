"""How a satellite of the fleet meets what is in orbit: density, speed and direction, from the catalogue.

The shell model takes every pair of objects as well mixed and meeting at 10 km/s. A satellite at 30 deg
never leaves the tropics, one on a sun-synchronous orbit crosses the poles where every steep orbit
converges, and what they meet has its own spread of inclinations. For each 50 km shell and for the
two inclinations SpaceX has filed, this script computes from GCAT (objects now in orbit: perigee,
apogee, inclination; nodes and perigees taken as spread evenly):

  density   what the satellite meets, as a multiple of the same objects mixed evenly through the shell
            (time spent at each latitude by both; Kessler 1981, Icarus 48, 39)
  speed     mean relative speed, and the mean over impacts (weighted by speed)
  plates    share of a plate's one-sided area exposed to the flux when it faces the direction of flight,
            faces sideways (the Sun, in a dawn-dusk orbit) or lies flat; a tumbling plate has 0.5

Objects of 1 to 10 cm are in no public catalogue; they are taken to follow the tracked fragments.
Method as in the earlier node script on CelesTrak's catalogue (raport/skrypty/kierunki.mjs), rewritten
here on GCAT. Writes results/flux_geometry.json.

Usage: .venv/Scripts/python scripts/13_flux_geometry.py     (needs data/external/gcat-currentcat.tsv)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MU, RE, DEG = 398600.4418, 6378.137, np.pi / 180
NZ, KE = 360, 48                       # latitude bands of equal area; samples round each orbit
EDGES = np.arange(300.0, 1100.0 + 1, 50.0)
FILED = {575.0: (29.0, 97.7), 725.0: (30.0, 97.2), 975.0: (30.0, 99.4)}     # deg: SpaceX's two groups per band
V_MODEL = 10.0


def catalogue():
    path = ROOT / "data" / "external" / "gcat-currentcat.tsv"
    with open(path, encoding="utf-8", errors="replace") as f:
        header = [c.strip() for c in f.readline().lstrip("#").rstrip("\n").split("\t")]
        stamp = f.readline().strip("# \n")
    df = pd.read_csv(path, sep="\t", skiprows=2, names=header, dtype=str, na_filter=False, quoting=3)
    for c in df.columns:
        df[c] = df[c].str.strip()
    df = df[df["ExpandedStatus"].str.startswith("In Earth orbit")].copy()
    for c in ("Perigee", "Apogee", "Inc"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["Perigee", "Apogee", "Inc"])
    df["cls"] = df["Active"].map({"A": "active", "P": "intact", "R": "intact", "D": "debris", "C": "debris"})
    df = df.dropna(subset=["cls"])
    df["starlink"] = df["Name"].str.startswith("Starlink")
    return df, stamp


def lat_share(inc_rad):
    """Share of time a circular orbit spends in each of NZ bands of equal area (uniform in sin latitude)."""
    s = abs(np.sin(inc_rad))
    z = np.clip(np.linspace(-1.0, 1.0, NZ + 1) / s, -1.0, 1.0)
    return np.diff(np.arcsin(z)) / np.pi


ZMID = -1.0 + 2.0 * (np.arange(NZ) + 0.5) / NZ
CPHI = np.sqrt(1.0 - ZMID ** 2)


def heading(inc_rad):
    """Northbound azimuth from north in each band (nan where the orbit does not reach)."""
    x = np.cos(inc_rad) / CPHI
    return np.where(np.abs(x) <= 1.0, np.arcsin(np.clip(x, -1, 1)), np.nan)


def meet(objs, lo, hi, inc_sat_deg):
    """One satellite on a circular orbit in the shell against the objects (perigee, apogee, inclination)."""
    r0 = RE + 0.5 * (lo + hi)
    vs = np.sqrt(MU / r0)
    i_s = inc_sat_deg * DEG
    f_s, a_s = lat_share(i_s), heading(i_s)
    E = 2 * np.pi * (np.arange(KE) + 0.5) / KE
    tot = dict(T=0.0, W0=0.0, W1=0.0, W2=0.0, ram=0.0, side=0.0, up=0.0, n=0)
    for rp, ra, inc in objs:
        a, e = 0.5 * (rp + ra), (ra - rp) / (ra + rp)
        r = a * (1 - e * np.cos(E))
        inside = (r >= RE + lo) & (r < RE + hi)
        if not inside.any():
            continue
        w_t = (1 - e * np.cos(E))[inside] / KE                    # time share of each sample
        g = np.arctan2(e * np.sin(E), np.sqrt(1 - e * e))[inside]  # flight-path angle
        v = np.sqrt(MU * (2 / r[inside] - 1 / a))
        vd, vu = v * np.cos(g), v * np.sin(g)                      # horizontal and vertical speed [sample]
        f_d, a_d = lat_share(inc * DEG), heading(inc * DEG)
        p = f_s * f_d * NZ                                         # density met, relative to even mixing [band]
        ok = (p > 0) & np.isfinite(a_s) & np.isfinite(a_d)
        if not ok.any():
            tot["T"] += w_t.sum(); tot["n"] += 1
            continue
        pk, As, Ad = p[ok], a_s[ok], a_d[ok]
        for hs in (As, np.pi - As):
            ex, nx = np.sin(hs), np.cos(hs)                        # unit vector along the satellite's track [band]
            for hd in (Ad, np.pi - Ad):
                re = vd[None, :] * np.sin(hd)[:, None] - vs * ex[:, None]          # [band, sample]
                rn = vd[None, :] * np.cos(hd)[:, None] - vs * nx[:, None]
                vr = np.sqrt(re ** 2 + rn ** 2 + vu[None, :] ** 2)
                w = pk[:, None] * w_t[None, :] / 4.0
                dx = np.abs(re * ex[:, None] + rn * nx[:, None])                   # along the track (times vr)
                dy = np.abs(-re * nx[:, None] + rn * ex[:, None])                  # across the track
                tot["W0"] += w.sum(); tot["W1"] += (w * vr).sum(); tot["W2"] += (w * vr ** 2).sum()
                tot["ram"] += (w * dx).sum(); tot["side"] += (w * dy).sum()
                tot["up"] += (w * np.abs(vu)[None, :]).sum()
        tot["T"] += w_t.sum(); tot["n"] += 1
    if tot["W1"] <= 0:
        return None
    density = tot["W0"] / tot["T"]
    v_mean, v_hit = tot["W1"] / tot["W0"], tot["W2"] / tot["W1"]
    return {"objects": tot["n"], "density": density, "speed_mean_kms": v_mean, "speed_of_impacts_kms": v_hit,
            "rate_against_model": density * v_mean / V_MODEL,
            "plate_facing_flight": tot["ram"] / tot["W1"], "plate_facing_sideways": tot["side"] / tot["W1"],
            "plate_lying_flat": tot["up"] / tot["W1"]}


def main():
    df, stamp = catalogue()
    sets = {"tracked fragments": df[df["cls"] == "debris"],
            "dead payloads and rocket bodies": df[df["cls"] == "intact"],
            "active satellites of others": df[(df["cls"] == "active") & ~df["starlink"]],
            "Starlink": df[(df["cls"] == "active") & df["starlink"]]}
    arr = {k: np.column_stack([RE + d["Perigee"].values, RE + d["Apogee"].values, d["Inc"].values]) for k, d in sets.items()}
    out = {"source": "GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY 4.0; currentcat " + stamp,
           "note": "density: multiple of even mixing; plates: share of one-sided area exposed, tumbling = 0.5",
           "model_speed_kms": V_MODEL, "h_edges_km": EDGES.tolist(), "bands": {}, "by_shell": {}}
    # the three filed bands, every population
    for mid, incs in FILED.items():
        lo, hi = mid - 25, mid + 25
        for label, inc in zip(("30 deg group", "sun-synchronous group"), incs):
            for name, a in arr.items():
                r = meet(a, lo, hi, inc)
                if r:
                    out["bands"].setdefault(f"{int(lo)}-{int(hi)} km", {}).setdefault(f"{label} ({inc} deg)", {})[name] = r
                    print(f"{int(lo)}-{int(hi)} km  {label:22s} {inc:5.1f} deg | {name:32s} {r['objects']:5d} obj | density x{r['density']:.2f} "
                          f"| speed {r['speed_mean_kms']:5.2f} mean, {r['speed_of_impacts_kms']:5.2f} of impacts | rate x{r['rate_against_model']:.2f} "
                          f"| plate: flight {r['plate_facing_flight']:.3f} sideways {r['plate_facing_sideways']:.3f} flat {r['plate_lying_flat']:.3f}", flush=True)
    # tracked fragments in every shell, for a satellite (working or dead and sinking) of either group
    for label, inc in (("30 deg", 30.0), ("sun-synchronous", 98.0)):
        rows = [meet(arr["tracked fragments"], EDGES[k], EDGES[k + 1], inc) for k in range(len(EDGES) - 1)]
        out["by_shell"][label] = {"inclination_deg": inc, "density": [r["density"] for r in rows],
                                  "speed_mean_kms": [r["speed_mean_kms"] for r in rows],
                                  "speed_of_impacts_kms": [r["speed_of_impacts_kms"] for r in rows]}
        print(label, "density by shell:", " ".join(f"{r['density']:.2f}" for r in rows))
        print(label, "speed of impacts:", " ".join(f"{r['speed_of_impacts_kms']:.1f}" for r in rows), flush=True)
    (ROOT / "results" / "flux_geometry.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
