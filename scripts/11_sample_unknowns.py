"""The inputs nobody has measured, sampled together instead of set to their two extreme corners.

For the shells nearest to the three filed bands, at AI1's size (175 kW): N draws (Latin hypercube,
fixed seed) over the ranges below, the ceiling of each draw, and whether the power SpaceX has
filed fits. The ranges are ranges of ignorance, each taken as flat: the percentiles say how the
ceiling spreads over them, not how likely a value is.

  body_hit_uncontrolled      0 to 1        does a satellite hit on the bus by untracked debris stay controllable
  radiator_hit_uncontrolled  0 to 1        the same for a hit on the radiator
  radiator_attitude          edge_on, tumbling, face_on
  catalogued                 0.5 to 0.95   share of tracked-size fragments in the catalogue (range of Jing 2026)
  catalogued_below_kg        1 or 10       fragments heavier than this are all catalogued
  strip                      0.001 to 1    share of an intact object's mass a panel strips (log-uniform)
  yield_factor               1 to 3.5      fragments per break-up against the NASA model (3.5: DebriSat)
  pmd                        0.90 to 0.999 share of satellites brought down at the end of life
  frag_spread                circular, perigee     where break-up fragments go
  group                      30 deg, sun-synchronous   which filed group the satellite belongs to (not an
                             unknown: both are filed; density and speed from results/flux_geometry.json)

--atmosphere sets the air for every draw (default: the sweep's static profile).
Writes results/sample_unknowns.json.

Usage: .venv/Scripts/python scripts/11_sample_unknowns.py [--n 120] [--workers 5] [--atmosphere msis:110]
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse, importlib.util, json, sys, time
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.stats import qmc, spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import run_case

spec = importlib.util.spec_from_file_location("rob", ROOT / "scripts" / "10_robustness.py")
rob = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rob)

KW = 175.0
BANDS = {575.0: 35.0, 725.0: 74.6, 975.0: 78.7}       # shell of the model: power filed per 50 km [GW]
NAMES = ["body_hit_uncontrolled", "radiator_hit_uncontrolled", "radiator_attitude", "catalogued", "catalogued_below_kg",
         "strip", "yield_factor", "pmd", "frag_spread", "group"]
ATTITUDES = ["edge_on", "tumbling", "face_on"]
GROUPS = ["30 deg", "sun-synchronous"]
LO, HI, STEPS = 0.05, 400.0, 6
ATMOSPHERE = "vallado"


def draw(u):
    """One point of the unit cube -> the inputs."""
    pick = lambda x, opts: opts[min(int(x * len(opts)), len(opts) - 1)]
    return {
        "body_hit_uncontrolled": float(u[0]), "radiator_hit_uncontrolled": float(u[1]),
        "radiator_attitude": pick(u[2], ATTITUDES), "catalogued": float(0.5 + 0.45 * u[3]),
        "catalogued_below_kg": pick(u[4], [1.0, 10.0]), "strip": float(10 ** (-3 + 3 * u[5])),
        "yield_factor": float(1 + 2.5 * u[6]), "pmd": float(0.90 + 0.099 * u[7]),
        "frag_spread": pick(u[8], ["circular", "perigee"]), "group": pick(u[9], GROUPS),
    }


def ceiling(job):
    k, shell, x, atm = job
    design = replace(Design(), body_hit_uncontrolled=x["body_hit_uncontrolled"],
                     radiator_hit_uncontrolled=x["radiator_hit_uncontrolled"], radiator_attitude=x["radiator_attitude"])
    extra = dict(catalogued=x["catalogued"], catalogued_below_kg=x["catalogued_below_kg"], strip=x["strip"],
                 yield_factor=x["yield_factor"], pmd=x["pmd"], frag_spread=x["frag_spread"], atmosphere=atm,
                 shell_km=shell, exact_jacobian=True, solver="bdf" if str(atm).startswith("cycle") else "lsoda",
                 **rob.geometry(x["group"])(shell))
    cache = {}
    holds = lambda gw: run_case(unit_kw=KW, total_gw=gw, design=design, model_cache=cache, **extra)["runaway_year"] is None
    filed = BANDS[shell]
    fits = holds(filed)                       # the first run answers the question asked
    lo, hi = (filed, HI) if fits else (LO, filed)
    if fits and holds(HI):
        return k, shell, HI, True
    if not fits and not holds(LO):
        return k, shell, LO, False
    for _ in range(STEPS):
        mid = (lo * hi) ** 0.5
        lo, hi = (mid, hi) if holds(mid) else (lo, mid)
    return k, shell, lo, fits


def main():
    import multiprocessing as mp
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--atmosphere", default=ATMOSPHERE)
    ap.add_argument("--out", default="sample_unknowns.json")
    a = ap.parse_args()
    u = qmc.LatinHypercube(d=len(NAMES), seed=20261211).random(a.n)
    draws = [draw(row) for row in u]
    res = {str(int(s)): [None] * a.n for s in BANDS}
    fit = {str(int(s)): [None] * a.n for s in BANDS}
    jobs = [(k, s, draws[k], a.atmosphere) for k in range(a.n) for s in BANDS]
    t0 = time.time()
    with mp.Pool(a.workers) as pool:
        for n, (k, shell, cap, fits) in enumerate(pool.imap_unordered(ceiling, jobs, chunksize=1)):
            res[str(int(shell))][k], fit[str(int(shell))][k] = cap, bool(fits)
            if (n + 1) % 30 == 0:
                print(f"{n + 1}/{len(jobs)} [{time.time() - t0:.0f} s]", flush=True)
    out = {"unit_kw": KW, "n": a.n, "seed": 20261211, "atmosphere": a.atmosphere, "inputs": NAMES,
           "filed_gw_per_50km": {str(int(s)): g for s, g in BANDS.items()}, "draws": draws, "ceiling_gw": res,
           "fits": fit, "summary": {}}
    num = lambda x, n: {"radiator_attitude": ATTITUDES.index, "frag_spread": ["circular", "perigee"].index,
                        "group": GROUPS.index}.get(n, float)(x)
    for s in BANDS:
        c = np.array(res[str(int(s))])
        rho = {}
        for n in NAMES:
            r = spearmanr([num(d[n], n) for d in draws], c).statistic
            rho[n] = float(r)
        order = sorted(NAMES, key=lambda n: -abs(rho[n]))
        out["summary"][str(int(s))] = {
            "p5": float(np.percentile(c, 5)), "p25": float(np.percentile(c, 25)), "p50": float(np.percentile(c, 50)),
            "p75": float(np.percentile(c, 75)), "p95": float(np.percentile(c, 95)), "min": float(c.min()), "max": float(c.max()),
            "share_of_draws_in_which_the_filed_power_fits": float(np.mean(fit[str(int(s))])),
            "rank_correlation_with_the_ceiling": {n: rho[n] for n in order},
        }
        m = out["summary"][str(int(s))]
        print(f"{s:.0f} km: ceiling 5% {m['p5']:.2f}  50% {m['p50']:.2f}  95% {m['p95']:.2f} GW; filed {BANDS[s]} GW fits in "
              f"{100 * m['share_of_draws_in_which_the_filed_power_fits']:.0f}% of draws; "
              + ", ".join(f"{n} {rho[n]:+.2f}" for n in order[:5]), flush=True)
    (ROOT / "results" / a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
