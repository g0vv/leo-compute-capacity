"""One scenario: today's low Earth orbit plus a fleet of compute satellites held at a given power."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from .core import Model, Obj
from .design import Design
from .sbm import FragmentTables

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "data" / "reference"

H_EDGES = np.arange(300.0, 1100.0 + 1e-9, 50.0)
# Fragment classes by mass [kg]. The first two are the untracked sizes (about 1-10 cm).
# The lightest piece followed weighs 1.47 g, the mass of a 1 cm object in ESA's MASTER model, which
# is where the starting count of 1-10 cm objects comes from. A 1 cm fragment of the NASA breakup
# model weighs 0.11 g; counting those as well would set new debris against a start that leaves them out.
LETHAL_KG = 0.00147
FRAG_EDGES = [LETHAL_KG, 0.005, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 1.0e9]
TRACKED_FROM_KG = 0.05            # a fragment of 10 cm weighs about 25-90 g in the breakup model
DEAD_PAYLOAD = (300.0, 1.0)       # catalogue payloads no longer active (GCAT medians 50-900 kg)
ROCKET_BODY = (1400.0, 2.0)       # GCAT median 1000-1600 kg
# Today's active satellites, three quarters of them Starlinks: the mass ESA DISCOS gives for a Starlink,
# as used by Lewis (2026); 5-year life, 99% disposal as in Lewis (2026). They are compact objects in the
# model, so their size is the part where a hit counts: the bus. With the whole mean cross-section
# (36.964 m2, mostly solar array) the model predicts 23 Starlinks lost to debris in the 17,750
# satellite-years of 2025-2026. None was attributed to debris in those reports. The bus is 9.5% of the
# flat area of a Starlink V2 mini (11.07 of 116.03 m2).
ACTIVE_MEAN_AREA_M2 = 36.964
ACTIVE_BUS_SHARE = 11.07 / (11.07 + 104.96)
BACKGROUND_ACTIVE = {"mass": 575.0, "radius": math.sqrt(ACTIVE_BUS_SHARE * ACTIVE_MEAN_AREA_M2 / math.pi),
                     "life": 5.0, "pmd": 0.99}
AVOID = {"alpha": 0.01, "alpha_active": 0.01}   # Lewis (2026): manoeuvres leave 1% of the collision rate
# Share of tracked-size fragments under 10 kg that is in the catalogue and can be avoided. Jing (2026)
# brackets it at 0.50-0.95; GCAT holds 77% of the 10 cm population of ESA's MASTER reference at 300-1100 km.
CATALOGUED = 0.8
CATALOGUED_BELOW_KG = 10.0

_cache = {}


def fragment_classes(am_model="nasa"):
    """Mean mass, radius and share of each class among fresh fragments (1-10 cm and 10 cm+)."""
    key = ("classes", am_model)
    if key not in _cache:
        t = FragmentTables(FRAG_EDGES, am_model=am_model)
        mass, area, _ = t.class_means()
        tracked = np.array(FRAG_EDGES[:-1]) >= TRACKED_FROM_KG
        _, _, n_small = t.class_means(d_lo=0.01, d_hi=0.1)
        _, _, n_large = t.class_means(d_lo=0.1, d_hi=1.0)
        n_small, n_large = np.where(tracked, 0.0, n_small), np.where(tracked, n_large, 0.0)
        _cache[key] = {"mass": mass, "radius": np.sqrt(area / math.pi), "tracked": tracked,
                       "share_small": n_small / n_small.sum(), "share_large": n_large / n_large.sum()}
    return _cache[key]


def background():
    """Today's population per shell: GCAT (catalogued objects) and ESA (1-10 cm)."""
    if "bg" not in _cache:
        tab = pd.read_csv(REF / "background_shells.csv", comment="#")
        if not np.allclose(tab["h_lo_km"].values, H_EDGES[:-1]):
            raise ValueError("background_shells.csv does not match the shells; rebuild it")
        esa = json.loads((REF / "esa_small_debris_profile_2026.json").read_text())["rows"]
        small, large = np.zeros(len(H_EDGES) - 1), np.zeros(len(H_EDGES) - 1)
        for r in esa:
            k = np.searchsorted(H_EDGES, r["h"], side="right") - 1
            if 0 <= k < len(small):
                small[k] += r["esaSmall"]
                large[k] += r["esa10nm"]
        _cache["bg"] = (tab, small, large)
    return _cache["bg"]


