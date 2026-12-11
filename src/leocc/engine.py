"""A thin layer over MOCAT-pySSEM (MIT ARCLab) for fleets of compute satellites.

What pySSEM supplies (unchanged): the source-sink equations per altitude shell, the collision
rates between species, the NASA Standard Breakup Model fragment tables with fragment spreading
between shells, drag decay and post-mission disposal.

What this layer adds:
  1. Its own starting population and launches. pySSEM's reference launch file is fetched from
     a shared drive that no longer serves it, so `initial_pop_and_launch` is replaced; the
     population comes from GCAT and ESA's Space Environment Report instead.
  2. A lethal share of the cross-section. In pySSEM every hit removes the satellite. A compute
     satellite is mostly thin solar array: a 1-10 cm object that crosses the array does not
     end it. Here only `lethal_fraction` of the hits by untrackable debris disable the
     satellite, and a disabled satellite stays in orbit as a derelict of the same mass and
     size (pySSEM removes it).
  3. Fleets held at a target size, so the launches needed to replace losses are an output.

State order follows pySSEM: species-major, shell-minor (index = species * n_shells + shell).
"""
from __future__ import annotations

import contextlib
import io
import math

import numpy as np
import pandas as pd
import sympy as sp
from scipy.integrate import solve_ivp

from pyssem.model import Model
from pyssem.utils.simulation.scen_properties import ScenarioProperties

TRACKABLE_RADIUS_M = 0.05   # pySSEM's own threshold: objects of 10 cm and more are trackable


def _no_reference_population(self, baseline=False, launch_file=None):
    """Replacement for pySSEM's loader: start empty, the caller sets population and launches."""
    self.x0 = pd.DataFrame(0.0, index=range(self.n_shells), columns=self.species_names)
    self.FLM_steps = None


ScenarioProperties.initial_pop_and_launch = _no_reference_population


def active_species(name, mass_kg, radius_m, life_yr, pmd_success, alpha=0.01, alpha_active=0.001):
    return {
        "sym_name": name, "Cd": 2.2, "mass": float(mass_kg), "radius": float(radius_m),
        "A": "Calculated based on radius", "active": True, "maneuverable": True, "trackable": True,
        "deltat": float(life_yr), "Pm": float(pmd_success), "alpha": alpha, "alpha_active": alpha_active,
        "RBflag": 0, "slotted": False, "slotting_effectiveness": 0, "drag_effected": False,
        "launch_func": "launch_func_null", "pmd_func": "pmd_func_sat", "drag_func": "drag_func_exp",
    }


def debris_species(masses_kg, radii_m, name="N"):
    return {
        "sym_name": name, "Cd": 2.2, "mass": [float(m) for m in masses_kg], "radius": [float(r) for r in radii_m],
        "A": [math.pi * r * r for r in radii_m], "active": False, "maneuverable": False, "trackable": False,
        "deltat": None, "Pm": 0, "alpha": 0, "alpha_active": 0, "RBflag": 0, "slotting_effectiveness": 1,
        "drag_effected": True, "launch_func": "launch_func_null", "pmd_func": "pmd_func_derelict",
        "drag_func": "drag_func_exp",
    }


def rocket_body_species(mass_kg, radius_m, name="B"):
    return {
        "sym_name": name, "Cd": 2.2, "mass": float(mass_kg), "radius": float(radius_m),
        "A": "Calculated based on radius", "active": False, "maneuverable": False, "trackable": True,
        "deltat": None, "Pm": 0, "alpha": 0, "alpha_active": 0, "RBflag": 1, "slotting_effectiveness": 1,
        "drag_effected": True, "launch_func": "launch_func_null", "pmd_func": "pmd_func_none",
        "drag_func": "drag_func_exp",
    }


