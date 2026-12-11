"""One scenario: today's LEO plus a fleet of compute satellites held at a given total power."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .design import Design
from .engine import Engine, active_species, debris_species, rocket_body_species

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "data" / "reference"

# Debris classes (mass kg, radius m). The first two are the lethal untrackable sizes (1-10 cm).
FRAGMENTS = [(0.00141372, 0.005), (0.03, 0.02), (0.5, 0.06), (20.0, 0.3)]
DEAD_PAYLOAD = (300.0, 1.0)        # catalogue payloads no longer active (GCAT medians 50-900 kg)
ROCKET_BODY = (1400.0, 2.0)        # GCAT median 1000-1600 kg
# Today's active satellites, three quarters of them Starlinks: values ESA DISCOS gives for a
# Starlink, as used by Lewis (2026)
BACKGROUND_ACTIVE = {"mass_kg": 575.0, "radius_m": (36.964 / np.pi) ** 0.5, "life_yr": 5.0, "pmd": 0.99}
SMALL_SHARE_1CM = 0.79             # share of 1-10 cm objects below 2.5 cm for N(>L) ~ L^-1.6


def background(h_edges):
    """Today's population per shell from GCAT (10 cm and more) and ESA (1-10 cm)."""
    tab = pd.read_csv(REF / "background_shells.csv", comment="#")
    if not np.allclose(tab["h_lo_km"].values, h_edges[:-1]):
        raise ValueError("background_shells.csv does not match the engine's shells; rebuild it")
    esa = json.loads((REF / "esa_small_debris_profile_2026.json").read_text())["rows"]
    small = np.zeros(len(h_edges) - 1)
    for r in esa:
        k = np.searchsorted(h_edges, r["h"], side="right") - 1
        if 0 <= k < len(small):
            small[k] += r["esaSmall"]
    return tab, small


def run_case(unit_kw=175.0, total_gw=1.0, shell_km=575.0, life_yr=5.0, pmd=0.99, design: Design | None = None,
             years=50, ramp_yr=5.0, alpha=0.01, alpha_active=0.001, envelope=None, engine_cache=None, quiet=True):
    """Hold `total_gw` of compute in one shell with units of `unit_kw`; return the time series.

    `envelope`: optional dict(mass_kg, mean_xs_m2, lethal_m2) to use filed numbers directly.
    """
    design = design or Design()
    u = design.unit(unit_kw)
    if envelope:
        u = dict(u, mass_kg=envelope["mass_kg"], mean_xs_m2=envelope["mean_xs_m2"],
                 radius_m=(envelope["mean_xs_m2"] / np.pi) ** 0.5, lethal_m2=envelope["lethal_m2"],
                 lethal_fraction=envelope["lethal_m2"] / envelope["mean_xs_m2"])
    n_units = total_gw * 1e6 / unit_kw

    bg = BACKGROUND_ACTIVE
    classes = sorted(set(FRAGMENTS + [DEAD_PAYLOAD, (bg["mass_kg"], bg["radius_m"]), (u["mass_kg"], u["radius_m"])]))
    masses = [m for m, _ in classes]
    if len(set(masses)) != len(masses):
        raise ValueError("two debris classes share a mass")
    species = [
        active_species("S", u["mass_kg"], u["radius_m"], life_yr, pmd, alpha, alpha_active),
        active_species("A", bg["mass_kg"], bg["radius_m"], bg["life_yr"], bg["pmd"], alpha, alpha_active),
        rocket_body_species(*ROCKET_BODY),
        debris_species(masses, [r for _, r in classes]),
    ]
    key = (round(u["mass_kg"], 3), round(u["radius_m"], 4), round(u["lethal_fraction"], 5), life_yr, pmd, alpha, alpha_active)
    if engine_cache is not None and key in engine_cache:
        eng = engine_cache[key]
    else:
        eng = Engine(species, lethal_fraction={"S": u["lethal_fraction"]}, quiet=quiet)
        if engine_cache is not None:
            engine_cache[key] = eng

    def deb(mass):
        return next(n for n in eng.names if n.startswith("N_") and abs(eng.mass[n] - mass) < 1e-9 * max(1.0, mass))

    tab, small = background(eng.h_edges)
    x0 = eng.zeros()
    x0[eng.sl("A")] = tab["n_active"].values
    x0[eng.sl("B")] = tab["n_rocket"].values
    x0[eng.sl(deb(DEAD_PAYLOAD[0]))] = tab["n_payload"].values
    x0[eng.sl(deb(0.5))] = tab["n_debris"].values
    x0[eng.sl(deb(FRAGMENTS[0][0]))] = SMALL_SHARE_1CM * small
    x0[eng.sl(deb(FRAGMENTS[1][0]))] = (1 - SMALL_SHARE_1CM) * small

    k = int(np.searchsorted(eng.h_edges, shell_km, side="right") - 1)
    fleet = np.zeros(eng.n_shells)
    fleet[k] = n_units
    a_now = tab["n_active"].values.astype(float)
    res = eng.run(x0, years, fleets={
        "S": lambda t: fleet * min(1.0, t / ramp_yr) if ramp_yr > 0 else fleet,
        "A": lambda t: a_now,
    })

    lethal = [deb(FRAGMENTS[0][0]), deb(FRAGMENTS[1][0])]
    trackable_frag = [deb(0.5), deb(20.0)]
    der_s, der_a = eng.derelict_of["S"], eng.derelict_of["A"]
    s = res.species("S").sum(axis=0)
    launched = res.launched_per_year("S")
    planned = fleet.sum() * np.minimum(1.0, res.t / ramp_yr) / life_yr if ramp_yr > 0 else np.full_like(res.t, fleet.sum() / life_yr)
    return {
        "inputs": {"unit_kw": unit_kw, "total_gw": total_gw, "shell_km": shell_km, "life_yr": life_yr, "pmd": pmd,
                   "alpha": alpha, "alpha_active": alpha_active, "years": years, "ramp_yr": ramp_yr,
                   "design": design.as_dict(), "envelope": envelope},
        "unit": u, "n_units": n_units, "shell_index": k, "h_mid_km": eng.h_mid.tolist(),
        "t": res.t.tolist(),
        "fleet": s.tolist(),
        "fleet_derelicts": res.species(der_s).sum(axis=0).tolist(),
        "launched_per_year": launched.tolist(),
        "lost_per_year": np.maximum(0.0, launched - planned).tolist(),
        "lethal_small": res.total(lethal).tolist(),
        "fragments_10cm": res.total(trackable_frag).tolist(),
        "other_derelicts": (res.total([deb(DEAD_PAYLOAD[0]), der_a, "B"])).tolist(),
        "fragments_10cm_by_shell_end": sum(res.species(n)[:, -1] for n in trackable_frag).tolist(),
        "lethal_small_by_shell_end": sum(res.species(n)[:, -1] for n in lethal).tolist(),
        "rewritten_pairs": eng.rewritten_pairs,
    }
