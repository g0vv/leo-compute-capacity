"""Source-sink model of the populations of low Earth orbit, per altitude shell.

The equations are those of MOCAT-pySSEM (MIT ARCLab): objects of each species in each shell
collide at the kinetic rate, break up after the NASA Standard Breakup Model, sink through the
shells by drag and are retired at the end of their life. They are written here in numpy so
that a scenario takes seconds, gives the same answer every time, and can be swept.

Two rule sets decide what a collision does:

`rules="pyssem"` reproduces pySSEM exactly (every object is a sphere, every hit removes both
objects). It exists to be checked against pySSEM (tests/test_against_pyssem.py).

`rules="components"` is the one used for results. Differences from pySSEM, each deliberate:
  1. A satellite is a compact body plus thin plates (solar array, radiator). A hit on the body
     uses the whole mass, as in the standard model. A hit on a plate involves only the plate
     material in the path of the impactor. `plate_rule="momentum"` (the default for results)
     follows Jing (2026): the impactor shares its momentum with the disc it punches out, is
     slowed, and mostly re-enters; see crossing.py. The older rules "thin", "shatter", "none"
     and "thick" leave every product in the shell and are kept as bounds.
  2. An object that survives a hit stays in orbit: a cratered derelict remains, an active
     satellite that is disabled becomes a derelict. (pySSEM deletes both objects.)
  3. Collisions between two objects of the same species are counted once per pair (N^2/2).
  4. Fragments are produced at the rate of the shell where the collision happens, and the
     speed bins that move them between shells are centred (pySSEM uses the destination shell's
     rate and bins shifted half a shell upward).
  5. One relative speed (default 10 km/s) for both the collision rate and the impact energy
     (pySSEM: orbital speed for the rate, 10 km/s for the energy). Objects of group "fleet"
     can meet each other at a speed of their own (`v_fleet_kms`), lower if they share a plane.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import numpy as np
from scipy.integrate import solve_ivp

from . import atmosphere, crossing
from .sbm import FragmentTables, collision_mass

SEC_PER_YEAR = 365.25 * 24 * 3600
MU = 3.986004418e14          # m3/s2
RE_KM = 6378.1366
TRACKABLE_DIAMETER_M = 0.10


def density_vallado(h_km):
    """Static exponential atmosphere, Vallado (2013) Table 8-4, as coded in pySSEM. kg/m3."""
    h = np.asarray(h_km, dtype=float)
    h0 = np.array([0, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 180, 200, 250, 300, 350,
                   400, 450, 500, 600, 700, 800, 900, 1000], dtype=float)
    p0 = np.array([1.225, 3.899e-2, 1.774e-2, 3.972e-3, 1.057e-3, 3.206e-4, 8.770e-5, 1.905e-5, 3.396e-6, 5.297e-7,
                   9.661e-8, 2.438e-8, 8.484e-9, 3.845e-9, 2.070e-9, 5.464e-10, 2.789e-10, 7.248e-11, 2.418e-11,
                   9.518e-12, 3.725e-12, 1.585e-12, 6.967e-13, 1.454e-13, 3.614e-14, 1.170e-14, 5.245e-15, 3.019e-15])
    sh = np.array([7.249, 6.349, 6.682, 7.554, 8.382, 7.714, 6.549, 5.799, 5.382, 5.877, 7.263, 9.473, 12.636,
                   16.149, 22.523, 29.740, 37.105, 45.546, 53.628, 53.298, 58.515, 60.828, 63.822, 71.835, 88.667,
                   124.64, 181.05, 268.00])
    k = np.searchsorted(np.concatenate([h0, [np.inf]]), h, side="right") - 1
    return p0[k] * np.exp((h0[k] - h) / sh[k])


@dataclass
class Obj:
    """One species. Lengths in metres, masses in kg, times in years."""
    name: str
    mass: float
    radius: float                       # radius of a circle with the object's mean cross-section
    body_radius: float | None = None    # compact part; None means the whole object is compact
    plate_kg_m2: float = 0.0            # plate material met per m2 of impactor cross-section
    plate_mass: float = 0.0             # all plate material of the object
    plate_lethal_share: float = 0.0     # share of plate hits by debris fragments that end the satellite
    plate_dead_share: float = 1.0       # share of those that leave it uncontrolled (the rest is disposed of)
    body_dead_share: float = 1.0        # share of body hits by untracked debris that leave it uncontrolled
    active: bool = False
    maneuverable: bool = False
    life: float | None = None           # years in service
    pmd: float = 0.0                    # share removed from orbit at the end of life
    alpha: float = 1.0                  # share of collisions with trackable inert objects not avoided
    alpha_active: float = 1.0           # the same against another manoeuvring satellite (multiplied)
    derelict: str | None = None         # species a dead satellite of this kind becomes
    drag: bool = True
    cd: float = 2.2
    frag_class: bool = False            # receives fragments
    trackable: bool | None = None       # default: diameter of 10 cm or more
    catalogued: float = 1.0             # share of a trackable species that is in the catalogue and can be avoided
    group: str = ""                     # label for reporting

    def __post_init__(self):
        if self.body_radius is None:
            self.body_radius = self.radius
        if self.trackable is None:
            self.trackable = 2 * self.radius >= TRACKABLE_DIAMETER_M

    @property
    def has_plates(self):
        return self.body_radius < self.radius and self.plate_kg_m2 > 0

    @property
    def beta(self):
        return self.cd * math.pi * self.radius ** 2 / self.mass


@dataclass
class Event:
    i: int
    j: int
    k_rate: np.ndarray                 # per year, multiplies N_i * N_j in each shell
    local: dict                        # species index -> objects gained (+) or lost (-) per event
    frag: tuple | None                 # (SBM mass parameter, largest fragment size in m)
    kind: str                          # "body" or "plate"
    catastrophic: bool
    plate_owner: int | None = None
    products: list | None = None       # (species index, number, chi, expansion m/s, speed km/s); see crossing.py


class Model:
    def __init__(self, objs, h_edges_km, frag_edges_kg=None, rules="components", v_rel_kms=10.0,
                 lc_m=0.01, am_model="mixture", v_rate_kms=None, dv_energy_kms=None, plate_rule="thin",
                 strip=0.01, momentum="whole", v_fleet_kms=None, yield_factor=1.0, frag_spread="circular",
                 atmosphere="vallado", fleet_geometry=None):
        self.objs = list(objs)
        self.atmosphere = atmosphere           # see atmosphere.py
        # {"density": x, "speed": v}: how a fleet object meets everything that is not of the fleet, in place of a
        # well-mixed shell at v_rel_kms: x times the mean density (a scalar or one value per shell), at v km/s
        self.fleet_geometry = fleet_geometry
        # where the fragments of a break-up go. "circular": to the shell of their new mean height, as if on a
        # circular orbit there (pySSEM's fragment spreading). "perigee": those thrown upward stay in the shell
        # they were made in, where their lowest point remains. "none": all stay in that shell.
        self.frag_spread = frag_spread
        self.plate_rule = plate_rule
        self.strip = float(strip)              # share of an intact object's mass stripped per crossing of a 0.5 kg/m2 sheet
        self.momentum = momentum               # "whole": the object moves with what is stripped; "stripped": only that is slowed
        self.v_fleet = None if v_fleet_kms is None else float(v_fleet_kms)
        self.names = [o.name for o in self.objs]
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.rules = rules
        self.h_edges = np.asarray(h_edges_km, dtype=float)
        self.n_shells = len(self.h_edges) - 1
        self.h_mid = 0.5 * (self.h_edges[:-1] + self.h_edges[1:])
        r_edges_km = RE_KM + self.h_edges
        self.volume_km3 = 4.0 / 3.0 * math.pi * np.diff(r_edges_km ** 3)
        self.v_energy = float(dv_energy_kms if dv_energy_kms is not None else v_rel_kms)
        self.v_rate = (np.full(self.n_shells, float(v_rel_kms)) if v_rate_kms is None
                       else np.asarray(v_rate_kms, dtype=float))
        ns, nsh = len(self.objs), self.n_shells
        self.n_state = ns * nsh

        # fragment classes, ascending in mass
        self.frag_idx = sorted((i for i, o in enumerate(self.objs) if o.frag_class), key=lambda i: self.objs[i].mass)
        masses = [self.objs[i].mass for i in self.frag_idx]
        if frag_edges_kg is None:      # pySSEM's rule: midpoints between neighbouring masses
            frag_edges_kg = [0.0] + [0.5 * (a + b) for a, b in zip(masses[:-1], masses[1:])] + [100000.0]
        self.frag_edges = np.asarray(frag_edges_kg, dtype=float)
        pys = rules == "pyssem"
        dv_bin = abs(np.median(np.diff(np.sqrt(398600.4418 / (6378.1 + self.h_edges)) * 1000.0)))
        self.tables = FragmentTables(self.frag_edges, lc=lc_m, dv_bin_ms=dv_bin, n_offsets=nsh - 1,
                                     shift=0.5 if pys else 0.0, am_model=am_model, yield_factor=yield_factor)

        self._build_linear()
        self.events = []
        for i in range(ns):
            for j in range(i, ns):
                new = self._events_pyssem(i, j) if pys else self._events_components(i, j)
                a, b = self.objs[i], self.objs[j]
                if self.fleet_geometry is not None and (a.group == "fleet") != (b.group == "fleet"):
                    for e in new:
                        e.k_rate = e.k_rate * np.asarray(self.fleet_geometry["density"], dtype=float)
                self.events.extend(new)
        self._assemble()

    # -- drag and retirement: linear in the populations --------------------------------------
    def _drag_operator(self, rho_edges):
        ns, nsh = len(self.objs), self.n_shells
        L = np.zeros((self.n_state, self.n_state))
        r_edges_m = (RE_KM + self.h_edges) * 1000.0
        dh_m = np.diff(self.h_edges) * 1000.0
        for s, o in enumerate(self.objs):
            if o.drag:
                sink = o.beta * np.sqrt(MU * r_edges_m) * SEC_PER_YEAR * rho_edges   # m/yr through each edge
                for k in range(nsh):
                    L[s * nsh + k, s * nsh + k] -= sink[k] / dh_m[k]
                    if k < nsh - 1:
                        L[s * nsh + k, s * nsh + k + 1] += sink[k + 1] / dh_m[k]
        return L

    def _build_linear(self):
        ns, nsh = len(self.objs), self.n_shells
        L = np.zeros((self.n_state, self.n_state))
        for s, o in enumerate(self.objs):
            if o.active and o.life:
                for k in range(nsh):
                    L[s * nsh + k, s * nsh + k] -= 1.0 / o.life
                    if o.derelict is not None:
                        d = self.idx[o.derelict]
                        L[d * nsh + k, s * nsh + k] += (1.0 - o.pmd) / o.life
        self.L_rest, self._cycle = L, None
        atm = atmosphere.parse(self.atmosphere)
        if atm[0] == "vallado":
            drag = self._drag_operator(density_vallado(self.h_edges))
        elif atm[0] == "static":
            drag = self._drag_operator(atmosphere.density(self.h_edges, atm[1]))
        else:
            # the operator is linear in density, and the table is linear in F10.7 between its values:
            # interpolating the operators built at those values is exact
            f = atmosphere.nodes()
            rho = np.array([atmosphere.density(self.h_edges, x) for x in f])          # [F10.7 value, edge]
            beta = np.array([o.beta if o.drag else 0.0 for o in self.objs])
            r_edges_m = (RE_KM + self.h_edges) * 1000.0
            coef = beta[:, None] * (np.sqrt(MU * r_edges_m) * SEC_PER_YEAR)[None, :nsh]   # m/yr per unit density
            self._cycle = (f, rho, atm[1:], coef, np.diff(self.h_edges) * 1000.0)
            # density through one cycle as a smooth periodic curve in time. The table is linear in F10.7 between its
            # values; taken as it is, every crossing of a table value is a kink that costs the solver a restart
            # (ten times the work for the same answer).
            from scipy.interpolate import CubicSpline
            ts = np.linspace(0.0, atmosphere.PERIOD_YR, 221)
            raw = np.array([self._rho_table(t) for t in ts])
            raw[-1] = raw[0]
            self._rho_spline = CubicSpline(ts, np.log(raw), bc_type="periodic")
            drag = self._drag_operator(np.mean(raw[:-1], axis=0))
        self.L = self.L_rest + drag            # with a cycle: the mean over one cycle (used for the steady sources)

    def _rho_at(self, t):
        return np.exp(self._rho_spline(float(t) % atmosphere.PERIOD_YR))

    def _rho_table(self, t):
        f, rho, par = self._cycle[:3]
        x = float(np.clip(atmosphere.cycle_f107(t, *par), f[0], f[-1]))
        k = int(min(np.searchsorted(f, x, side="right") - 1, len(f) - 2))
        w = (x - f[k]) / (f[k + 1] - f[k])
        return (1.0 - w) * rho[k] + w * rho[k + 1]

    def _drag_cycle(self, n, t):
        """Drag term [species, shell] at time t: what sinks out of each shell and in from the one above."""
        coef, dh = self._cycle[3], self._cycle[4]
        flux = coef * self._rho_at(t)[None, :-1] * n
        out = -flux
        out[:, :-1] += flux[:, 1:]
        return out / dh[None, :]

    # -- collision rules ---------------------------------------------------------------------
    def _avoid(self, a, b):
        if a.maneuverable and b.maneuverable:
            return a.alpha_active * b.alpha_active
        if a.maneuverable and b.trackable:
            return 1.0 - b.catalogued * (1.0 - a.alpha)
        if b.maneuverable and a.trackable:
            return 1.0 - a.catalogued * (1.0 - b.alpha)
        return 1.0

    def _rate(self, reach_m2, g, v_kms=None):
        """Events per year per pair of objects in each shell, for a cross-section in m2."""
        scale = 1.0 if v_kms is None else v_kms / self.v_energy
        return g * scale * (reach_m2 * 1e-6) * self.v_rate * SEC_PER_YEAR / self.volume_km3

    def _pair_speed(self, a, b):
        if self.v_fleet is not None and a.group == "fleet" and b.group == "fleet":
            return self.v_fleet
        if self.fleet_geometry is not None and (a.group == "fleet") != (b.group == "fleet"):
            return float(self.fleet_geometry["speed"])
        return self.v_energy

    def _class_of(self, mass):
        """Species index of the fragment class that holds a piece of this mass, or None."""
        c = int(np.searchsorted(self.frag_edges, mass, side="right")) - 1
        return self.frag_idx[c] if 0 <= c < len(self.frag_idx) else None

    def _pieces(self, pieces, chi, expand, v):
        """(mass, number) pieces -> products per fragment class."""
        counts = {}
        for mass, num in pieces:
            sp = self._class_of(mass)
            if sp is not None and num > 0:
                counts[sp] = counts.get(sp, 0.0) + num
        return [(sp, n, chi, expand, v) for sp, n in counts.items()]

    def _events_pyssem(self, i, j):
        a, b = self.objs[i], self.objs[j]
        g = self._avoid(a, b)
        k = self._rate(math.pi * (a.radius + b.radius) ** 2, g)
        m_param, cat = collision_mass(a.mass, b.mass, self.v_energy)
        heavier = a if a.mass >= b.mass else b
        local = {i: -2.0} if i == j else {i: -1.0, j: -1.0}
        return [Event(i, j, k, local, (m_param, min(1.0, 2 * heavier.radius)), "body", cat)]

    def _disable(self, local, s, share, dead=1.0):
        """An active satellite of species s is lost with probability `share`; a share `dead` of
        those stays in orbit as a derelict, the rest is taken down under control."""
        o = self.objs[s]
        if o.active and share > 0:
            local[s] = local.get(s, 0.0) - share
            if o.derelict is not None and dead > 0:
                d = self.idx[o.derelict]
                local[d] = local.get(d, 0.0) + share * dead

    def _crossing(self, owner, other, v):
        """`other` passes through a plate of `owner` (plate_rule "momentum"): changes and products."""
        p, q = self.objs[owner], self.objs[other]
        local, prods = {other: -1.0}, []
        if q.frag_class:
            chi, breaks, pieces, flakes = crossing.fragment_crossing(q.mass, q.radius, p.plate_kg_m2, p.plate_mass, v)
            if not breaks:
                prods.append((other, 1.0, chi, (0.0, 0.0), v))
            prods += self._pieces(pieces + flakes, chi, crossing.EXPAND_FRAGMENT, v)
            # a hole the size of a fragment ends the satellite only where the plate is vital (radiator);
            # of those, a share stays uncontrolled, the rest goes through the normal disposal
            dead = p.plate_dead_share + (1.0 - p.plate_dead_share) * (1.0 - p.pmd)
            self._disable(local, owner, p.plate_lethal_share, dead)
        else:
            chi, phi, flakes = crossing.intact_crossing(q.mass, q.body_radius, p.plate_kg_m2, p.plate_mass, self.strip)
            stripped = phi * q.mass
            n = self.tables.counts(stripped, min(1.0, 2 * q.body_radius))
            made = float(sum(n[c] * self.objs[sp].mass for c, sp in enumerate(self.frag_idx)))
            if made > stripped > 0:
                n = n * stripped / made                                 # the fragments cannot outweigh what was stripped
            rest = self.idx[q.derelict] if (q.active and q.derelict is not None) else (None if q.active else other)
            chi_s, chi_rest = chi, chi
            if self.momentum == "stripped" and stripped >= chi * q.mass:
                chi_s, chi_rest = chi * q.mass / stripped, 0.0           # only the stripped material is slowed
            if rest is not None and phi < 1.0:
                prods.append((rest, 1.0 - phi, chi_rest, (0.0, 0.0), v))
            prods += [(sp, float(n[c]), chi_s, crossing.EXPAND_STRIPPED, v) for c, sp in enumerate(self.frag_idx) if n[c] > 0]
            prods += self._pieces(flakes, chi_s, crossing.EXPAND_STRIPPED, v)
            self._disable(local, owner, 1.0)                             # a hole the size of a satellite body
        return local, prods

    def _events_components(self, i, j):
        a, b = self.objs[i], self.objs[j]
        g = self._avoid(a, b)
        v = self._pair_speed(a, b)
        out = []
        # body on body: the standard collision, with whole masses
        same = 0.5 if i == j else 1.0
        k = same * self._rate(math.pi * (a.body_radius + b.body_radius) ** 2, g, v)
        m_param, cat = collision_mass(a.mass, b.mass, v)
        heavier, lighter = ((i, j) if a.mass >= b.mass else (j, i))
        local = {}
        if cat:
            local[i] = local.get(i, 0.0) - 1.0
            local[j] = local.get(j, 0.0) - 1.0
        else:
            local[lighter] = -1.0
            low, top = self.objs[lighter], self.objs[heavier]
            # a piece too small to track ends the satellite; whether it also ends control is `body_dead_share`
            dead = 1.0
            if low.frag_class and not low.trackable:
                dead = top.body_dead_share + (1.0 - top.body_dead_share) * (1.0 - top.pmd)
            self._disable(local, heavier, 1.0, dead)
        out.append(Event(i, j, k, local, (m_param, min(1.0, 2 * self.objs[heavier].body_radius)), "body", cat))
        # the body of one object through a plate of the other
        for turn, (owner, other) in enumerate(((i, j), (j, i))):
            if i == j and turn == 1:
                continue                                   # same species: both roles are in one event
            p, q = self.objs[owner], self.objs[other]
            if not p.has_plates:
                continue
            ring = math.pi * ((p.radius + q.body_radius) ** 2 - (p.body_radius + q.body_radius) ** 2)
            k = self._rate(ring, g, v)
            if self.plate_rule == "momentum":
                local, prods = self._crossing(owner, other, v)
                out.append(Event(owner, other, k, local, None, "plate", False, plate_owner=owner, products=prods))
                continue
            chunk = min(p.plate_kg_m2 * math.pi * q.body_radius ** 2, p.plate_mass)
            local = {}
            if self.plate_rule in ("thin", "shatter"):   # impactor and the plate material in its path break up
                m_param, cat = collision_mass(q.mass, chunk, v)
                # "shatter": no fragment larger than 30% of the impactor (upper end of the range in Jing 2026)
                largest = (0.3 if self.plate_rule == "shatter" else 1.0) * 2 * q.body_radius
                frag = (m_param, min(1.0, largest))
                if cat:
                    local[other] = -1.0
                else:
                    self._disable(local, other, 1.0)
            elif self.plate_rule == "thick":       # upper bound: the plate stops the impactor like a solid body
                cat = False
                frag = (min(q.mass * v ** 2, q.mass + p.plate_mass), min(1.0, 2 * q.body_radius))
                local[other] = -1.0
            elif self.plate_rule == "none":        # lower bound: a clean hole, nothing of 1 cm or more is made
                cat, frag = False, None
            else:
                raise ValueError(self.plate_rule)
            self._disable(local, owner, 1.0 if q.trackable else p.plate_lethal_share)
            out.append(Event(owner, other, k, local, frag, "plate", cat, plate_owner=owner))
        return out

    # -- tensors -----------------------------------------------------------------------------
    def _assemble(self):
        ns, nsh, ne, nc = len(self.objs), self.n_shells, len(self.events), len(self.frag_idx)
        self.ev_i = np.array([e.i for e in self.events])
        self.ev_j = np.array([e.j for e in self.events])
        self.K = np.array([e.k_rate for e in self.events])                    # [ne, nsh]
        self.C_local = np.zeros((ns, ne))
        self.frag_counts = np.zeros((ne, nc))                                 # fragments made per event
        self.frag_kept = np.zeros((ne, nsh, nc))                              # of those, staying in the shells, by source shell
        W = np.zeros((ne, nsh, ns, nsh))                                      # [event, source, species, dest]
        n_off = self.tables.n_offsets
        src, dst = np.meshgrid(np.arange(nsh), np.arange(nsh), indexing="ij")
        off = dst - src + n_off
        col = {sp: c for c, sp in enumerate(self.frag_idx)}
        fates = {}
        for e, ev in enumerate(self.events):
            for s, c in ev.local.items():
                self.C_local[s, e] += c
            if ev.frag is not None:
                t = self.tables.table(*ev.frag)                               # [class, offset]
                self.frag_counts[e] = self.tables.counts(*ev.frag)
                spread = t[:, off]                                            # [class, source, dest]
                if self.frag_spread != "circular":
                    same = np.eye(nsh, dtype=bool)[None, :, :]
                    up = t[:, n_off + 1:].sum(axis=1)                         # thrown upward, per class
                    if self.frag_spread == "perigee":
                        spread = np.where(dst[None] > src[None], 0.0, spread) + same * up[:, None, None]
                    else:
                        spread = same * t.sum(axis=1)[:, None, None]
                k = self.K[e][None, None, :] if self.rules == "pyssem" else self.K[e][None, :, None]
                W[e][:, self.frag_idx, :] = np.transpose(spread * k, (1, 0, 2))
                self.frag_kept[e] = spread.sum(axis=2).T
            for sp, num, chi, expand, v in (ev.products or []):
                if sp in col:
                    self.frag_counts[e, col[sp]] += num
                for s in range(nsh):
                    key = (s, round(chi, 9), expand, v)
                    if key not in fates:
                        fates[key] = crossing.fate(self.h_mid[s], chi, v, expand, self.h_edges)
                    W[e, s, sp, :] += self.K[e, s] * num * fates[key]
                    if sp in col:
                        self.frag_kept[e, s, col[sp]] += num * fates[key].sum()
        self.W = W.reshape(ne * nsh, ns * nsh)
        self._jac_parts = None

    # -- right-hand side ---------------------------------------------------------------------
    def rates(self, y, t=None):
        """dy/dt without launches and sources. `t` [years] matters only with a solar cycle; without it
        the mean over the cycle is used."""
        ns, nsh = len(self.objs), self.n_shells
        n = y.reshape(ns, nsh)
        pairs = n[self.ev_i] * n[self.ev_j]                                   # [ne, nsh]
        if t is None or self._cycle is None:
            d = (self.L @ y).reshape(ns, nsh)
        else:
            d = (self.L_rest @ y).reshape(ns, nsh) + self._drag_cycle(n, t)
        d += self.C_local @ (self.K * pairs)
        d += (pairs.reshape(-1) @ self.W).reshape(ns, nsh)
        return d.reshape(-1)

    def jacobian(self, y, t=None):
        """d rates / d y, exact. The collision terms are quadratic: pairs[e, shell] = n_i n_j."""
        ns, nsh, ne = len(self.objs), self.n_shells, len(self.events)
        if self._jac_parts is None:
            from scipy import sparse
            M = self.W.T.copy()                                               # [state, event x shell]
            rows = (np.arange(ns)[:, None, None] * nsh + np.arange(nsh)[None, None, :])       # [s, e, shell]
            cols = (np.arange(ne)[None, :, None] * nsh + np.arange(nsh)[None, None, :])
            val = self.C_local[:, :, None] * self.K[None, :, :]
            np.add.at(M, (np.broadcast_to(rows, val.shape).ravel(), np.broadcast_to(cols, val.shape).ravel()), val.ravel())
            col = np.arange(ne * nsh)
            sh = np.tile(np.arange(nsh), ne)
            one = np.ones(ne * nsh)
            Si = sparse.csr_matrix((one, (np.repeat(self.ev_i, nsh) * nsh + sh, col)), shape=(self.n_state, ne * nsh))
            Sj = sparse.csr_matrix((one, (np.repeat(self.ev_j, nsh) * nsh + sh, col)), shape=(self.n_state, ne * nsh))
            self._jac_parts = (M, Si, Sj)
        M, Si, Sj = self._jac_parts
        n = y.reshape(ns, nsh)
        J = (Si @ (M * n[self.ev_j].reshape(-1)[None, :]).T).T + (Sj @ (M * n[self.ev_i].reshape(-1)[None, :]).T).T
        if t is None or self._cycle is None:
            J += self.L
        else:
            J += self.L_rest + self._drag_operator(self._rho_at(t))
        return J

    def sl(self, name):
        i = self.idx[name]
        return slice(i * self.n_shells, (i + 1) * self.n_shells)

    def zeros(self):
        return np.zeros(self.n_state)

    def steady_source(self, x0, held=()):
        """Sources that keep the state `x0` in balance: what today's environment receives from
        causes the model does not follow (explosions, new debris from launches) and loses to
        ones it does not follow either. Species named in `held` are kept by launches instead."""
        src = -self.rates(np.asarray(x0, dtype=float))
        for name in held:
            src[self.sl(name)] = 0.0
        src[np.asarray(x0) <= 0] = 0.0
        return src

    def run(self, x0, years, fleets=None, steps_per_year=1, rtol=1e-5, atol=1e-3, tau=0.25, runaway_factor=30.0,
            source=None, exact_jacobian=False, solver="lsoda"):
        """Integrate. `fleets` maps an active species to target(t) -> satellites per shell; each
        fleet is launched to stay on target: planned retirements plus replacement of losses.
        `source` (from steady_source) is added every year; where it is a net loss it scales with
        the population, so that it cannot take more than is there."""
        fleets = fleets or {}
        x0 = np.asarray(x0, dtype=float)
        if source is None:
            gain, loss = 0.0, 0.0
        else:
            gain = np.maximum(source, 0.0)
            loss = np.where(x0 > 0, np.minimum(source, 0.0) / np.where(x0 > 0, x0, 1.0), 0.0)
        life = {n: float(self.objs[self.idx[n]].life) for n in fleets}

        def launch(t, y):
            out = np.zeros_like(y)
            for name, target in fleets.items():
                sl = self.sl(name)
                tgt = np.asarray(target(t), dtype=float)
                out[sl] = np.maximum(0.0, tgt / life[name] + (tgt - y[sl]) / tau)
            return out

        def rhs(t, y):
            y = np.maximum(y, 0.0)
            return self.rates(y, t) + launch(t, y) + gain + loss * y

        nsh = self.n_shells
        frag_rows = np.concatenate([np.arange(i * nsh, (i + 1) * nsh) for i in self.frag_idx])
        cap = runaway_factor * max(x0[frag_rows].sum(), 1.0)

        def runaway(t, y):                       # the run stops when fragments exceed `runaway_factor` times the start
            return cap - y[frag_rows].sum()
        runaway.terminal = True

        def jac(t, y):                           # the solver's own estimate costs one rhs per state
            y = np.maximum(y, 0.0)
            J = self.jacobian(y, t)
            diag = np.zeros_like(y) + loss
            for name, target in fleets.items():
                sl = self.sl(name)
                tgt = np.asarray(target(t), dtype=float)
                diag[sl] -= np.where(tgt / life[name] + (tgt - y[sl]) / tau > 0.0, 1.0 / tau, 0.0)
            J[np.diag_indices_from(J)] += diag
            return J

        t_eval = np.linspace(0.0, years, int(round(years * steps_per_year)) + 1)
        if solver == "bdf":
            # with a solar cycle the stiff part of the system changes all the time and LSODA rebuilds its
            # Jacobian some 250 times in 50 years; BDF with the exact Jacobian needs about 30 and gives the
            # same populations to 0.2% (and the same runaway year to two decimals) in a quarter of the time
            sol = solve_ivp(rhs, (0.0, float(years)), x0, method="BDF", t_eval=t_eval, rtol=1e-4, atol=atol,
                            events=[runaway], jac=jac)
        else:
            sol = solve_ivp(rhs, (0.0, float(years)), x0, method="LSODA", t_eval=t_eval, rtol=rtol, atol=atol,
                            events=[runaway], jac=jac if exact_jacobian else None)
        if sol.status < 0:
            raise RuntimeError(sol.message)
        ts, ys = sol.t, sol.y
        if len(sol.t_events[0]):                 # the state at the moment the run passes the line is its last sample
            ts = np.append(ts, sol.t_events[0][0]); ys = np.column_stack([ys, sol.y_events[0][0]])
        y = np.maximum(ys, 0.0)
        launches = np.array([launch(t, y[:, k]) for k, t in enumerate(ts)]).T
        res = Result(self, ts, y, launches)
        res.runaway_year = float(sol.t_events[0][0]) if len(sol.t_events[0]) else None
        return res


class Result:
    def __init__(self, model, t, y, launches):
        self.m, self.t, self.y, self.launches = model, t, y, launches

    def pop(self, name):
        """Population of one species, array [shell, time]."""
        return self.y[self.m.sl(name)]

    def total(self, names):
        return sum(self.pop(n).sum(axis=0) for n in names)

    def launched(self, name):
        return self.launches[self.m.sl(name)].sum(axis=0)

    def event_rates(self):
        """Events per year, array [event, time], summed over shells."""
        m = self.m
        ns, nsh = len(m.objs), m.n_shells
        n = self.y.reshape(ns, nsh, -1)
        return np.einsum("es,est->et", m.K, n[m.ev_i] * n[m.ev_j])

    def event_rates_by_shell(self):
        """Events per year, array [event, shell, time]."""
        m = self.m
        n = self.y.reshape(len(m.objs), m.n_shells, -1)
        return m.K[:, :, None] * n[m.ev_i] * n[m.ev_j]
