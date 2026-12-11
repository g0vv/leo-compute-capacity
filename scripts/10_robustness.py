"""Does the ceiling stand when things the sweep held fixed are moved?

At AI1's size (175 kW), for the shells nearest to the three filed bands:
  disposal     the share of satellites brought down at the end of life (the sweep holds 99%)
  criterion    "runs away" as 10, 30 or 100 times today's fragments, within 50, 100 or 200 years
  together     the three bands filled at once, each to the same share of its own ceiling
  spreading    where the fragments of a break-up go: to a circular orbit at their new mean height (the
               sweep's rule, as pySSEM), or those thrown upward stay in the shell they were made in
  geometry     how the fleet meets everything else: density and speed from the catalogue for a
               satellite at 30 deg and for a sun-synchronous one (results/flux_geometry.json, from
               scripts/13_flux_geometry.py), in place of even mixing at 10 km/s; and the fleet
               against itself in one plane (0.7 km/s) or in opposed dawn-dusk planes (15 km/s)
  others       today's active satellites of other operators grown to a multiple within ten years
Writes results/robustness.json. Cases already in that file are not computed again (--all recomputes).
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import run_case

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

KW = 175.0
SHELLS = [575.0, 725.0, 975.0]
H_LO = 300.0


def geometry(group):
    """run_case arguments for a fleet of one filed group ("30 deg", "sun-synchronous") or their mean."""
    path = ROOT / "results" / "flux_geometry.json"
    if not path.exists():
        return None
    g = json.loads(path.read_text())["by_shell"]

    def at(shell):
        k = int((shell - H_LO) // 50)
        names = [group] if group in g else list(g)
        # rate = density x mean speed; impacts happen at the speed weighted by the flux
        dens = sum(np.array(g[n]["density"]) * np.array(g[n]["speed_mean_kms"]) / np.array(g[n]["speed_of_impacts_kms"])
                   for n in names) / len(names)
        speed = sum(g[n]["speed_of_impacts_kms"][k] for n in names) / len(names)
        return {"fleet_geometry": {"density": [round(float(x), 4) for x in dens], "speed": round(float(speed), 3)}}
    return at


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
    "fleet at 30 deg against the catalogue's inclinations": geometry("30 deg"),
    "sun-synchronous fleet against the catalogue's inclinations": geometry("sun-synchronous"),
    "half and half (mean of the two)": geometry("mix"),
    "fleet meets itself at 0.7 km/s (one plane)": {"v_fleet_kms": 0.7},
    "fleet meets itself at 15 km/s (opposed dawn-dusk planes)": {"v_fleet_kms": 15.0},
    "other operators' active satellites times 2": {"others_factor": 2.0},
    "other operators' active satellites times 5": {"others_factor": 5.0},
}
CASES = {k: v for k, v in CASES.items() if v is not None}


def one(job):
    name, shell = job
    extra = CASES[name](shell) if callable(CASES[name]) else CASES[name]
    cap, ok = sweep.ceiling(Design(), KW, dict(extra, shell_km=shell, exact_jacobian=True), {})
    return name, shell, cap, ok


def together(ceil):
    """Largest common share x such that x times each band's own ceiling, all at once, holds."""
    total = sum(ceil.values())
    split = [(km, c / total) for km, c in ceil.items()]
    lo, hi = 0.05, 2.0
    for _ in range(9):
        mid = (lo * hi) ** 0.5
        r = run_case(unit_kw=KW, total_gw=mid * total, split=split, exact_jacobian=True)
        lo, hi = (mid, hi) if r["runaway_year"] is None else (lo, mid)
    return lo


def main():
    import multiprocessing as mp
    path = ROOT / "results" / "robustness.json"
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    old = json.loads(path.read_text()) if path.exists() and "--all" not in sys.argv else {}
    out = {"unit_kw": KW, "shells_km": SHELLS, "ceiling_gw": {n: dict(old.get("ceiling_gw", {}).get(n, {})) for n in CASES}}
    jobs = [(n, s) for n in CASES for s in SHELLS if str(int(s)) not in out["ceiling_gw"][n]]
    with mp.Pool(int(args[0]) if args else 9) as pool:
        for name, shell, cap, ok in pool.imap_unordered(one, jobs):
            out["ceiling_gw"][name][str(int(shell))] = {"gw": cap, "bracketed": ok}
    for n in CASES:
        print(f"{n:58s}" + "".join(f"{out['ceiling_gw'][n][str(int(s))]['gw']:9.2f}" for s in SHELLS), flush=True)
    base = {s: out["ceiling_gw"]["baseline"][str(int(s))]["gw"] for s in SHELLS}
    out["together_share_of_own_ceilings"] = old.get("together_share_of_own_ceilings") or together(base)
    print("three bands at once hold", round(out["together_share_of_own_ceilings"], 2), "of their own ceilings")
    path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