def build(unit: dict | None, life_yr=5.0, pmd=0.99, v_rel_kms=10.0, am_model="nasa", avoid=None,
          plate_rule="momentum", catalogued=CATALOGUED, strip=0.01, momentum="whole", v_fleet_kms=None,
          yield_factor=1.0, catalogued_below_kg=CATALOGUED_BELOW_KG, frag_spread="circular",
          atmosphere="vallado", fleet_geometry=None):
    """The model for one kind of compute satellite (`unit` from Design.unit; None = no fleet)."""
    avoid = avoid or AVOID
    fc = fragment_classes(am_model)
    objs = []
    if unit:
        geom = dict(mass=unit["mass_kg"], radius=unit["radius_m"], body_radius=unit["body_radius_m"],
                    plate_kg_m2=unit["plate_kg_m2"], plate_mass=unit["plate_mass_kg"])
        objs.append(Obj("S", active=True, maneuverable=True, life=life_yr, pmd=pmd, derelict="D", drag=False,
                        plate_lethal_share=unit["plate_lethal_share"],
                        plate_dead_share=unit.get("plate_dead_share", 1.0),
                        body_dead_share=unit.get("body_dead_share", 1.0), group="fleet", **avoid, **geom))
        objs.append(Obj("D", group="fleet", **geom))
    bg = BACKGROUND_ACTIVE
    objs.append(Obj("A", bg["mass"], bg["radius"], active=True, maneuverable=True, life=bg["life"], pmd=bg["pmd"],
                    derelict="AD", drag=False, group="other", **avoid))
    objs.append(Obj("AD", bg["mass"], bg["radius"], group="other"))
    objs.append(Obj("P", *DEAD_PAYLOAD, group="other"))
    objs.append(Obj("B", *ROCKET_BODY, group="other"))
    for c in range(len(FRAG_EDGES) - 1):
        objs.append(Obj(f"F{c + 1}", float(fc["mass"][c]), float(fc["radius"][c]), frag_class=True,
                        trackable=bool(fc["tracked"][c]), group="fragment",
                        catalogued=catalogued if FRAG_EDGES[c + 1] <= catalogued_below_kg else 1.0))
    return Model(objs, H_EDGES, frag_edges_kg=FRAG_EDGES, rules="components", v_rel_kms=v_rel_kms,
                 am_model=am_model, plate_rule=plate_rule, strip=strip, momentum=momentum,
                 v_fleet_kms=v_fleet_kms, yield_factor=yield_factor, frag_spread=frag_spread,
                 atmosphere=atmosphere, fleet_geometry=fleet_geometry)


def initial_state(m: Model, am_model="nasa"):
    tab, small, large = background()
    fc = fragment_classes(am_model)
    # fragments of 10 cm and more: ESA's population less the intact objects, never below the catalogue
    tracked = np.maximum(large - tab["n_payload"].values - tab["n_rocket"].values, tab["n_debris"].values)
    x0 = m.zeros()
    x0[m.sl("A")] = tab["n_active"].values
    x0[m.sl("B")] = tab["n_rocket"].values
    x0[m.sl("P")] = tab["n_payload"].values
    for c in range(len(FRAG_EDGES) - 1):
        x0[m.sl(f"F{c + 1}")] = fc["share_small"][c] * small + fc["share_large"][c] * tracked
    return x0