class Engine:
    """pySSEM equations for one set of species, ready to integrate with any population."""

    def __init__(self, species, min_alt_km=300, max_alt_km=1100, n_shells=16, lethal_fraction=None,
                 lc_m=0.01, v_imp_kms=10.0, quiet=True):
        self.lethal_fraction = dict(lethal_fraction or {})
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink if quiet else None), contextlib.redirect_stderr(sink if quiet else None):
            self.model = Model(
                start_date="01/01/2027", simulation_duration=100, steps=101,
                min_altitude=int(min_alt_km), max_altitude=int(max_alt_km), n_shells=int(n_shells),
                launch_function="Constant", integrator="BDF", density_model="static_exp_dens_func",
                LC=lc_m, v_imp=v_imp_kms, fragment_spreading=True, parallel_processing=False,
                baseline=True, indicator_variables=None, launch_scenario=None,
            )
            self.model.configure_species(species)
            P = self.model.scenario_properties
            self.n_shells = P.n_shells
            self.h_mid = np.asarray(P.HMid, dtype=float)
            self.h_edges = np.asarray(P.R0_km, dtype=float)
            self.all_species = [s for group in P.species.values() for s in group]
            self.names = [s.sym_name for s in self.all_species]
            self.idx = {n: i for i, n in enumerate(self.names)}
            self.derelict_of = {}
            for s in self.all_species:
                for linked in getattr(s, "pmd_linked_species", None) or [] if not s.active else []:
                    self.derelict_of[linked.sym_name] = s.sym_name
            self._apply_lethal_fraction(P)
            P.build_model()
            eqs = P.store_equations
        flat = [eqs[i, j] for j in range(eqs.cols) for i in range(eqs.rows)]
        self._f = sp.lambdify(P.all_symbolic_vars, flat, "numpy", cse=True)
        self.n_state = len(flat)
        self.mass = {s.sym_name: float(s.mass) for s in self.all_species}
        self.radius = {s.sym_name: float(s.radius) for s in self.all_species}
        self.trackable = {s.sym_name: bool(s.radius >= TRACKABLE_RADIUS_M) for s in self.all_species}

    # -- the one change to pySSEM's physics -------------------------------------------------
    def _apply_lethal_fraction(self, P):
        """Hits by untrackable debris disable only `lethal_fraction` of the satellites they hit,
        and a disabled satellite becomes a derelict instead of vanishing."""
        self.rewritten_pairs = []
        for pair in P.collision_pairs:
            for sat, other in ((pair.species1, pair.species2), (pair.species2, pair.species1)):
                f = self.lethal_fraction.get(sat.sym_name)
                if f is None or not sat.active or other.active or other.radius >= TRACKABLE_RADIUS_M:
                    continue
                der = self.derelict_of.get(sat.sym_name)
                if der is None:
                    raise ValueError(f"no derelict class for {sat.sym_name}")
                i_sat, i_der = self.idx[sat.sym_name], self.idx[der]
                loss = pair.eqs[:, i_sat]            # negative: -phi * sat * debris
                pair.eqs[:, i_sat] = f * loss
                pair.eqs[:, i_der] = pair.eqs[:, i_der] - f * loss
                self.rewritten_pairs.append((sat.sym_name, other.sym_name))

    # -- integration ----------------------------------------------------------------------
    def zeros(self):
        return np.zeros(self.n_state)

    def sl(self, name):
        i = self.idx[name]
        return slice(i * self.n_shells, (i + 1) * self.n_shells)

    def rates(self, state):
        return np.asarray(self._f(*state), dtype=float)

    def run(self, x0, years, fleets=None, steps_per_year=1, rtol=1e-4, atol=1e-2):
        """Integrate. `fleets` maps an active species to a function target(t) -> array per shell;
        each fleet is launched to stay at its target: launches = planned retirements
        + replacement of losses (relaxation over `tau` years)."""
        fleets = fleets or {}
        tau = 0.25
        life = {n: float(next(s.deltat for s in self.all_species if s.sym_name == n)) for n in fleets}

        def launch(t, y):
            out = np.zeros_like(y)
            for name, target in fleets.items():
                sl = self.sl(name)
                tgt = np.asarray(target(t), dtype=float)
                out[sl] = np.maximum(0.0, tgt / life[name] + (tgt - y[sl]) / tau)
            return out

        def rhs(t, y):
            y = np.maximum(y, 0.0)
            return self.rates(y) + launch(t, y)

        t_eval = np.linspace(0.0, years, int(round(years * steps_per_year)) + 1)
        sol = solve_ivp(rhs, (0.0, float(years)), np.asarray(x0, dtype=float), method="BDF",
                        t_eval=t_eval, rtol=rtol, atol=atol)
        if not sol.success:
            raise RuntimeError(sol.message)
        y = np.maximum(sol.y, 0.0)
        launches = np.array([launch(t, y[:, k]) for k, t in enumerate(sol.t)]).T
        return Result(self, sol.t, y, launches, {n: life[n] for n in fleets})


class Result:
    def __init__(self, engine, t, y, launches, life):
        self.e, self.t, self.y, self.launches, self.life = engine, t, y, launches, life

    def species(self, name):
        """Population of one species, array [shell, time]."""
        return self.y[self.e.sl(name)]

    def total(self, names):
        return sum(self.species(n).sum(axis=0) for n in names)

    def launched_per_year(self, name):
        return self.launches[self.e.sl(name)].sum(axis=0)
