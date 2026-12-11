"""Unit size against the orbit: the same compute power built from units of different size.

For each family of assumptions and each unit size:
  - yearly figures of a fleet of `--gw` gigawatts held in one shell (mean of years 20-30);
  - the largest power the shell holds for 50 years without the fragment population running away.
Writes results/unit_size_sweep.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")        # one thread per worker; the workers already fill the cores
import argparse, json, sys, time
from dataclasses import replace
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import run_case

SIZES_KW = [10, 25, 50, 100, 175, 250, 500, 1000]
BASE = Design()
FAMILIES = {   # name: (design, extra arguments of run_case)
    "base":                 (BASE, {}),
    # what a crossing strips from a satellite or rocket body: not measured by anyone
    "strip_none":           (BASE, {"strip": 0.0}),
    "strip_10pct":          (BASE, {"strip": 0.1}),
    "strip_all":            (BASE, {"strip": 1.0}),
    "strip_10pct_alone":    (BASE, {"strip": 0.1, "momentum": "stripped"}),
    "no_slowing":           (BASE, {"plate_rule": "thin"}),
    "bus_hit_keeps_control": (replace(BASE, body_hit_uncontrolled=0.0), {}),
    # the radiator
    "radiator_survives":    (replace(BASE, radiator_lethal=False), {}),
    "radiator_uncontrolled": (replace(BASE, radiator_hit_uncontrolled=1.0), {}),
    "radiator_edge_on":     (replace(BASE, radiator_attitude="edge_on"), {}),
    "radiator_face_on":     (replace(BASE, radiator_attitude="face_on"), {}),
    # the satellite
    "bus_100kg":            (replace(BASE, bus_kg=100.0), {}),
    "bus_300kg":            (replace(BASE, bus_kg=300.0), {}),
    "body_grows_with_power": (replace(BASE, body_exponent=1.0), {}),
    "life_3yr":             (BASE, {"life_yr": 3.0}),
    "life_8yr":             (BASE, {"life_yr": 8.0}),
    # tracking, speeds, fragment yield, the environment
    "catalogue_50":         (BASE, {"catalogued": 0.5}),
    "catalogue_95":         (BASE, {"catalogued": 0.95}),
    "heavy_catalogued":     (BASE, {"catalogued_below_kg": 1.0}),
    "speed_13_6":           (BASE, {"v_rel_kms": 13.6}),
    "fleet_one_plane":      (BASE, {"v_fleet_kms": 0.7}),
    "yield_3_5":            (BASE, {"yield_factor": 3.5}),
    "sources_none":         (BASE, {"sources": "none"}),
    # altitude
    "shell_675km":          (BASE, {"shell_km": 675.0}),
    "shell_725km":          (BASE, {"shell_km": 725.0}),
    "shell_825km":          (BASE, {"shell_km": 825.0}),
    "shell_975km":          (BASE, {"shell_km": 975.0}),
}


def mean(series, t, lo=20, hi=30):
    t = np.asarray(t)
    sel = (t >= lo) & (t <= hi)
    return float(np.mean(np.asarray(series)[sel])) if sel.any() else float("nan")


def ceiling(design, kw, extra, cache, lo=0.05, hi=400.0, steps=9):
    """Largest power [GW] without runaway in 50 years (bisection in log power)."""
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


def run_family(args):
    name, gw = args
    design, extra = FAMILIES[name]
    t0 = time.time()
    ref = run_case(total_gw=0.0, **{k: v for k, v in extra.items() if k not in ("shell_km", "life_yr")})
    rows = []
    for kw in SIZES_KW:
        cache = {}
        r = run_case(unit_kw=kw, total_gw=gw, design=design, model_cache=cache, **extra)
        u, t = r["unit"], r["t"]
        cap, bracketed = ceiling(design, kw, extra, cache)
        row = {
            "unit_kw": kw, "units": r["n_units"], "unit_mass_kg": u["mass_kg"], "unit_lethal_m2": u["lethal_m2"],
            "unit_cross_section_m2": u["mean_xs_m2"], "runaway_year_at_gw": r["runaway_year"],
            "ceiling_gw": cap, "ceiling_bracketed": bracketed,
        }
        if r["runaway_year"] is None:
            killed = mean(r["killed_per_year_small_debris"], t) + mean(r["killed_per_year_tracked_objects"], t)
            row.update({
                "killed_units_per_year": killed,
                "killed_share_per_year": killed / r["n_units"],
                "killed_mw_per_year": killed * kw / 1000.0,
                "failed_disposal_units_per_year": mean(r["failed_disposal_per_year"], t),
                "launched_tonnes_per_year": mean(r["launched_per_year"], t) * u["mass_kg"] / 1000.0,
                "replacement_tonnes_per_year": killed * u["mass_kg"] / 1000.0,
                "dead_units_in_orbit": mean(r["fleet_dead_in_orbit"], t),
                "dead_tonnes_in_orbit": mean(r["fleet_dead_in_orbit"], t) * u["mass_kg"] / 1000.0,
                "body_breakups_per_year": mean(r["fleet_body_breakups_per_year"], t),
                "made_10cm_per_year": mean(r["made_10cm_per_year_fleet"], t),
                "made_1_10cm_per_year": mean(r["made_1_10cm_per_year_fleet"], t),
                "extra_10cm_at_50yr": r["fragments_10cm"][-1] - ref["fragments_10cm"][-1],
                "extra_1_10cm_at_50yr": r["fragments_1_10cm"][-1] - ref["fragments_1_10cm"][-1],
            })
        rows.append(row)
    fam = {"design": design.as_dict(), "extra": extra, "rows": rows,
           "no_fleet_10cm_at_50yr": ref["fragments_10cm"][-1], "no_fleet_1_10cm_at_50yr": ref["fragments_1_10cm"][-1]}
    return name, fam, time.time() - t0


def main():
    import multiprocessing as mp
    ap = argparse.ArgumentParser()
    ap.add_argument("--gw", type=float, default=1.0)
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    names = [n for n in FAMILIES if not a.only or n in a.only.split(",")]
    with mp.Pool(min(a.workers, len(names))) as pool:
        done = dict((name, (fam, sec)) for name, fam, sec in pool.imap_unordered(run_family, [(n, a.gw) for n in names]))
    out = {"gw": a.gw, "sizes_kw": SIZES_KW, "families": {n: done[n][0] for n in names}}
    for n in names:
        print(f"{n} [{done[n][1]:.0f} s]")
        for row in done[n][0]["rows"]:
            if "killed_units_per_year" in row:
                print(f"  {row['unit_kw']:5d} kW x {row['units']:7.0f}: killed {row['killed_units_per_year']:7.2f}/yr = {100*row['killed_share_per_year']:.3f}% "
                      f"= {row['killed_mw_per_year']:5.2f} MW/yr; dead in orbit {row['dead_units_in_orbit']:6.1f} ({row['dead_tonnes_in_orbit']:5.1f} t); "
                      f"breakups {row['body_breakups_per_year']:.4f}/yr; made 10cm+ {row['made_10cm_per_year']:6.1f}/yr; "
                      f"extra after 50 yr: 10cm+ {row['extra_10cm_at_50yr']:6.0f}, 1-10cm {row['extra_1_10cm_at_50yr']:7.0f}; ceiling {row['ceiling_gw']:.2f} GW")
            else:
                print(f"  {row['unit_kw']:5d} kW: runaway in year {row['runaway_year_at_gw']:.1f}; ceiling {row['ceiling_gw']:.2f} GW")
    (ROOT / "results").mkdir(exist_ok=True)
    path = ROOT / "results" / ("unit_size_sweep.json" if not a.only else f"unit_size_sweep_{a.only.replace(',', '_')}.json")
    path.write_text(json.dumps(out, indent=1))
    print("written", path)


if __name__ == "__main__":
    main()
