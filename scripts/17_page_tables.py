"""One thing changed at a time, from the page's baseline: how far each moves the ceiling.

At AI1's size (175 kW), for the shells nearest to the three filed bands; baseline as in
src/leocc/page.py (Sun as an 11-year cycle, the fleet on the filed orbits). Also the three bands
filled at once, and today's debris left alone for 200 years with no fleet at all.
Writes results/page_tables.json.  Usage: .venv/Scripts/python scripts/17_page_tables.py [workers]
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys, time
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import page
from leocc.design import Design
from leocc.scenario import run_case

KW = 175.0
D = Design()


def licensed():
    spec = importlib.util.spec_from_file_location("oth", ROOT / "scripts" / "14_other_constellations.py")
    oth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oth)
    return oth.added(("licensed",)).tolist()


# name: (group of the figure, design, arguments of run_case, overrides of page.settings)
CASES = {
    "baseline": ("", D, {}, {}),
    # nobody has measured
    "a satellite hit on the bus can still be steered down": ("unmeasured", replace(D, body_hit_uncontrolled=0.0), {}, {}),
    "a hit on the radiator leaves the satellite uncontrolled": ("unmeasured", replace(D, radiator_hit_uncontrolled=1.0), {}, {}),
    "radiator lying flat, edge-on to the debris": ("unmeasured", replace(D, radiator_attitude="edge_on"), {}, {}),
    "radiator standing across the direction of flight": ("unmeasured", replace(D, radiator_attitude="face_on"), {}, {}),
    "half of the fragments under 10 kg are catalogued": ("unmeasured", D, {"catalogued": 0.5}, {}),
    "95% of the fragments under 10 kg are catalogued": ("unmeasured", D, {"catalogued": 0.95}, {}),
    "every fragment over 1 kg is catalogued": ("unmeasured", D, {"catalogued_below_kg": 1.0}, {}),
    "a body that flies through a panel loses nothing": ("unmeasured", D, {"strip": 0.001}, {}),
    "a body that flies through a panel breaks up": ("unmeasured", D, {"strip": 1.0}, {}),
    "break-ups make 3.5 times the fragments": ("unmeasured", D, {"yield_factor": 3.5}, {}),
    "90% of satellites brought down at the end of life": ("unmeasured", D, {"pmd": 0.90}, {}),
    "99.9% of satellites brought down at the end of life": ("unmeasured", D, {"pmd": 0.999}, {}),
    # the Sun and the orbits
    "the Sun quiet throughout (F10.7 = 70)": ("sun", D, {}, {"atmosphere": "msis:70"}),
    "the Sun active throughout (F10.7 = 150)": ("sun", D, {}, {"atmosphere": "msis:150"}),
    "the whole fleet at about 30 deg": ("orbits", D, {}, {"group": "30 deg"}),
    "the whole fleet sun-synchronous": ("orbits", D, {}, {"group": "sun-synchronous"}),
    "the fleet meets itself at 15 km/s (opposed dawn-dusk planes)": ("orbits", D, {"v_fleet_kms": 15.0}, {}),
    "other operators build everything they hold a licence for": ("others", D, {"others_add": "licensed"}, {}),
    # choices of the model
    "runs away = 10 times today's fragments": ("definition", D, {"runaway_factor": 10.0}, {}),
    "runs away = 100 times today's fragments": ("definition", D, {"runaway_factor": 100.0}, {}),
    "within 200 years instead of 50": ("definition", D, {"years": 200}, {}),
    "fragments thrown upward stay in the layer they were made in": ("definition", D, {"frag_spread": "perigee"}, {}),
    "panels do not slow what flies through them": ("definition", D, {"plate_rule": "thin"}, {}),
}


def kwargs(name, shell):
    _, design, extra, over = CASES[name]
    extra = dict(extra)
    if extra.get("others_add") == "licensed":
        extra["others_add"] = licensed()
    s = page.settings(shell, group=over.get("group", "mix"), atmosphere=over.get("atmosphere", page.ATMOSPHERE))
    return design, dict(s, **extra)


def one(job):
    name, shell = job
    design, kw = kwargs(name, shell)
    cache = {}
    cap, how = page.ceiling(lambda gw: run_case(unit_kw=KW, total_gw=gw, design=design, model_cache=cache, **kw)["runaway_year"] is None,
                            steps=10, floor=0.02, top=400.0)
    return name, shell, cap, how


def together(ceil):
    """Largest common share x such that x times each band's own ceiling, all three at once, holds."""
    total = sum(ceil.values())
    split = [(km, c / total) for km, c in ceil.items()]
    # the fleet's geometry differs a little by shell; the middle band's is used for all three
    kw = dict(page.settings(725.0))
    lo, hi = 0.05, 2.0
    for _ in range(9):
        mid = (lo * hi) ** 0.5
        r = run_case(unit_kw=KW, total_gw=mid * total, split=split, **kw)
        lo, hi = (mid, hi) if r["runaway_year"] is None else (lo, mid)
    return lo


def alone(years=200):
    """Today's debris with no compute fleet: held by the constant sources, and left to itself."""
    out = {}
    for label, sources in (("held steady by constant sources (as on this page)", "steady"), ("left to itself", "none")):
        r = run_case(unit_kw=KW, total_gw=0.0, years=years, sources=sources, atmosphere=page.ATMOSPHERE, exact_jacobian=True, solver="bdf")
        f = np.asarray(r["fragments_by_shell"])
        out[label] = {"years": [0, 50, 100, 200], "total": [float(f[min(y, len(f) - 1)].sum()) for y in (0, 50, 100, 200)],
                      "by_shell_start": f[0].tolist(), "by_shell_end": f[-1].tolist(), "runaway_year": r["runaway_year"]}
    return out


def main():
    import multiprocessing as mp
    path = ROOT / "results" / "page_tables.json"
    out = {"unit_kw": KW, "shells_km": page.SHELLS, "groups": {n: c[0] for n, c in CASES.items()}, "ceiling_gw": {n: {} for n in CASES}}
    jobs = [(n, s) for n in CASES for s in page.SHELLS]
    t0 = time.time()
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 5) as pool:
        for k, (name, shell, cap, how) in enumerate(pool.imap_unordered(one, jobs)):
            out["ceiling_gw"][name][str(int(shell))] = {"gw": cap, "how": how}
            print(f"{k + 1}/{len(jobs)} {name} @ {shell:.0f}: {cap:.2f} ({how}) [{time.time() - t0:.0f} s]", flush=True)
    base = {s: out["ceiling_gw"]["baseline"][str(int(s))]["gw"] for s in page.SHELLS}
    out["together_share_of_own_ceilings"] = together(base)
    out["no_fleet"] = alone()
    path.write_text(json.dumps(out, indent=1))
    for n in CASES:
        print(f"{n:62s}" + "".join(f"{out['ceiling_gw'][n][str(int(s))]['gw']:9.2f}" for s in page.SHELLS))
    print("three bands at once hold", round(out["together_share_of_own_ceilings"], 2), "of their own ceilings")
    print("written", flush=True)


if __name__ == "__main__":
    main()
