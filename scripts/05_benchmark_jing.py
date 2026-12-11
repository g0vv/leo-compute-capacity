"""Comparison with Jing (2026), "Orbital data centres and the debris environment" (fleet case).

Jing's fleet: 20 GW in one shell 100 km thick, 4,400 satellites per GW (227 kW each, 88,000 in
all), 1-3 t, body cross-section 5-20 m2, every satellite avoiding catalogued objects with 99%
success, 50-95% of trackable debris under tens of kilograms catalogued, fragments made by the
fleet catalogued at once, constant sources that hold today's population steady, 15 years.
No satellite of the fleet ever fails or stays in orbit dead.

Published (Supplementary Table 5 and main text):
    altitude                         550     650     850    1000 km
    body break-ups in 15 years      10.5    12.5    26.2    11.6
    dangerous untracked debris      1.4 to 1.9 times today's (range over the four altitudes)

Here: the same density (10 GW in one 50 km shell, 44,053 satellites; break-ups scaled to 88,000),
first with Jing's assumptions, then with this model's own.
Writes results/benchmark_jing.json.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import background, run_case

JING = {550: 10.5, 650: 12.5, 850: 26.2, 1000: 11.6}
SHELLS = {550: 575.0, 650: 625.0, 850: 825.0, 1000: 975.0}    # the 50 km shell of this model nearest to each
BASE = Design()
NO_DEAD = replace(BASE, body_hit_uncontrolled=0.0, radiator_hit_uncontrolled=0.0)
CASES = [
    # name, design, arguments
    ("as Jing: no dead satellites, 50% of fragments under 10 kg catalogued", NO_DEAD, {"pmd": 1.0, "catalogued": 0.5}),
    ("as Jing: no dead satellites, 80%", NO_DEAD, {"pmd": 1.0, "catalogued": 0.8}),
    ("as Jing: no dead satellites, 95%", NO_DEAD, {"pmd": 1.0, "catalogued": 0.95}),
    ("as Jing, and every fragment over 1 kg catalogued", NO_DEAD, {"pmd": 1.0, "catalogued": 0.8, "catalogued_below_kg": 1.0}),
    ("this model: a hit on the bus leaves a dead satellite; 1% fail at retirement", BASE, {}),
    ("this model, and every fragment over 1 kg catalogued", BASE, {"catalogued_below_kg": 1.0}),
]


def main():
    small_now = background()[1]
    out = []
    print("10 GW of 227 kW satellites in one 50 km shell (the density of Jing's fleet), 15 years")
    for alt, shell in SHELLS.items():
        print(f"\n{alt} km (Jing: {JING[alt]} body break-ups among 88,000; dangerous debris 1.4-1.9 times today's)")
        for name, design, extra in CASES:
            r = run_case(unit_kw=227.0, total_gw=10.0, shell_km=shell, years=15, design=design, **extra)
            t, k = np.array(r["t"]), r["shell_index"]
            breakups = float(np.trapezoid(r["fleet_body_breakups_per_year"], t)) * 88000 / r["n_units"]
            in_shell = r["fragments_1_10cm_by_shell_end"][k] / small_now[k]
            everywhere = r["fragments_1_10cm"][-1] / r["fragments_1_10cm"][0]
            row = {"altitude_km": alt, "shell_km": shell, "case": name, "breakups_per_88000": breakups,
                   "jing_breakups": JING[alt], "untracked_in_shell_ratio": in_shell, "untracked_all_ratio": everywhere,
                   "dead_in_orbit": r["fleet_dead_in_orbit"][-1], "runaway_year": r["runaway_year"], "years_run": float(t[-1])}
            out.append(row)
            stop = "" if r["runaway_year"] is None else f"; stopped as runaway in year {r['runaway_year']:.1f}"
            print(f"  {name:76s} break-ups {breakups:6.1f}; 1-10 cm in the shell x{in_shell:5.2f}, "
                  f"everywhere x{everywhere:5.2f}; dead in orbit {r['fleet_dead_in_orbit'][-1]:6.0f}{stop}")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "benchmark_jing.json").write_text(json.dumps({"jing_breakups": JING, "rows": out}, indent=1))
    print("\nwritten results/benchmark_jing.json")


if __name__ == "__main__":
    main()
