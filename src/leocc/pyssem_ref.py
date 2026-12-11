"""MOCAT-pySSEM as the reference: build its equations for a set of species so that
`leocc.core` can be checked against them. Not used to produce results.

Two things are replaced in pySSEM for the comparison:
  - its loader of the reference population (the file it downloads is no longer served);
  - optionally its random fragment sampler, by the integrated tables of `leocc.sbm`, so that
    the comparison of the equations is exact instead of statistical.
"""
from __future__ import annotations

import contextlib
import io
import math

import numpy as np
import pandas as pd
import sympy as sp

from .sbm import FragmentTables, collision_mass


def _no_reference_population(self, baseline=False, launch_file=None):
    self.x0 = pd.DataFrame(0.0, index=range(self.n_shells), columns=self.species_names)
    self.FLM_steps = None


_TABLES = {}


def integrated_evolve_bins(m1, m2, r1, r2, dv1, dv2, binC, binE, binW, LBdiam, _a, _b,
                           fragment_spreading=False, n_shells=0, R02=None):
    """Same arguments and return value as pySSEM's `evolve_bins_circular`, expected values."""
    edges = np.sort(np.asarray(binE, dtype=float))
    key = (tuple(edges), float(LBdiam), int(n_shells), tuple(np.asarray(R02, dtype=float)))
    if key not in _TABLES:
        dv_bin = abs(np.median(np.diff(np.sqrt(398600.4418 / (6378.1 + np.asarray(R02, dtype=float))) * 1000.0)))
        _TABLES[key] = FragmentTables(edges, lc=LBdiam, dv_bin_ms=dv_bin, n_offsets=n_shells - 1,
                                      shift=0.5, am_model="blend")
    tabs = _TABLES[key]
    if m1 < m2:
        m1, m2, r1, r2 = m2, m1, r2, r1
    m_param, cat = collision_mass(m1, m2, dv1)
    d_max = min(1.0, 2 * r1)
    if d_max <= LBdiam:
        return np.zeros(len(edges) - 1)
    return tabs.counts(m_param, d_max), int(cat), [], tabs.table(m_param, d_max).T, None


def active(name, mass, radius, life, pmd, alpha, alpha_active):
    return {"sym_name": name, "Cd": 2.2, "mass": float(mass), "radius": float(radius),
            "A": "Calculated based on radius", "active": True, "maneuverable": True, "trackable": True,
            "deltat": float(life), "Pm": float(pmd), "alpha": alpha, "alpha_active": alpha_active,
            "RBflag": 0, "slotted": False, "slotting_effectiveness": 0, "drag_effected": False,
            "launch_func": "launch_func_null", "pmd_func": "pmd_func_sat", "drag_func": "drag_func_exp"}


def debris(masses, radii, name="N"):
    return {"sym_name": name, "Cd": 2.2, "mass": [float(m) for m in masses], "radius": [float(r) for r in radii],
            "A": [math.pi * r * r for r in radii], "active": False, "maneuverable": False, "trackable": False,
            "deltat": None, "Pm": 0, "alpha": 0, "alpha_active": 0, "RBflag": 0, "slotting_effectiveness": 1,
            "drag_effected": True, "launch_func": "launch_func_null", "pmd_func": "pmd_func_derelict",
            "drag_func": "drag_func_exp"}


def build(species, min_alt_km, max_alt_km, n_shells, lc_m=0.01, integrated_fragments=True, quiet=True):
    """Return pySSEM's scenario properties and its right-hand side f(state) in pySSEM's order."""
    from pyssem.model import Model
    from pyssem.utils.simulation.scen_properties import ScenarioProperties
    import pyssem.utils.collisions.collisions as coll

    ScenarioProperties.initial_pop_and_launch = _no_reference_population
    original = coll.evolve_bins_circular
    if integrated_fragments:
        coll.evolve_bins_circular = integrated_evolve_bins
    sink = io.StringIO()
    try:
        with contextlib.redirect_stdout(sink if quiet else None), contextlib.redirect_stderr(sink if quiet else None):
            model = Model(start_date="01/01/2027", simulation_duration=100, steps=101,
                          min_altitude=int(min_alt_km), max_altitude=int(max_alt_km), n_shells=int(n_shells),
                          launch_function="Constant", integrator="BDF", density_model="static_exp_dens_func",
                          LC=lc_m, v_imp=10.0, fragment_spreading=True, parallel_processing=False,
                          baseline=True, indicator_variables=None, launch_scenario=None)
            model.configure_species(species)
            P = model.scenario_properties
            P.build_model()
    finally:
        coll.evolve_bins_circular = original
    eqs = P.store_equations
    flat = [eqs[i, j] for j in range(eqs.cols) for i in range(eqs.rows)]
    f = sp.lambdify(P.all_symbolic_vars, flat, "numpy", cse=True)
    return P, (lambda y: np.asarray(f(*y), dtype=float))