def run_case(unit_kw=175.0, total_gw=1.0, shell_km=575.0, life_yr=5.0, pmd=0.99, design: Design | None = None,
             years=50, ramp_yr=5.0, v_rel_kms=10.0, am_model="nasa", avoid=None, plate_rule="momentum",
             catalogued=CATALOGUED, strip=0.01, momentum="whole", v_fleet_kms=None, yield_factor=1.0,
             sources="steady", model_cache=None, catalogued_below_kg=CATALOGUED_BELOW_KG,
             runaway_factor=30.0, split=None, frag_spread="circular", atmosphere="vallado",
             fleet_geometry=None, others_factor=None, others_add=None, exact_jacobian=False, solver="lsoda"):
    """Hold `total_gw` of compute in one shell with units of `unit_kw`; return yearly series.

    split: [(shell_km, share), ...] spreads the fleet over several shells instead of `shell_km`.
    runaway_factor: the run stops when fragments of 1 cm and more pass this many times today's.
    atmosphere: "vallado" (static, default), "msis:<F10.7>" or "cycle"; see atmosphere.py.
    fleet_geometry: {"density": x, "speed": v} for the fleet against everything else; see core.Model.
    others_factor: today's active satellites of other operators grow to this multiple (a number, or
        one value per shell) over ten years; None keeps them as today.
    others_add: satellites of other operators added per shell over ten years, on top of today's
        (each taken as one of today's typical active satellites).

    sources="steady": balance selected background rates at the initial state and mean drag.
    Populations still evolve, especially when drag changes with the solar cycle.
    sources="none": omit balancing terms. Existing active satellites are still replenished."""
    design = design or Design()
    has_fleet = total_gw > 0
    unit = design.unit(unit_kw) if has_fleet else None
    key = (json.dumps(unit, sort_keys=True), life_yr, pmd, v_rel_kms, am_model, json.dumps(avoid, sort_keys=True),
           plate_rule, catalogued, strip, momentum, v_fleet_kms, yield_factor, catalogued_below_kg, frag_spread,
           atmosphere, json.dumps(fleet_geometry, sort_keys=True))
    if model_cache is not None and key in model_cache:
        m = model_cache[key]
    else:
        m = build(unit, life_yr, pmd, v_rel_kms, am_model, avoid, plate_rule, catalogued, strip, momentum,
                  v_fleet_kms, yield_factor, catalogued_below_kg, frag_spread, atmosphere, fleet_geometry)
        if model_cache is not None:
            model_cache[key] = m
    x0 = initial_state(m, am_model)
    tab = background()[0]
    a_now = tab["n_active"].values.astype(float)
    if others_factor is None and others_add is None:
        fleets = {"A": lambda t: a_now}
    else:
        grown = a_now * np.asarray(1.0 if others_factor is None else others_factor, dtype=float)
        if others_add is not None:
            grown = grown + np.asarray(others_add, dtype=float)
        fleets = {"A": lambda t: a_now + (grown - a_now) * min(1.0, t / 10.0)}
    n_units, k = 0.0, int(np.searchsorted(H_EDGES, shell_km, side="right") - 1)
    if has_fleet:
        n_units = total_gw * 1e6 / unit_kw
        target = np.zeros(m.n_shells)
        if split:
            for km, share in split:
                target[int(np.searchsorted(H_EDGES, km, side="right") - 1)] += n_units * share
        else:
            target[k] = n_units
        fleets["S"] = lambda t: target * (min(1.0, t / ramp_yr) if ramp_yr > 0 else 1.0)
    source = m.steady_source(x0, held=("A",)) if sources == "steady" else None
    res = m.run(x0, years, fleets=fleets, source=source, runaway_factor=runaway_factor,
                exact_jacobian=exact_jacobian,       # same results to nine digits, about three times faster
                solver=solver)                       # "bdf": for runs with a solar cycle, see core.Model.run
    return summarise(m, res, unit, n_units, k, dict(unit_kw=unit_kw, total_gw=total_gw, shell_km=shell_km,
                     life_yr=life_yr, pmd=pmd, years=years, ramp_yr=ramp_yr, v_rel_kms=v_rel_kms,
                     am_model=am_model, avoid=avoid or AVOID, plate_rule=plate_rule, catalogued=catalogued,
                     strip=strip, momentum=momentum, v_fleet_kms=v_fleet_kms, yield_factor=yield_factor,
                     sources=sources, catalogued_below_kg=catalogued_below_kg, runaway_factor=runaway_factor,
                     split=split, frag_spread=frag_spread, atmosphere=atmosphere, fleet_geometry=fleet_geometry,
                     others_factor=(None if others_factor is None else np.asarray(others_factor, dtype=float).tolist()),
                     others_add=(None if others_add is None else np.asarray(others_add, dtype=float).tolist()),
                     design=design.as_dict()))


