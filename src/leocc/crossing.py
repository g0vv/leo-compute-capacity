"""What happens to an object that passes through a thin plate (solar array, radiator).

The relations are those of Jing (2026, Research Square, DOI 10.21203/rs.3.rs-11500348/v1,
Methods and Supplementary Notes 3 and 4), taken at the middle of the ranges sampled there:

  momentum     the object punches out a disc of plate and shares its momentum with it, so the
               common centre of mass moves slower than a circular orbit and its perigee drops
  break-up     a debris fragment breaks up if the plate mass in its path is more than a small
               share of its own (onset of projectile fragmentation in Piekutowski's tests,
               NASA CR-4707); the largest remnant and the rest follow the same tests
  flakes       the disc breaks into flakes of plate
  stripping    an intact object (satellite, rocket body) loses a share `strip` of its mass to
               fragments; nobody has measured it, so it is a parameter

The break-up relations were measured on plates thicker, relative to the projectile, than an
array is; their use here is an extrapolation, as it is in Jing (2026).
"""
from __future__ import annotations

import math

import numpy as np

from .sbm import am_median_small, area_of

MU = 3.986004418e14          # m3/s2
RE_KM = 6378.1366

# Hole diameter / fragment diameter. Jing (2026) samples 1-2. Tests on thin targets give 1: Hoerz et al.
# (1995, NASA TM 104813) find hole = projectile once the projectile is 50 times thicker than the sheet,
# Tanaka and Tochizawa (2003) the same on a 0.25 mm flexible array. Rigid honeycomb panels tear wider
# (Sentinel-1A: about 40 cm for a 1 cm object) and are not described by this value.
HOLE_FACTOR = 1.0
BREAK_SCALE = 1.0            # scale of the fragmentation threshold (sampled 0.5-2)
REMNANT_EXP = 0.85           # exponent of the largest remnant (sampled 0.6-1.1)
REMNANT_SPEED_EXP = 0.5      # share of the speed dependence above 6.7 km/s (sampled 0-1)
SLOPE = 2.45                 # cumulative size slope of the small pieces and of the flakes (sampled 1.7-3.2)
LARGEST_SHARE = 0.12         # largest small piece / fragment diameter (sampled 0.05-0.3)
SMALLEST_M = 1.0e-5          # smallest piece counted in the mass balance (sampled 1e-6 to 1e-4 m)
FLAKE_SHARE = 0.3            # largest flake side / hole diameter (sampled 0.1-0.5)
FLAKE_LETHALITY = 0.65       # a thin flake counted as this share of a compact object (sampled 0.3-1)
EXPAND_FRAGMENT = (100.0, 1500.0)   # m/s, pieces of a broken fragment and its flakes
EXPAND_STRIPPED = (50.0, 500.0)     # m/s, material stripped from an intact object
STRIP_REFERENCE_KG_M2 = 0.5  # the stripped share is defined on a sheet of this areal density
REENTRY_KM = 180.0


def _sphere(n=64):
    k = np.arange(n) + 0.5
    z = 1.0 - 2.0 * k / n
    phi = k * math.pi * (3.0 - math.sqrt(5.0))
    rho = np.sqrt(1.0 - z * z)
    return np.stack([rho * np.cos(phi), rho * np.sin(phi), z], axis=1)


_DIRS = _sphere()


def cm_speed(h_km, chi, v_rel_kms):
    """Speed [m/s] of the common centre of mass after a crossing; `chi` = disc mass / object mass."""
    vc2 = MU / ((RE_KM + h_km) * 1000.0)
    beta = chi / (1.0 + chi)
    return math.sqrt(max(vc2 - beta * (1.0 - beta) * (v_rel_kms * 1000.0) ** 2, 0.0))


def slowdown(h_km, chi, v_rel_kms):
    """Speed lost by the centre of mass [m/s]."""
    return math.sqrt(MU / ((RE_KM + h_km) * 1000.0)) - cm_speed(h_km, chi, v_rel_kms)


