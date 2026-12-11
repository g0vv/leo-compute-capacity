"""Order-of-magnitude check against Jing (2026): break-ups of satellite bodies in a fleet.

Jing's fleet: 4,400 satellites per GW (about 227 kW each), 1-3 t, body cross-section 5-20 m2,
between 600 and 850 km, avoiding catalogued objects, 50-95% of small trackable debris catalogued.
Result there: 11-26 body break-ups in 15 years among 88,000 satellites.
Here: the same kind of satellite in one shell, at low power so that the fleet does not change its shell.
"""
import sys
from dataclasses import replace
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc.design import Design
from leocc.scenario import run_case

jing = (11 / (15 * 88000), 26 / (15 * 88000))
print(f"Jing 2026: {jing[0]:.2e} to {jing[1]:.2e} body break-ups per satellite per year")
for body in (5.0, 20.0):
    d = replace(Design(), body_m2=body, body_ref_kw=227.0)
    for shell in (625.0, 725.0, 825.0):
        for cat in (0.5, 0.95):
            r = run_case(unit_kw=227.0, total_gw=0.02, shell_km=shell, design=d, catalogued=cat, years=15, ramp_yr=0.0)
            rate = float(np.mean(r["fleet_body_breakups_per_year"][1:])) / r["n_units"]
            print(f"  body {body:4.0f} m2, shell {shell:.0f} km, catalogued {cat:.2f}: {rate:.2e} per satellite per year "
                  f"({r['unit']['mass_kg']:.0f} kg)")
