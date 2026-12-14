"""Compare designs with a zero-compute control under the same forcing.
Run from the repo root with .venv/Scripts/python scripts/20_paired_runs.py [workers].
"""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import page
from leocc.scenario import run_case

CASES = {
    "baseline": ({}, {}),
    "linear_body": ({"body_exponent": 1.0}, {}),
    "radiator_survives": ({"radiator_lethal": False}, {}),
    "higher_yield": ({}, {"yield_factor": 3.5}),
    "no_balance_terms": ({}, {"sources": "none"}),
}
SIZES = (10, 25, 50, 100, 175, 250, 500, 1000)


def run(job):
    label, shell, kw, gw = job
    if label == "kind_pmd99":
        design, extra = page.PRESETS["kind"]
        extra = dict(extra, pmd=0.99)
    else:
        changes, extra = CASES[label]
        design = replace(page.BASE, **changes)
    r = run_case(unit_kw=kw, total_gw=gw, design=design, **page.settings(shell), **extra)
    stop = r["runaway_year"]
    counts = np.asarray(r["fragments_10cm"]) + r["fragments_1_10cm"]
    row = dict(case=label, shell_km=shell, unit_kw=kw, target_gw=gw, stop_year=stop,
               times=r["t"], fragments=counts.tolist())
    if gw and stop is None:
        loss = np.asarray(r["killed_per_year_small_debris"]) + r["killed_per_year_tracked_objects"]
        fleet = np.asarray(r["fleet"])
        row.update(mean_online_mw=float(np.trapezoid(fleet, r["t"]) * kw / 50000),
                   lost_mw_per_year=float(np.trapezoid(loss, r["t"]) * kw / 50000),
                   breakups=float(np.trapezoid(r["fleet_body_breakups_per_year"], r["t"])))
    return row


def main(workers):
    jobs = [(label, 575, 175, 0) for label in CASES]
    jobs += [(label, shell, kw, 1) for label in CASES for shell in page.SHELLS
             for kw in (SIZES if label == "baseline" else (10, 175, 1000))]
    jobs += [("kind_pmd99", 575, 175, 35)]
    with Pool(workers) as pool:
        rows = pool.map(run, jobs, chunksize=1)
    controls = {r["case"]: r for r in rows if not r["target_gw"]}
    for r in rows:
        if r["target_gw"] != 1 or r["stop_year"] is not None:
            continue
        control = controls[r["case"]]
        if r["times"] != control["times"] or r["times"][-1] != 50:
            raise ValueError("Incomplete paired trajectory")
        delta = np.subtract(r["fragments"], control["fragments"])
        r.update(excess_fragment_years=float(np.trapezoid(delta, r["times"])),
                 excess_at_50=float(delta[-1]))
    out = dict(years=50, ramp_years=5, domain_km=[300, 1100], cases=CASES,
               kind_pmd99="page.PRESETS['kind'] with pmd=0.99", rows=rows)
    (ROOT / "results" / "paired_runs.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(len(rows), "runs,", sum(r["stop_year"] is not None for r in rows), "early stops")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
