"""Does the ceiling stand when things the sweep held fixed are moved?

At AI1's size (175 kW), for the shells nearest to the three filed bands:
  disposal     the share of satellites brought down at the end of life (the sweep holds 99%)
  criterion    "runs away" as 10, 30 or 100 times today's fragments, within 50, 100 or 200 years
  together     the three bands filled at once, each to the same share of its own ceiling
  spreading    where the fragments of a break-up go: to a circular orbit at their new mean height (the
               sweep's rule, as pySSEM), or those thrown upward stay in the shell they were made in
Writes results/robustness.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import run_case

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

KW = 175.0
SHELLS = [575.0, 725.0, 975.0]
CASES = {
    "baseline": {},
    "disposal 90%": {"pmd": 0.90},
    "disposal 99.9%": {"pmd": 0.999},
    "disposal 100%": {"pmd": 1.0},
    "10 times today's, 50 years": {"runaway_factor": 10.0},
    "100 times today's, 50 years": {"runaway_factor": 100.0},
    "30 times today's, 100 years": {"years": 100},
    "30 times today's, 200 years": {"years": 200},
    "10 times today's, 200 years": {"years": 200, "runaway_factor": 10.0},
    "fragments thrown upward stay where they were made": {"frag_spread": "perigee"},
    "all fragments stay where they were made": {"frag_spread": "none"},
    "thrown upward stay, 200 years": {"frag_spread": "perigee", "years": 200},
}


def one(job):
    name, shell = job
    cap, ok = sweep.ceiling(Design(), KW, dict(CASES[name], shell_km=shell), {})
    return name, shell, cap, ok


def together(ceil):
    """Largest common share x such that x times each band's own ceiling, all at once, holds."""
    total = sum(ceil.values())
    split = [(km, c / total) for km, c in ceil.items()]
    lo, hi = 0.05, 2.0
    for _ in range(9):
        mid = (lo * hi) ** 0.5
        r = run_case(unit_kw=KW, total_gw=mid * total, split=split)
        lo, hi = (mid, hi) if r["runaway_year"] is None else (lo, mid)
    return lo


def main():
    import multiprocessing as mp
    jobs = [(n, s) for n in CASES for s in SHELLS]
    out = {"unit_kw": KW, "shells_km": SHELLS, "ceiling_gw": {n: {} for n in CASES}}
    with mp.Pool(9) as pool:
        for name, shell, cap, ok in pool.imap_unordered(one, jobs):
            out["ceiling_gw"][name][str(int(shell))] = {"gw": cap, "bracketed": ok}
    for n in CASES:
        print(f"{n:30s}" + "".join(f"{out['ceiling_gw'][n][str(int(s))]['gw']:9.2f}" for s in SHELLS), flush=True)
    base = {s: out["ceiling_gw"]["baseline"][str(int(s))]["gw"] for s in SHELLS}
    out["together_share_of_own_ceilings"] = together(base)
    print("three bands at once hold", round(out["together_share_of_own_ceilings"], 2), "of their own ceilings")
    (ROOT / "results" / "robustness.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