def summarise(m: Model, res, unit, n_units, k, inputs):
    names = m.names
    track = [i for i in m.frag_idx if m.objs[i].trackable]
    small = [i for i in m.frag_idx if not m.objs[i].trackable]
    tcol = [m.frag_idx.index(i) for i in track]
    scol = [m.frag_idx.index(i) for i in small]
    by_shell = res.event_rates_by_shell()                           # [event, shell, time]
    rates = by_shell.sum(axis=1)                                    # [event, time]
    fleet_ids = {m.idx[n] for n in ("S", "D") if n in m.idx}
    is_fleet = np.array([(e.i in fleet_ids) or (e.j in fleet_ids) for e in m.events])
    # fragments that stay in orbit (those a crossing sends into re-entry are not counted as made)
    made_track = np.einsum("est,es->et", by_shell, m.frag_kept[:, :, tcol].sum(axis=2))
    made_small = np.einsum("est,es->et", by_shell, m.frag_kept[:, :, scol].sum(axis=2))
    out = {
        "inputs": inputs, "unit": unit, "n_units": n_units, "shell_index": k, "runaway_year": res.runaway_year,
        "h_mid_km": m.h_mid.tolist(), "t": res.t.tolist(),
        "fragments_10cm": res.total([names[i] for i in track]).tolist(),
        "fragments_1_10cm": res.total([names[i] for i in small]).tolist(),
        "fragments_10cm_by_shell_end": sum(res.pop(names[i])[:, -1] for i in track).tolist(),
        "fragments_1_10cm_by_shell_end": sum(res.pop(names[i])[:, -1] for i in small).tolist(),
        "intact_derelicts": res.total([n for n in ("AD", "P", "B", "D") if n in m.idx]).tolist(),
        # fragments of 1 cm and more in each shell, each year: [time][shell]
        "fragments_by_shell": np.round(sum(res.pop(names[i]) for i in m.frag_idx).T, 1).tolist(),
        "made_10cm_per_year_fleet": made_track[is_fleet].sum(axis=0).tolist(),
        "made_10cm_per_year_other": made_track[~is_fleet].sum(axis=0).tolist(),
        "made_1_10cm_per_year_fleet": made_small[is_fleet].sum(axis=0).tolist(),
        "made_1_10cm_per_year_other": made_small[~is_fleet].sum(axis=0).tolist(),
    }
    if unit:
        s, d = m.idx["S"], m.idx["D"]
        o = m.objs[s]
        fleet = res.pop("S").sum(axis=0)
        loss = {"small_debris": np.zeros(len(res.t)), "tracked_objects": np.zeros(len(res.t))}
        breakups = np.zeros(len(res.t))
        for e, ev in enumerate(m.events):
            lost = -m.C_local[s, e]
            if lost > 0:
                other = ev.j if ev.i == s else ev.i
                loss["tracked_objects" if m.objs[other].trackable else "small_debris"] += lost * rates[e]
            if ev.kind == "body" and ev.catastrophic:
                breakups += rates[e] * ((ev.i in (s, d)) + (ev.j in (s, d)))
        failed = fleet * (1.0 - o.pmd) / o.life
        launched = res.launched("S")
        out.update({
            "fleet": fleet.tolist(),
            "fleet_dead_in_orbit": res.pop("D").sum(axis=0).tolist(),
            "launched_per_year": launched.tolist(),
            "retired_per_year": (fleet / o.life).tolist(),
            "killed_per_year_small_debris": loss["small_debris"].tolist(),
            "killed_per_year_tracked_objects": loss["tracked_objects"].tolist(),
            "failed_disposal_per_year": failed.tolist(),
            "fleet_body_breakups_per_year": breakups.tolist(),
        })
    return out
