"""The shells SpaceX has filed for Starmind against the ceilings of this model.

SpaceX's letter to the FCC of 29 May 2026 (table on p. 3, authorised in FCC DA 26-1273) puts
up to a million satellites in three bands. With 175 kW per satellite that is the planned power
per band. For the 50 km shell of this model nearest to each band, the script finds the largest
power the shell holds for 50 years without the fragment count running away, three times:

  baseline     the assumptions of the sweep
  favourable   every unmeasured input set to the kind end at once: a satellite hit on the bus
               can still be steered down, 95% of fragments under 1 kg and all heavier ones are
               catalogued, a body that flies through a panel loses nothing, the fleet shares
               one orbit plane, the radiator lies edge-on to the debris
  adverse      the unkind end: half of the fragments under 10 kg catalogued, break-ups make 3.5
               times the fragments, objects meet at 13.6 km/s, a hit on the radiator also
               leaves the satellite uncontrolled

The favourable and adverse cases are bounds, not scenarios anyone should expect.
Writes results/plan_against_ceiling.json.
"""
import importlib.util
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

UNIT_KW = 175.0
# band, satellites filed (sum of the groups in the band), thickness of the band, shell of the model
BANDS = [
    ("550-585 km", 99900 + 99980, 35.0, 575.0),
    ("686-744 km", 249750 + 244860, 58.0, 725.0),
    ("946-1,002 km", 249750 + 253880, 56.0, 975.0),
]
BASE = Design()
CASES = {
    "baseline": (BASE, {}),
    "favourable": (replace(BASE, body_hit_uncontrolled=0.0, radiator_attitude="edge_on"),
                   {"catalogued": 0.95, "catalogued_below_kg": 1.0, "strip": 0.0, "v_fleet_kms": 0.7}),
    "adverse": (replace(BASE, radiator_hit_uncontrolled=1.0),
                {"catalogued": 0.5, "yield_factor": 3.5, "v_rel_kms": 13.6}),
}


def main():
    rows = []
    for band, sats, thick, shell in BANDS:
        planned = sats * UNIT_KW / 1e6
        # the model's shell is 50 km thick; a thinner band holds the same satellites more densely
        per_50km = planned * 50.0 / max(thick, 50.0)
        row = {"band": band, "satellites": sats, "band_km": thick, "model_shell_km": shell,
               "planned_gw": planned, "planned_gw_per_50km": per_50km, "ceiling_gw": {}}
        for name, (design, extra) in CASES.items():
            cap, ok = sweep.ceiling(design, UNIT_KW, dict(extra, shell_km=shell), {})
            row["ceiling_gw"][name] = {"gw": cap, "bracketed": ok}
            row["ceiling_gw"][name]["plan_over_ceiling"] = per_50km / cap
            print(f"{band:13s} planned {planned:5.1f} GW ({sats:,} satellites, {per_50km:5.1f} GW per 50 km); "
                  f"{name:10s} ceiling {cap:7.2f} GW{'' if ok else ' (outside the search range)'}; "
                  f"plan / ceiling {per_50km / cap:6.1f}", flush=True)
        rows.append(row)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "plan_against_ceiling.json").write_text(json.dumps({"unit_kw": UNIT_KW, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
