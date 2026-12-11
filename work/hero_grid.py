"""The stored runs behind the hero figure: 3 filed bands x 8 satellite sizes x 15 powers x 3 sets of assumptions."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import json, sys, time
from dataclasses import replace
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "work" / "hero_src"))          # a snapshot of src/, so that edits there cannot break a running job
from leocc.design import Design
from leocc.scenario import run_case, H_EDGES

SHELLS = [575.0, 725.0, 975.0]
SIZES = [10, 25, 50, 100, 175, 250, 500, 1000]
POWERS = [0.5, 1, 2, 3, 5, 7, 10, 15, 20, 25, 35, 50, 70, 88, 120]
YEARS = list(range(0, 51, 2))
BASE = Design()
PRESETS = {       # as in scripts/09_plan_against_ceiling.py
    "baseline": (BASE, {}),
    "kind": (replace(BASE, body_hit_uncontrolled=0.0, radiator_attitude="edge_on"),
             {"catalogued": 0.95, "catalogued_below_kg": 1.0, "strip": 0.0, "v_fleet_kms": 0.7}),
    "unkind": (replace(BASE, radiator_hit_uncontrolled=1.0),
               {"catalogued": 0.5, "yield_factor": 3.5, "v_rel_kms": 13.6}),
}


def job(args):
    shell, preset, kw = args
    design, extra = PRESETS[preset]
    cache, rows = {}, []
    for gw in POWERS:
        r = run_case(unit_kw=kw, total_gw=gw, shell_km=shell, design=design, model_cache=cache, **extra)
        t = np.asarray(r["t"])
        at = lambda s: np.interp(YEARS, t, np.asarray(s, dtype=float))      # holds the last value after a run stops
        frag = np.asarray(r["fragments_by_shell"])
        killed = np.asarray(r["killed_per_year_small_debris"]) + np.asarray(r["killed_per_year_tracked_objects"])
        rows.append({
            "gw": gw, "units": r["n_units"], "runaway_year": r["runaway_year"],
            "frag": np.round(np.stack([at(frag[:, s]) for s in range(frag.shape[1])], axis=1)).astype(int).tolist(),
            "fleet": np.round(at(r["fleet"])).astype(int).tolist(),
            "dead": np.round(at(r["fleet_dead_in_orbit"]), 1).tolist(),
            "killed": np.round(at(killed), 2).tolist(),
            "breakups": np.round(at(np.cumsum(r["fleet_body_breakups_per_year"])), 2).tolist(),
        })
    return shell, preset, kw, rows, design.unit(kw)


def main():
    import multiprocessing as mp
    jobs = [(s, p, k) for s in SHELLS for p in PRESETS for k in SIZES]
    out = {"shells": SHELLS, "sizes": SIZES, "powers": POWERS, "years": YEARS, "h_edges": H_EDGES.tolist(),
           "presets": list(PRESETS), "runs": {}, "units": {}}
    t0 = time.time()
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool:
        for n, (shell, preset, kw, rows, unit) in enumerate(pool.imap_unordered(job, jobs)):
            out["runs"][f"{int(shell)}|{preset}|{kw}"] = rows
            out["units"][f"{preset}|{kw}"] = unit
            print(f"{n + 1}/{len(jobs)} {shell} {preset} {kw} [{time.time() - t0:.0f} s]", flush=True)
    (ROOT / "work" / "hero_grid.json").write_text(json.dumps(out, separators=(",", ":")))
    print("written", flush=True)


if __name__ == "__main__":
    main()
