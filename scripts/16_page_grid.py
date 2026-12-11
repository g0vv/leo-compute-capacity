"""The stored runs behind the page's interactive figure, and the ceiling of each combination.

3 filed bands x 3 sets of assumptions x 8 satellite sizes x 17 powers, 50 years each, with the Sun as an
11-year cycle and the fleet on the orbits SpaceX has filed (src/leocc/page.py).
Writes results/page_grid.json (about 4 MB).  Usage: .venv/Scripts/python scripts/16_page_grid.py [workers]
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import json, sys, time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import page
from leocc.scenario import H_EDGES, run_case

SIZES = [10, 25, 50, 100, 175, 250, 500, 1000]
POWERS = [0.1, 0.2, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 25, 35, 50, 75, 100, 150]
YEARS = list(range(0, 51, 2))


def job(args):
    shell, preset, kw = args
    design, extra = page.PRESETS[preset]
    kwargs = dict(page.settings(shell), **extra)
    cache, rows = {}, []
    go = lambda gw: run_case(unit_kw=kw, total_gw=gw, design=design, model_cache=cache, **kwargs)
    for gw in POWERS:
        r = go(gw)
        t = np.asarray(r["t"])
        at = lambda s: np.interp(YEARS, t, np.asarray(s, dtype=float))      # holds the last value after a run stops
        frag = np.asarray(r["fragments_by_shell"])
        killed = np.asarray(r["killed_per_year_small_debris"]) + np.asarray(r["killed_per_year_tracked_objects"])
        rate = np.asarray(r["fleet_body_breakups_per_year"])
        broken = np.concatenate([[0.0], np.cumsum(0.5 * (rate[1:] + rate[:-1]) * np.diff(t))])
        sel = (t >= 20) & (t <= 30)
        rows.append({
            "gw": gw, "units": r["n_units"], "runaway_year": r["runaway_year"],
            "frag": np.round(np.stack([at(frag[:, s]) for s in range(frag.shape[1])], axis=1)).astype(int).tolist(),
            "fleet": np.round(at(r["fleet"])).astype(int).tolist(),
            "dead": np.round(at(r["fleet_dead_in_orbit"]), 1).tolist(),
            "killed": np.round(at(killed), 2).tolist(),
            "breakups": np.round(at(broken), 2).tolist(),
            # mean of years 20-30, for runs that hold: share of the fleet lost to debris per year
            "killed_share": (float(np.mean(killed[sel]) / r["n_units"]) if r["runaway_year"] is None else None),
        })
    ok = [x["gw"] for x in rows if x["runaway_year"] is None]
    bad = [x["gw"] for x in rows if x["runaway_year"] is not None]
    lo = max([g for g in ok if not bad or g < min(bad)], default=None)
    cap, how = page.ceiling(lambda gw: go(gw)["runaway_year"] is None, lo, min(bad) if bad else None, steps=6)
    return shell, preset, kw, rows, design.unit(kw), cap, how


def main():
    import multiprocessing as mp
    jobs = [(s, p, k) for s in page.SHELLS for p in page.PRESETS for k in SIZES]
    out = {"shells": page.SHELLS, "sizes": SIZES, "powers": POWERS, "years": YEARS, "h_edges": H_EDGES.tolist(),
           "presets": list(page.PRESETS), "atmosphere": page.ATMOSPHERE, "runs": {}, "units": {}, "ceilings": {}}
    t0 = time.time()
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool:
        for n, (shell, preset, kw, rows, unit, cap, how) in enumerate(pool.imap_unordered(job, jobs)):
            key = f"{int(shell)}|{preset}|{kw}"
            out["runs"][key] = rows
            out["units"][f"{preset}|{kw}"] = unit
            out["ceilings"][key] = {"gw": round(cap, 3), "how": how}
            print(f"{n + 1}/{len(jobs)} {key}: ceiling {cap:.2f} GW ({how}) [{time.time() - t0:.0f} s]", flush=True)
    (ROOT / "results" / "page_grid.json").write_text(json.dumps(out, separators=(",", ":")))
    print("written", flush=True)


if __name__ == "__main__":
    main()
