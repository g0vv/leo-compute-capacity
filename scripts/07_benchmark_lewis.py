"""Comparison with Lewis (2026), "Critical sizes of satellite constellations" (arXiv 2607.29644).

Lewis gives, for a constellation alone in orbit (no other objects), the number of satellites at
which its own failed satellites and their fragments start a runaway. Published values at 700 km,
5-year life, 1% of satellites failing, manoeuvres leaving 1% of the collision rate, 10 km bins,
7.5 km/s:

    satellite like a Starlink (575 kg, 36.964 m2)      16,824
    satellite like a Kuiper   (490 kg,  2.326 m2)      40,272

Here the same case is put into this model with compact satellites (no plates), and the critical
number is found from the stability of the fragment population: with the constellation held at N
and its dead satellites at their balance, fragments grow without bound once the largest
eigenvalue of their linearised equations turns positive.

The two models are independent: Lewis counts only fragments heavy enough to break a satellite up
(112 per break-up) and uses the CIRA-72 atmosphere; this model follows all fragments from 1.47 g,
lets small ones crater and disable satellites, and uses a static Vallado atmosphere.
Writes results/benchmark_lewis.json.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.core import Model, Obj
from leocc.scenario import FRAG_EDGES, fragment_classes

CASES = [("Starlink-like", 575.0, 36.964, 16824), ("Kuiper-like", 490.0, 2.326, 40272)]


def build(mass, area, h_edges, v_kms, eta=0.01, alpha=0.01, life=5.0):
    fc = fragment_classes("nasa")
    r = math.sqrt(area / math.pi)
    objs = [Obj("S", mass, r, active=True, maneuverable=True, life=life, pmd=1.0 - eta, derelict="D", drag=False,
                alpha=alpha, alpha_active=alpha, group="fleet"),
            Obj("D", mass, r, group="fleet")]
    for c in range(len(FRAG_EDGES) - 1):
        objs.append(Obj(f"F{c + 1}", float(fc["mass"][c]), float(fc["radius"][c]), frag_class=True,
                        trackable=bool(fc["tracked"][c]), group="fragment"))
    return Model(objs, h_edges, frag_edges_kg=FRAG_EDGES, rules="components", v_rel_kms=v_kms, am_model="nasa",
                 plate_rule="momentum")


def growth_rate(m, n_sats, k):
    """Largest real part of the eigenvalues of the dead-satellite and fragment equations [1/yr]."""
    nsh = m.n_shells
    x = m.zeros()
    x[m.sl("S")][k] = n_sats
    s_rows, d_rows = np.arange(nsh) + m.idx["S"] * nsh, np.arange(nsh) + m.idx["D"] * nsh
    src = m.L[np.ix_(d_rows, s_rows)] @ x[s_rows]
    x[d_rows] = np.linalg.solve(m.L[np.ix_(d_rows, d_rows)], -src)          # dead satellites in balance
    free = np.arange(nsh, m.n_state)                                         # everything but the constellation
    f0 = m.rates(x)
    jac = np.zeros((len(free), len(free)))
    for c, j in enumerate(free):
        y = x.copy()
        h = max(1e-3, 1e-4 * x[j])
        y[j] += h
        jac[:, c] = (m.rates(y) - f0)[free] / h
    return float(np.linalg.eigvals(jac).real.max()), float(x[d_rows].sum())


def critical(m, k, lo=10.0, hi=1.0e8, steps=22):
    if growth_rate(m, hi, k)[0] <= 0:
        return hi, False
    if growth_rate(m, lo, k)[0] > 0:
        return lo, False
    for _ in range(steps):
        mid = math.sqrt(lo * hi)
        if growth_rate(m, mid, k)[0] > 0:
            hi = mid
        else:
            lo = mid
    return math.sqrt(lo * hi), True


def main():
    rows = []
    for bin_km in (10.0, 50.0):
        h_edges = np.arange(300.0, 900.0 + 1e-9, bin_km)
        k = int(np.searchsorted(h_edges, 700.0, side="right") - 1)
        for v in (7.5, 10.0):
            for name, mass, area, lewis in CASES:
                m = build(mass, area, h_edges, v)
                n_crit, ok = critical(m, k)
                dead = growth_rate(m, n_crit, k)[1]
                rows.append({"bin_km": bin_km, "v_kms": v, "satellite": name, "mass_kg": mass, "area_m2": area,
                             "critical_number": n_crit, "bracketed": ok, "dead_in_orbit": dead, "lewis": lewis})
                print(f"bins {bin_km:4.0f} km, {v:4.1f} km/s, {name:13s}: critical number {n_crit:10,.0f}"
                      f"{'' if ok else ' (not bracketed)'} with {dead:6.0f} dead in orbit; Lewis {lewis:,}; "
                      f"ratio {n_crit / lewis:.2f}", flush=True)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "benchmark_lewis.json").write_text(json.dumps({"altitude_km": 700, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
