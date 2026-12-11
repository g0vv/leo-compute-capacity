"""Development aid: which group of events drives the growth of debris in a dense fleet.

Usage: python scripts/dev_which_mechanism.py <shell km> <GW> <years>
The fleet of Jing (2026) has 10 GW per 50 km shell (44,000 satellites of 227 kW). Each line
switches off everything made by one group of events (the satellites are still lost) and reruns.
"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc.scenario import run_case

shell_km = float(sys.argv[1]) if len(sys.argv) > 1 else 725.0
gw = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
years = int(sys.argv[3]) if len(sys.argv) > 3 else 15
kw = 227.0


def groups(m):
    s = m.idx["S"]
    track = {i for i in m.frag_idx if m.objs[i].trackable}
    small = {i for i in m.frag_idx if not m.objs[i].trackable}
    g = {k: [] for k in ("fleet body x 1-10 cm debris", "fleet body x tracked fragment, cratering",
                         "fleet body x tracked fragment, catastrophic", "fleet panel x 1-10 cm debris",
                         "fleet panel x tracked fragment", "fleet x fleet", "fleet x other intact objects",
                         "dead fleet satellites x anything", "everything without the fleet")}
    d = m.idx.get("D")
    for e, ev in enumerate(m.events):
        pair = {ev.i, ev.j}
        if s in pair:
            other = (pair - {s}).pop() if len(pair) == 2 else s
            if other == s:
                g["fleet x fleet"].append(e)
            elif other in small:
                g["fleet body x 1-10 cm debris" if ev.kind == "body" else "fleet panel x 1-10 cm debris"].append(e)
            elif other in track:
                if ev.kind != "body":
                    g["fleet panel x tracked fragment"].append(e)
                else:
                    g["fleet body x tracked fragment, " + ("catastrophic" if ev.catastrophic else "cratering")].append(e)
            else:
                g["fleet x other intact objects"].append(e)
        elif d in pair:
            g["dead fleet satellites x anything"].append(e)
        else:
            g["everything without the fleet"].append(e)
    return g


def run(off=None, rule="momentum"):
    cache = {}
    run_case(unit_kw=kw, total_gw=0.001, shell_km=shell_km, years=1, plate_rule=rule, model_cache=cache)   # fills the cache
    m = next(iter(cache.values()))
    if off:
        nsh = m.n_shells
        for e in groups(m)[off]:
            m.W[e * nsh:(e + 1) * nsh, :] = 0.0
            m.frag_counts[e] = 0.0
    r = run_case(unit_kw=kw, total_gw=gw, shell_km=shell_km, years=years, plate_rule=rule, model_cache=cache)
    start = r["fragments_10cm"][0] + r["fragments_1_10cm"][0]
    end = r["fragments_10cm"][-1] + r["fragments_1_10cm"][-1]
    return (f"runaway in year {r['runaway_year']:.1f}" if r["runaway_year"] is not None
            else f"x{end / start:.2f} of today's 1 cm+ fragments after {years} yr")


print(f"{gw} GW of {kw:.0f} kW units in the shell at {shell_km:.0f} km")
print(f"  {'nothing switched off':46s} {run()}")
names = list(groups(next(iter((lambda c: (run_case(unit_kw=kw, total_gw=0.001, shell_km=shell_km, years=1, model_cache=c), c)[1])({}).values()))))
for name in names:
    print(f"  without: {name:37s} {run(name)}")
