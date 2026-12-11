"""The settings behind the published page: what is known from filings and measurements is fixed,
what nobody has measured is set to a baseline, a kind end and an unkind end.

Known, and therefore the same in every case:
  the Sun       an 11-year cycle between F10.7 = 70 and 150 (atmosphere.py), NRLMSISE-00 air
  the orbits    half of each band at about 30 deg, half sun-synchronous, as SpaceX has filed; rate and
                speed against what is in orbit today from results/flux_geometry.json (scripts/13)
Unmeasured (docs/method.md, section 8), with the ranges sampled by scripts/11_sample_unknowns.py:
  kind / unkind are the two corners of those ranges.
"""
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from .design import Design

ROOT = Path(__file__).resolve().parents[2]
ATMOSPHERE = "cycle"
H_LO, H_STEP = 300.0, 50.0
SHELLS = [575.0, 725.0, 975.0]
# SpaceX letter to the FCC, 29 May 2026: [lowest km, highest km, (inclination from, to), planes, satellites]
FILED = {575.0: [[550, 568, (26.0, 32.0), 30, 99900], [565, 585, (97.7, 97.7), 2, 99980]],
         725.0: [[686, 718, (30.0, 30.0), 30, 249750], [707, 744, (97.2, 97.2), 2, 244860]],
         975.0: [[946, 978, (30.0, 30.0), 30, 249750], [967, 1002, (99.4, 99.4), 2, 253880]]}
BASE = Design()
PRESETS = {
    "baseline": (BASE, {}),
    "kind": (replace(BASE, body_hit_uncontrolled=0.0, radiator_hit_uncontrolled=0.0, radiator_attitude="edge_on"),
             {"catalogued": 0.95, "catalogued_below_kg": 1.0, "strip": 0.001, "yield_factor": 1.0, "pmd": 0.999,
              "frag_spread": "circular"}),
    "unkind": (replace(BASE, body_hit_uncontrolled=1.0, radiator_hit_uncontrolled=1.0, radiator_attitude="face_on"),
               {"catalogued": 0.5, "catalogued_below_kg": 10.0, "strip": 1.0, "yield_factor": 3.5, "pmd": 0.90,
                "frag_spread": "perigee"}),
}


def geometry(shell_km, group="mix"):
    """fleet_geometry for a fleet of one filed group ("30 deg", "sun-synchronous") or half and half ("mix")."""
    g = json.loads((ROOT / "results" / "flux_geometry.json").read_text())["by_shell"]
    names = [group] if group in g else list(g)
    k = int((shell_km - H_LO) // H_STEP)
    # rate = density x mean speed; impacts happen at the speed weighted by the flux
    dens = sum(np.array(g[n]["density"]) * np.array(g[n]["speed_mean_kms"]) / np.array(g[n]["speed_of_impacts_kms"])
               for n in names) / len(names)
    speed = sum(g[n]["speed_of_impacts_kms"][k] for n in names) / len(names)
    return {"density": [round(float(x), 4) for x in dens], "speed": round(float(speed), 3)}


def settings(shell_km, group="mix", atmosphere=ATMOSPHERE):
    """Arguments of run_case shared by every case of the page."""
    return {"shell_km": shell_km, "atmosphere": atmosphere, "fleet_geometry": geometry(shell_km, group),
            "exact_jacobian": True, "solver": "bdf" if str(atmosphere).startswith("cycle") else "lsoda"}


def ceiling(run, lo=None, hi=None, steps=7, floor=0.02, top=1000.0):
    """Largest power [GW] that holds. `run(gw) -> True if it holds`; lo holds, hi does not (None: unknown).
    Returns (gw, "bracketed" | "below" | "above")."""
    if hi is None:
        if run(top):
            return top, "above"
        hi = top
    if lo is None:
        if not run(floor):
            return floor, "below"
        lo = floor
    for _ in range(steps):
        mid = (lo * hi) ** 0.5
        lo, hi = (mid, hi) if run(mid) else (lo, mid)
    return lo, "bracketed"
