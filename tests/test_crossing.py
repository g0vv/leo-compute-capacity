"""Checks of the plate-crossing physics against the figures published in Jing (2026).

Run: python tests/test_crossing.py
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc import crossing
from leocc.scenario import H_EDGES, LETHAL_KG


def test_intact_objects_lose_what_jing_reports():
    # Jing 2026, Supplementary Note 4: objects with 0.003-0.012 m2/kg lose 36-145 m/s on a 0.5 kg/m2
    # array at the median impact speed (13.6 km/s), averaged over incidence (sheet mass in the path x 2)
    lo = crossing.slowdown(650.0, 2 * 0.5 * 0.003, 13.6)
    hi = crossing.slowdown(650.0, 2 * 0.5 * 0.012, 13.6)
    assert 33 < lo < 40 and 133 < hi < 160, (lo, hi)


def test_one_centimetre_ball_loses_about_a_kilometre_per_second():
    # same note: an aluminium sphere of 1 cm (1.47 g) loses 1,120-1,190 m/s (hole 1.5 times its diameter)
    chi = 2 * 0.5 * 1.5 ** 2 * math.pi * 0.005 ** 2 / 0.00147
    dv = crossing.slowdown(650.0, chi, 13.6)
    assert 1000 < dv < 1400, dv            # one mean incidence here, a quadrature there


def test_nothing_moves_without_a_plate():
    f = crossing.fate(575.0, 0.0, 10.0, (0.0, 0.0), H_EDGES)
    k = int(np.searchsorted(H_EDGES, 575.0, side="right") - 1)
    assert f[k] == 1.0 and f.sum() == 1.0


def test_a_fragment_through_a_panel_reenters():
    # a 5 cm fragment of 16 g through 3 kg/m2 of panel: every piece falls below 180 km
    chi, breaks, pieces, flakes = crossing.fragment_crossing(0.016, 0.024, 3.0, 1500.0, 10.0)
    assert breaks and chi > 0.2
    assert crossing.fate(575.0, chi, 10.0, crossing.EXPAND_FRAGMENT, H_EDGES).sum() < 0.01


def test_pieces_keep_the_mass():
    mass = 0.5
    chi, breaks, pieces, flakes = crossing.fragment_crossing(mass, 0.08, 3.0, 1500.0, 10.0)
    assert abs(sum(m * n for m, n in pieces) - mass) < 1e-6 * mass
    disc = chi * mass
    assert abs(sum(m * n for m, n in flakes) / crossing.FLAKE_LETHALITY - disc) < 1e-6 * disc


def test_lethal_mass_is_the_one_centimetre_ball():
    assert abs(LETHAL_KG - 2800.0 * math.pi / 6 * 0.01 ** 3) < 2e-5


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
