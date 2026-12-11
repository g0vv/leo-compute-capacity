"""Development aid: which events make the fragments that stay in orbit over a run.

Usage: python scripts/dev_top_events.py <shell km> <GW> <years> [nodead]
`nodead` switches off every way a fleet satellite can stay in orbit dead (the assumption of Jing 2026).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataclasses import replace
import numpy as np
from leocc.design import Design
from leocc.scenario import run_case, initial_state, background, H_EDGES
h, gw, years = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
nodead = len(sys.argv) > 4
d = replace(Design(), body_hit_uncontrolled=0.0, radiator_hit_uncontrolled=0.0) if nodead else Design()
extra = {"pmd": 1.0} if nodead else {}
cache = {}
r = run_case(unit_kw=227.0, total_gw=gw, shell_km=h, years=years, design=d, model_cache=cache, **extra)
m = next(iter(cache.values()))
u = r["unit"]
print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in u.items()})
x0 = initial_state(m)
tab = background()[0]; a_now = tab["n_active"].values.astype(float)
k = r["shell_index"]; target = np.zeros(m.n_shells); target[k] = r["n_units"]
fleets = {"A": lambda t: a_now, "S": lambda t: target * min(1.0, t / 5.0)}
res = m.run(x0, years, fleets=fleets, source=m.steady_source(x0, held=("A",)))
by = res.event_rates_by_shell()                      # [event, shell, time]
t = res.t
small = [m.frag_idx.index(i) for i in m.frag_idx if not m.objs[i].trackable]
track = [m.frag_idx.index(i) for i in m.frag_idx if m.objs[i].trackable]
names = m.names
def integ(y): return float(np.trapezoid(y, t))
rows = []
for e, ev in enumerate(m.events):
    n_ev = integ(by[e].sum(axis=0))
    ks = integ(np.einsum("st,s->t", by[e], m.frag_kept[e][:, small].sum(axis=1)))
    kt = integ(np.einsum("st,s->t", by[e], m.frag_kept[e][:, track].sum(axis=1)))
    rows.append((ks + kt, ks, kt, n_ev, f"{names[ev.i]} x {names[ev.j]} [{ev.kind}{', catastrophic' if ev.catastrophic else ''}]"))
rows.sort(reverse=True)
tot = sum(x[0] for x in rows)
print(f"fragments kept in orbit over {t[-1]:.0f} yr: {tot:,.0f} (untracked {sum(x[1] for x in rows):,.0f}, tracked {sum(x[2] for x in rows):,.0f})")
for x in rows[:16]:
    print(f"  {100*x[0]/tot:5.1f}%  kept {x[0]:11,.0f} (1-10cm {x[1]:11,.0f})  events {x[3]:12,.1f}  per event {x[0]/max(x[3],1e-9):9.1f}  {x[4]}")
# removal: fragments lost in crossings (events where a fragment is the impactor on a fleet plate)
for nm in ("F1", "F2"):
    i = m.idx[nm]
    lost = sum(integ(by[e].sum(axis=0)) for e, ev in enumerate(m.events) if ev.kind != "body" and i in (ev.i, ev.j) and (m.idx["S"] in (ev.i, ev.j) or m.idx["D"] in (ev.i, ev.j)))
    print(f"{nm}: crossings of fleet plates over the run {lost:,.0f}; in orbit at start {x0[m.sl(nm)].sum():,.0f}, end {res.pop(nm)[:, -1].sum():,.0f}; in the fleet's shell start {x0[m.sl(nm)][k]:,.0f}, end {res.pop(nm)[k, -1]:,.0f}")
sm = sum(res.pop(names[i]) for i in m.frag_idx if not m.objs[i].trackable)
tr = sum(res.pop(names[i]) for i in m.frag_idx if m.objs[i].trackable)
print("shell mid km      :", " ".join(f"{x:7.0f}" for x in m.h_mid))
print("1-10 cm start     :", " ".join(f"{x:7.0f}" for x in sm[:, 0]))
print("1-10 cm end       :", " ".join(f"{x:7.0f}" for x in sm[:, -1]))
print("10 cm+ start      :", " ".join(f"{x:7.0f}" for x in tr[:, 0]))
print("10 cm+ end        :", " ".join(f"{x:7.0f}" for x in tr[:, -1]))
