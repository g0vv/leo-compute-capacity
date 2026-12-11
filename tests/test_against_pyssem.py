"""leocc.core with rules="pyssem" must give the same derivatives as MOCAT-pySSEM itself.

Part 1: the equations. pySSEM is built for a small set of species with the integrated fragment
tables in place of its random sampler, and both right-hand sides are evaluated on random
populations.

Part 2: the fragment tables. pySSEM's own random sampler is run many times for one collision
and its mean is compared with the integrated table.

Needs pySSEM (see requirements.txt). Takes about a minute.
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc import pyssem_ref
from leocc.core import Model, Obj
from leocc.sbm import FragmentTables, collision_mass

LO, HI, NSH = 300, 1100, 8
SAT = dict(mass=2333.3, radius=12.88, life=5.0, pmd=0.9, alpha=0.2, alpha_active=0.1)
DEBRIS = [(0.00141372, 0.005), (0.03, 0.02), (0.5, 0.06), (20.0, 0.3), (SAT["mass"], SAT["radius"])]


def equations():
    species = [pyssem_ref.active("S", **SAT), pyssem_ref.debris([m for m, _ in DEBRIS], [r for _, r in DEBRIS])]
    t0 = time.time()
    P, f_ref = pyssem_ref.build(species, LO, HI, NSH)
    print(f"pySSEM built in {time.time() - t0:.0f} s")
    order = [s for group in P.species.values() for s in group]
    debris = sorted((s for s in order if not s.active), key=lambda s: s.mass)
    edges = np.unique([e for s in debris for e in (s.mass_lb, s.mass_ub)])
    objs = []
    for s in order:
        if s.active:
            objs.append(Obj(s.sym_name, s.mass, s.radius, active=True, maneuverable=True, life=s.deltat, pmd=s.Pm,
                            alpha=s.alpha, alpha_active=s.alpha_active, drag=False, trackable=bool(s.trackable),
                            derelict=s.pmd_linked_species.sym_name))
        else:
            objs.append(Obj(s.sym_name, s.mass, s.radius, frag_class=True, trackable=bool(s.trackable)))
    ours = Model(objs, P.R0_km, frag_edges_kg=edges, rules="pyssem", am_model="blend",
                 v_rate_kms=np.asarray(P.v_imp_all, dtype=float), dv_energy_kms=10.0)
    rng = np.random.default_rng(1)
    worst = 0.0
    for trial in range(5):
        y = 10.0 ** rng.uniform(0.0, 4.5, size=ours.n_state)
        a, b = f_ref(y), ours.rates(y)
        scale = np.maximum(np.abs(a), np.abs(b)).max()
        err = np.abs(a - b).max() / scale
        worst = max(worst, err)
        per_species = np.abs(a - b).reshape(len(objs), NSH).max(axis=1) / scale
        print(f"trial {trial}: largest difference {err:.2e} of the largest derivative; by species "
              + ", ".join(f"{o.name} {v:.1e}" for o, v in zip(objs, per_species)))
    assert worst < 1e-9, worst
    print("equations agree")


def fragments(n_runs=40):
    from pyssem.utils.collisions.NASA_SBM_Evolve import evolve_bins_circular
    edges = np.array([0.0, 0.0157, 0.265, 10.25, 100000.0])
    r0 = np.linspace(LO, HI, NSH + 1)
    dv_bin = abs(np.median(np.diff(np.sqrt(398600.4418 / (6378.1 + r0)) * 1000.0)))
    tabs = FragmentTables(edges, lc=0.01, dv_bin_ms=dv_bin, n_offsets=NSH - 1, shift=0.5, am_model="blend")
    np.random.seed(3)
    import random
    random.seed(3)
    for m1, m2, r1, r2 in ((60.0, 40.0, 0.5, 0.4), (300.0, 0.03, 1.0, 0.02)):
        m_param, cat = collision_mass(m1, m2, 10.0)
        want_n, want_alt = tabs.counts(m_param, min(1.0, 2 * r1)), tabs.table(m_param, min(1.0, 2 * r1)).T
        got_n, got_alt = np.zeros_like(want_n), np.zeros_like(want_alt)
        for _ in range(n_runs):
            nums, _, _, alt, _ = evolve_bins_circular(m1, m2, r1, r2, 10, 10, [], edges, [], 0.01, 0, [], True, NSH, r0)
            got_n += nums / n_runs
            got_alt += alt / n_runs
        print(f"collision {m1} kg + {m2} kg, catastrophic={cat}")
        print("  fragments per class  sampled:", np.round(got_n, 2), " integrated:", np.round(want_n, 2))
        rel = np.abs(got_n - want_n) / np.maximum(want_n, 1e-9)
        tol = 4.0 / np.sqrt(np.maximum(want_n * 20 * n_runs, 1.0)) + 0.01      # sampling error plus 1%
        assert np.all((rel < tol) | (want_n < 0.05)), (rel, tol)
        stay_s, stay_i = got_alt.sum(axis=1) / got_alt.sum(), want_alt.sum(axis=1) / want_alt.sum()
        print("  share by shell offset sampled:", np.round(stay_s[NSH - 4:NSH + 3], 3))
        print("                     integrated:", np.round(stay_i[NSH - 4:NSH + 3], 3))
        assert np.abs(stay_s - stay_i).max() < 0.01
    print("fragment tables agree")


if __name__ == "__main__":
    fragments()
    equations()
