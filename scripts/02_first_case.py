"""First end-to-end case: 1 GW of AI1-sized units (175 kW) at 550-600 km, and the same sky without it."""
import sys, time, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.scenario import run_case

def show(tag, r):
    i = -1
    print(f"{tag}: units {r['n_units']:.0f}  mass {r['unit']['mass_kg']:.0f} kg  xs {r['unit']['mean_xs_m2']:.0f} m2  "
          f"lethal {100*r['unit']['lethal_fraction']:.1f}%")
    for y in (0, 5, 10, 25, 50):
        k = min(range(len(r['t'])), key=lambda j: abs(r['t'][j] - y))
        print(f"  year {r['t'][k]:4.0f}: fleet {r['fleet'][k]:9.0f}  dead {r['fleet_derelicts'][k]:8.1f}  "
              f"lost/yr {r['lost_per_year'][k]:8.1f}  frags>=10cm {r['fragments_10cm'][k]:9.0f}  lethal 1-10cm {r['lethal_small'][k]:10.0f}")

t0 = time.time()
base = run_case(total_gw=0.0, quiet=False if '-v' in sys.argv else True)
print("build+run s:", round(time.time() - t0, 1)); show("no fleet", base)
t0 = time.time()
one = run_case(total_gw=1.0)
print("build+run s:", round(time.time() - t0, 1)); show("1 GW", one)
print("rewritten pairs:", one["rewritten_pairs"])
