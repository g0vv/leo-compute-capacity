"""Recompute only the runs that ran away, so that each keeps the state at the moment it passed the line."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hg", ROOT / "work" / "hero_grid.py")
hg = importlib.util.module_from_spec(spec); spec.loader.exec_module(hg)
from leocc.scenario import run_case


def job(args):
    key, gws = args
    shell, preset, kw = key.split("|")
    design, extra = hg.PRESETS[preset]
    cache, rows = {}, {}
    for gw in gws:
        r = run_case(unit_kw=float(kw), total_gw=gw, shell_km=float(shell), design=design, model_cache=cache, **extra)
        t = np.asarray(r["t"])
        at = lambda s: np.interp(hg.YEARS, t, np.asarray(s, dtype=float))
        frag = np.asarray(r["fragments_by_shell"])
        killed = np.asarray(r["killed_per_year_small_debris"]) + np.asarray(r["killed_per_year_tracked_objects"])
        # break-ups so far: the yearly rate summed over the time actually run
        brk = np.concatenate([[0.0], np.cumsum(0.5 * (np.asarray(r["fleet_body_breakups_per_year"])[1:] + np.asarray(r["fleet_body_breakups_per_year"])[:-1]) * np.diff(t))])
        rows[gw] = {
            "gw": gw, "units": r["n_units"], "runaway_year": r["runaway_year"],
            "frag": np.round(np.stack([at(frag[:, s]) for s in range(frag.shape[1])], axis=1)).astype(int).tolist(),
            "fleet": np.round(at(r["fleet"])).astype(int).tolist(),
            "dead": np.round(at(r["fleet_dead_in_orbit"]), 1).tolist(),
            "killed": np.round(at(killed), 2).tolist(),
            "breakups": np.round(at(brk), 2).tolist(),
        }
    return key, rows


if __name__ == "__main__":
    import multiprocessing as mp
    path = ROOT / "work" / "hero_grid.json"
    grid = json.loads(path.read_text())
    jobs = [(k, [r["gw"] for r in rows if r["runaway_year"] is not None]) for k, rows in grid["runs"].items()]
    jobs = [j for j in jobs if j[1]]
    print(len(jobs), "keys,", sum(len(j[1]) for j in jobs), "runs to redo", flush=True)
    t0 = time.time()
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as pool:
        for n, (key, rows) in enumerate(pool.imap_unordered(job, jobs)):
            grid["runs"][key] = [rows.get(r["gw"], r) for r in grid["runs"][key]]
            if (n + 1) % 8 == 0:
                print(f"{n + 1}/{len(jobs)} [{time.time() - t0:.0f} s]", flush=True)
    path.write_text(json.dumps(grid, separators=(",", ":")))
    print("written", flush=True)
