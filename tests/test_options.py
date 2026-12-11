"""Checks of the options added after the second sweep: air, the fleet's geometry, the exact Jacobian.

Each option left at its default must give the sweep's numbers.
Run: python tests/test_options.py    (about a minute)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc import atmosphere
from leocc.core import density_vallado
from leocc.design import Design
from leocc.scenario import build, run_case

CACHE = {}


def killed_pct(out, year=20):
    lost = out["killed_per_year_small_debris"][year] + out["killed_per_year_tracked_objects"][year]
    return 100.0 * lost / out["fleet"][year]


def model(**kw):
    return build(Design().unit(175.0), **kw)


def test_defaults_give_the_sweep_baseline():
    out = run_case(unit_kw=175.0, total_gw=1.0, model_cache=CACHE)
    assert out["runaway_year"] is None
    assert abs(killed_pct(out) - 0.457) < 0.002, killed_pct(out)


def test_exact_jacobian_changes_nothing():
    a = run_case(unit_kw=175.0, total_gw=10.0, model_cache=CACHE)
    b = run_case(unit_kw=175.0, total_gw=10.0, model_cache=CACHE, exact_jacobian=True)
    x, y = np.array(a["fragments_1_10cm"]), np.array(b["fragments_1_10cm"])
    assert np.max(np.abs(x / y - 1.0)) < 1e-5


def test_jacobian_agrees_with_finite_differences():
    m = model()
    rng = np.random.default_rng(1)
    y = rng.uniform(1.0, 1e3, m.n_state)
    J = m.jacobian(y)
    f0 = m.rates(y)
    for col in rng.choice(m.n_state, 12, replace=False):
        h = 1e-4 * y[col]
        yp = y.copy()
        yp[col] += h
        fd = (m.rates(yp) - f0) / h
        scale = np.max(np.abs(fd)) + 1e-30
        assert np.max(np.abs(J[:, col] - fd)) < 1e-3 * scale, col


def test_table_reproduces_its_own_values():
    h, f, rho = atmosphere._table()
    assert np.allclose(atmosphere.density(h, f[3]), rho[3], rtol=1e-12)
    mid = atmosphere.density(h, 0.5 * (f[3] + f[4]))
    assert np.all((mid > np.minimum(rho[3], rho[4])) & (mid < np.maximum(rho[3], rho[4])))


def test_the_sweeps_profile_is_a_fairly_active_sun():
    # Vallado's static profile lies between NRLMSISE-00 at F10.7 = 110 and 150 from 400 to 1,000 km
    h = np.arange(400.0, 1001.0, 100.0)
    v = density_vallado(h)
    assert np.all(v > atmosphere.density(h, 110.0)) and np.all(v < atmosphere.density(h, 150.0))


def test_cycle_stays_between_quiet_and_active():
    t = np.linspace(0.0, 22.0, 400)
    f = atmosphere.cycle_f107(t)
    assert abs(f.min() - atmosphere.F_QUIET) < 0.1 and abs(f.max() - atmosphere.F_ACTIVE) < 0.1
    assert abs(atmosphere.cycle_f107(0.0) - atmosphere.cycle_f107(atmosphere.PERIOD_YR)) < 1e-9


def test_cycle_drag_matches_the_operator_at_one_moment():
    m = model(atmosphere="cycle")
    rng = np.random.default_rng(2)
    y = rng.uniform(1.0, 1e3, m.n_state)
    for t in (0.0, 3.5, 9.0):
        direct = m._drag_operator(m._rho_at(t)) @ y
        assert np.allclose(m._drag_cycle(y.reshape(-1, m.n_shells), t).reshape(-1), direct, rtol=1e-10, atol=1e-12)


def test_quiet_air_keeps_debris_longer():
    quiet = run_case(unit_kw=175.0, total_gw=5.0, atmosphere="msis:70", exact_jacobian=True)
    active = run_case(unit_kw=175.0, total_gw=5.0, atmosphere="msis:150", exact_jacobian=True)
    end = lambda o: o["fragments_1_10cm"][-1] if o["runaway_year"] is None else float("inf")
    assert end(quiet) > end(active)


def test_neutral_geometry_changes_nothing():
    a = run_case(unit_kw=175.0, total_gw=10.0, model_cache=CACHE)
    b = run_case(unit_kw=175.0, total_gw=10.0, fleet_geometry={"density": 1.0, "speed": 10.0})
    x, y = np.array(a["fragments_1_10cm"]), np.array(b["fragments_1_10cm"])
    assert np.max(np.abs(x / y - 1.0)) < 1e-6


def test_denser_flux_costs_more_satellites():
    a = run_case(unit_kw=175.0, total_gw=1.0, model_cache=CACHE)
    b = run_case(unit_kw=175.0, total_gw=1.0, fleet_geometry={"density": 1.35, "speed": 10.0})
    assert abs(killed_pct(b) / killed_pct(a) - 1.35) < 0.02


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name, flush=True)
