"""Checks of the power -> spacecraft scaling against the published AI1 figures."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leocc.design import Design


def test_ai1_reference_point():
    u = Design().unit(175.0)
    assert abs(u["array_m2"] - 840.0) < 1e-6          # 210 kW at 250 W/m2
    assert abs(u["radiator_m2"] - 160.0) < 1e-6
    assert abs(u["mass_kg"] - 175.0 / 75.0 * 1000.0) < 1e-6


def test_area_per_kw_does_not_depend_on_unit_size():
    d = Design()
    small, large = d.unit(25.0), d.unit(1000.0)
    assert abs(small["array_m2"] / 25.0 - large["array_m2"] / 1000.0) < 1e-9
    assert abs(small["radiator_m2"] / 25.0 - large["radiator_m2"] / 1000.0) < 1e-9


def test_radiator_attitude_orders_the_lethal_area():
    edge, face = Design(radiator_attitude="edge_on").unit(175.0), Design(radiator_attitude="face_on").unit(175.0)
    assert edge["lethal_m2"] < Design().unit(175.0)["lethal_m2"] < face["lethal_m2"]


def test_body_and_plates_fill_the_cross_section():
    u = Design().unit(175.0)
    assert u["body_radius_m"] < u["radius_m"]
    assert 0.0 < u["plate_lethal_share"] < 1.0
    assert u["plate_mass_kg"] < u["mass_kg"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
