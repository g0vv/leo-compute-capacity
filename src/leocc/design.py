"""From compute power to a spacecraft: the scaling laws of a compute satellite.

A communications satellite can be made small in every dimension. A compute satellite cannot:
its solar array and radiator areas follow its power. This module turns one design choice,
the average compute power of a unit, into the numbers a debris model needs (mass, mean
cross-section, the share of that cross-section whose hit ends the satellite).

Every default is taken from a published figure for SpaceX's AI1 satellite; sources and
dates are in data/reference/starmind_ai1.yaml. Values SpaceX has not published (the fixed
bus mass, the body cross-section) are explicit parameters, not hidden constants.
"""
from dataclasses import dataclass, asdict
import math


@dataclass
class Design:
    # --- reference point: SpaceX AI1 as on SpaceX's Starmind page (retrieved Oct-Dec 2026)
    array_kw_per_compute_kw: float = 210.0 / 175.0   # 210 kW array for 175 kW average compute
    array_w_per_m2: float = 250.0                    # SpaceX: 250 W/m2
    radiator_m2_per_kw: float = 160.0 / 175.0        # 160 m2 liquid radiator for 175 kW average
    kg_per_kw: float = 1000.0 / 75.0                 # SpaceX: "75 kW per ton" -> 13.3 kg/kW
    # --- not published: explicit assumptions
    bus_kg: float = 0.0            # fixed mass per unit that does not scale with power
    body_m2: float = 21.0          # mean body cross-section of AI1 (FCC letter: < 21 m2)
    body_ref_kw: float = 175.0     # the unit that body_m2 refers to
    body_exponent: float = 2.0 / 3.0   # body area ~ power^(2/3) (compact body of constant density)
    radiator_lethal: bool = True   # a 1-10 cm hit on the radiator ends the satellite
    attitude: str = "tumbling"     # "tumbling" (as filed), "flat" (radiator horizontal), "ram"

    def unit(self, compute_kw: float) -> dict:
        """Physical numbers of one satellite with the given average compute power."""
        a_array = self.array_kw_per_compute_kw * compute_kw * 1000.0 / self.array_w_per_m2
        a_rad = self.radiator_m2_per_kw * compute_kw
        a_body = self.body_m2 * (compute_kw / self.body_ref_kw) ** self.body_exponent
        mass = self.bus_kg + self.kg_per_kw * compute_kw
        # mean cross-section of a thin plate over all directions = half its one-sided area
        mean_xs = 0.5 * a_array + 0.5 * a_rad + a_body
        # exposure of the radiator plate to the (horizontal) debris flux, relative to tumbling
        rad_exposure = {"tumbling": 1.0, "flat": 0.03, "ram": 1.64}[self.attitude]
        lethal = a_body + (0.5 * a_rad * rad_exposure if self.radiator_lethal else 0.0)
        return {
            "compute_kw": compute_kw,
            "mass_kg": mass,
            "array_m2": a_array,
            "radiator_m2": a_rad,
            "body_m2": a_body,
            "mean_xs_m2": mean_xs,
            "radius_m": math.sqrt(mean_xs / math.pi),
            "lethal_m2": lethal,
            "lethal_fraction": lethal / mean_xs,
            "kg_per_kw": mass / compute_kw,
        }

    def as_dict(self) -> dict:
        return asdict(self)


if __name__ == "__main__":
    d = Design()
    for kw in (25, 50, 100, 175, 250, 500, 1000):
        u = d.unit(kw)
        print(f"{kw:5d} kW  {u['mass_kg']:8.0f} kg  xs {u['mean_xs_m2']:7.1f} m2  r {u['radius_m']:5.2f} m  "
              f"lethal {u['lethal_m2']:6.1f} m2 ({100 * u['lethal_fraction']:.1f}%)")
