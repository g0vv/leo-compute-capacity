"""How much of the fall of the ceiling with altitude comes from the rule for hits on panels.

The unit-size sweep ran the higher shells with the "thin" rule only. Here the ceiling of power is
found for three shells, three rules for a hit on a panel or radiator and three unit sizes, so the
two effects can be read apart. Writes results/plate_rule_by_altitude.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import run_case

SHELLS_KM = [575.0, 725.0, 825.0]
RULES = ["thin", "shatter", "none"]
SIZES_KW = [25, 175, 1000]


def ceiling(kw, extra, lo=0.02, hi=400.0, steps=9):
    design, cache = Design(), {}
    if run_case(unit_kw=kw, total_gw=hi, design=design, model_cache=cache, **extra)["runaway_year"] is None:
        return hi, False
    if run_case(unit_kw=kw, total_gw=lo, design=design, model_cache=cache, **extra)["runaway_year"] is not None:
        return lo, False
    for _ in range(steps):
        mid = (lo * hi) ** 0.5
        if run_case(unit_kw=kw, total_gw=mid, design=design, model_cache=cache, **extra)["runaway_year"] is None:
            lo = mid
        else:
            hi = mid
    return lo, True


def one(case):
    shell, rule, kw = case
    t0 = time.time()
    cap, bracketed = ceiling(kw, {"shell_km": shell, "plate_rule": rule})
    return {"shell_km": shell, "plate_rule": rule, "unit_kw": kw, "ceiling_gw": cap, "ceiling_bracketed": bracketed,
            "seconds": time.time() - t0}


def main():
    import multiprocessing as mp
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    cases = [(s, r, k) for s in SHELLS_KM for r in RULES for k in SIZES_KW]
    with mp.Pool(min(a.workers, len(cases))) as pool:
        rows = pool.map(one, cases, chunksize=1)
    for s in SHELLS_KM:
        for r in RULES:
            cells = [x for x in rows if x["shell_km"] == s and x["plate_rule"] == r]
            print(f"{s:5.0f} km  {r:8s}", "  ".join(
                f"{c['unit_kw']:5d} kW: " + (f"{c['ceiling_gw']:6.2f}" if c["ceiling_bracketed"] else
                                             ("  >400" if c["ceiling_gw"] >= 400 else " <0.02")) for c in cells))
    path = ROOT / "results" / "plate_rule_by_altitude.json"
    path.write_text(json.dumps({"shells_km": SHELLS_KM, "rules": RULES, "sizes_kw": SIZES_KW, "rows": rows}, indent=1))
    print("written", path)


if __name__ == "__main__":
    main()