def fate(h_km, chi, v_rel_kms, expand_ms, h_edges_km, n_speeds=5):
    """Where the products of a crossing at altitude h end up: share per shell of `h_edges_km`,
    placed by semi-major axis. The rest re-enters (perigee below 180 km) or leaves the shells."""
    r = (RE_KM + h_km) * 1000.0
    u = cm_speed(h_km, chi, v_rel_kms)
    lo, hi = expand_ms
    speeds = np.array([0.0]) if hi <= 0 else lo + (hi - lo) * (np.arange(n_speeds) + 0.5) / n_speeds
    dirs = _DIRS if hi > 0 else _DIRS[:1]
    w = speeds[:, None, None] * dirs[None, :, :]                       # [speed, direction, 3]
    vt, vr, vx = u + w[..., 0], w[..., 1], w[..., 2]                   # along track, radial, across
    energy = 0.5 * (vt ** 2 + vr ** 2 + vx ** 2) - MU / r
    out = np.zeros(len(h_edges_km) - 1)
    bound = energy < 0
    a = np.where(bound, -MU / (2.0 * np.where(bound, energy, -1.0)), np.inf)
    h2 = r * r * (vt ** 2 + vx ** 2)
    ecc = np.sqrt(np.clip(1.0 - h2 / (MU * np.where(bound, a, 1.0)), 0.0, 1.0))
    perigee_km = a * (1.0 - ecc) / 1000.0 - RE_KM
    stays = bound & (perigee_km > REENTRY_KM)
    alt = a / 1000.0 - RE_KM
    k = np.searchsorted(h_edges_km, alt, side="right") - 1
    ok = stays & (k >= 0) & (k < len(out))
    np.add.at(out, k[ok], 1.0 / stays.size)
    return out


def _power_law(total_mass, l_lo, l_hi, mass_of, slope=SLOPE, n=40):
    """Pieces with cumulative number ~ size^-slope between l_lo and l_hi whose masses add up to
    `total_mass`: list of (mass of one piece, number)."""
    if l_hi <= l_lo or total_mass <= 0:
        return []
    edges = np.logspace(math.log10(l_lo), math.log10(l_hi), n + 1)
    mid = np.sqrt(edges[:-1] * edges[1:])
    num = edges[:-1] ** -slope - edges[1:] ** -slope
    m = mass_of(mid)
    scale = total_mass / float((num * m).sum())
    return list(zip(m.tolist(), (num * scale).tolist()))


def fragment_crossing(mass, radius, plate_kg_m2, plate_mass, v_kms):
    """A debris fragment through a plate. `plate_kg_m2` is the plate mass in its path per m2 of
    its own cross-section, averaged over the angle of incidence (twice the areal density).

    Returns chi (disc mass / fragment mass), whether it breaks, and the pieces as lists of
    (mass, number): what is left of the fragment, and the flakes of plate.
    """
    area = math.pi * radius ** 2
    d = 2.0 * radius
    ratio = plate_kg_m2 * area / mass
    disc = min(plate_kg_m2 * HOLE_FACTOR ** 2 * area, plate_mass)
    chi = disc / mass
    breaks = ratio >= BREAK_SCALE * 1.5 * (1.436 / v_kms) ** 3
    pieces = []
    if breaks:
        f1 = 0.037 * ratio ** -REMNANT_EXP * (max(v_kms, 6.7) / 6.7) ** (-2.24 * REMNANT_SPEED_EXP)
        f1 = min(max(f1, 0.07), 1.0)
        pieces.append((f1 ** 3 * mass, 1.0))
        pieces += _power_law((1.0 - f1 ** 3) * mass, SMALLEST_M, min(f1 / 2.0, LARGEST_SHARE) * d,
                             lambda l: area_of(l) / am_median_small(l))
    sigma = plate_kg_m2 / 2.0
    flakes = [(m, n * FLAKE_LETHALITY) for m, n in
              _power_law(disc, 10.0 * SMALLEST_M, FLAKE_SHARE * HOLE_FACTOR * d, lambda s: sigma * s ** 2)]
    return chi, breaks, pieces, flakes


def intact_crossing(mass, body_radius, plate_kg_m2, plate_mass, strip):
    """The body of an intact object through a plate: chi, the share of its mass stripped, and
    the flakes of plate as (mass, number)."""
    area = math.pi * body_radius ** 2
    disc = min(plate_kg_m2 * area, plate_mass)
    stripped = min(1.0, strip * plate_kg_m2 / STRIP_REFERENCE_KG_M2)
    sigma = plate_kg_m2 / 2.0
    flakes = [(m, n * FLAKE_LETHALITY) for m, n in
              _power_law(disc, 10.0 * SMALLEST_M, FLAKE_SHARE * 2.0 * body_radius, lambda s: sigma * s ** 2)]
    return disc / mass, stripped, flakes
