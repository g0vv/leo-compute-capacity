"""Yearly detail behind the opening picture of /compute: the two ends of the matched experiment
(100,000 satellites of 10 kW and 1,000 of 1 MW, same 1 GW target) at the three altitudes.

Same settings as scripts/20_paired_runs.py (baseline). What script 20 does not keep is kept here:
for every year, the fragments each fleet adds in each 50 km of height (run minus control), the
satellites working, the satellites ended by hits and the power they took with them.
Run from the repo root: .venv/Scripts/python scripts/24_finding_runs.py [workers]
Writes results/finding_runs.json and checks its integrals against results/paired_runs.json.
"""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import page
from leocc.scenario import run_case, H_EDGES


def run(job):
    shell, kw, gw = job
    return job, run_case(unit_kw=kw, total_gw=gw, design=page.BASE, **page.settings(shell))


def main(workers):
    jobs = [(575, 175, 0)] + [(s, kw, 1) for s in page.SHELLS for kw in (10, 1000)]
    with Pool(workers) as pool:
        done = dict(pool.map(run, jobs, chunksize=1))
    base = done.pop((575, 175, 0))
    control = np.asarray(base["fragments_by_shell"])
    ref = {(r["shell_km"], r["unit_kw"]): r for r in json.loads((ROOT / "results/paired_runs.json").read_text())["rows"]
           if r["case"] == "baseline" and r["target_gw"] == 1}
    rows = []
    for (shell, kw, _), r in done.items():
        if r["runaway_year"] is not None or r["t"] != base["t"]:
            raise ValueError(f"incomplete run at {shell} km, {kw} kW")
        extra = np.asarray(r["fragments_by_shell"]) - control
        hits = np.asarray(r["killed_per_year_small_debris"]) + r["killed_per_year_tracked_objects"]
        mean_extra = float(np.trapezoid(extra.sum(axis=1), r["t"]) / 50)
        hits_year = float(np.trapezoid(hits, r["t"]) / 50)
        old = ref[(shell, kw)]
        assert abs(mean_extra - old["excess_fragment_years"] / 50) < 2, (shell, kw, mean_extra)
        assert abs(hits_year * kw / 1000 - old["lost_mw_per_year"]) < 0.01 * old["lost_mw_per_year"] + 0.005
        rows.append(dict(shell_km=shell, unit_kw=kw, target_satellites=1e6 / kw, body_m2=r["unit"]["body_m2"],
                         mean_extra=mean_extra, hits_per_year=hits_year, lost_mw_per_year=hits_year * kw / 1000,
                         t=r["t"], extra_by_shell=np.round(extra, 1).tolist(), fleet=np.round(r["fleet"], 1).tolist(),
                         hits=np.round(hits, 3).tolist()))
    out = dict(source="scripts/24_finding_runs.py", years=50, ramp_years=5, h_edges_km=list(map(float, H_EDGES)),
               control_by_shell=np.round(control, 1).tolist(), rows=rows)
    (ROOT / "results" / "finding_runs.json").write_text(json.dumps(out) + "\n", encoding="utf-8")
    for r in rows:
        print(r["shell_km"], r["unit_kw"], round(r["mean_extra"]), round(r["hits_per_year"], 1), round(r["lost_mw_per_year"], 2),
              "min shell extra", round(min(map(min, r["extra_by_shell"])), 1), "year 50", round(sum(r["extra_by_shell"][-1])))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
