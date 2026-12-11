"""Development aid: which collision events make the most fragments, at the start of a run."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc.scenario import build, initial_state
from leocc.design import Design

gw = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
unit = Design().unit(175.0) if gw > 0 else None
m = build(unit)
x0 = initial_state(m)
if gw > 0:
    x0[m.sl("S")][5] = gw * 1e6 / 175.0
n = x0.reshape(len(m.objs), m.n_shells)
rate = (m.K * n[m.ev_i] * n[m.ev_j]).sum(axis=1)                    # events per year
track = np.array([m.objs[i].trackable for i in m.frag_idx])
made_t, made_s = rate * m.frag_counts[:, track].sum(axis=1), rate * m.frag_counts[:, ~track].sum(axis=1)
print(f"events/yr total {rate.sum():.1f}; fragments made per year: tracked classes {made_t.sum():.0f}, 1-10 cm classes {made_s.sum():.0f}")
print("catastrophic body collisions per year:", round(sum(r for r, e in zip(rate, m.events) if e.kind == 'body' and e.catastrophic), 4))
for title, made in (("tracked", made_t), ("1-10 cm", made_s)):
    print(f"top sources of {title} fragments:")
    for e in np.argsort(-made)[:8]:
        ev = m.events[e]
        print(f"  {m.names[ev.i]:>3} x {m.names[ev.j]:<3} {ev.kind:5} {'catastrophic' if ev.catastrophic else 'cratering   '} "
              f"{rate[e]:10.4f} events/yr  x {m.frag_counts[e, track].sum() if title == 'tracked' else m.frag_counts[e, ~track].sum():9.1f} = {made[e]:9.1f}/yr")
print("populations:", {nm: round(float(n[i].sum())) for i, nm in enumerate(m.names)})
