"""First end-to-end cases: today's orbit left alone, then with 1 GW of AI1-sized units at 550-600 km."""
import sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.scenario import run_case, fragment_classes, FRAG_EDGES
from leocc.design import Design

fc = fragment_classes()
print("fragment classes (mass edges kg -> mean mass kg, diameter cm, share of 1-10 cm, share of 10 cm+)")
for c in range(len(FRAG_EDGES) - 1):
    print(f"  F{c+1}: {FRAG_EDGES[c]:g}-{FRAG_EDGES[c+1]:g}  {fc['mass'][c]:.4g} kg  {200*fc['radius'][c]:.1f} cm  "
          f"{fc['share_small'][c]:.3f}  {fc['share_large'][c]:.3f}")

def show(tag, r):
    print(tag)
    for y in (0, 5, 10, 25, 50):
        k = min(range(len(r['t'])), key=lambda j: abs(r['t'][j] - y))
        line = (f"  year {r['t'][k]:3.0f}: fragments 10cm+ {r['fragments_10cm'][k]:8.0f}  1-10cm {r['fragments_1_10cm'][k]:9.0f}  "
                f"made 10cm+/yr fleet {r['made_10cm_per_year_fleet'][k]:8.1f} other {r['made_10cm_per_year_other'][k]:7.1f}")
        if 'fleet' in r:
            line += (f"\n            fleet {r['fleet'][k]:7.0f}  dead in orbit {r['fleet_dead_in_orbit'][k]:7.1f}  launched/yr {r['launched_per_year'][k]:7.1f}"
                     f"  killed/yr small {r['killed_per_year_small_debris'][k]:6.2f} tracked {r['killed_per_year_tracked_objects'][k]:6.3f}"
                     f"  failed disposal/yr {r['failed_disposal_per_year'][k]:5.2f}  body breakups/yr {r['fleet_body_breakups_per_year'][k]:.4f}")
        print(line)

t0 = time.time(); base = run_case(total_gw=0.0); print(f"\n[{time.time()-t0:.1f} s]"); show("no fleet", base)
for gw in (1.0, 10.0):
    t0 = time.time(); r = run_case(total_gw=gw); print(f"\n[{time.time()-t0:.1f} s]")
    u = r["unit"]
    show(f"{gw:g} GW in units of 175 kW: {r['n_units']:.0f} satellites of {u['mass_kg']:.0f} kg, cross-section {u['mean_xs_m2']:.0f} m2, "
         f"body {u['body_m2']:.0f} m2, lethal {u['lethal_m2']:.0f} m2", r)
