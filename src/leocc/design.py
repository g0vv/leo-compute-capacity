"""From compute power to a spacecraft: the scaling laws of a compute satellite.

A communications satellite can be made small in every dimension. A compute satellite cannot:
its solar array and radiator areas follow its power. This module turns one design choice,
the average compute power of a unit, into the numbers a debris model needs: mass, mean
cross-section, the compact body inside it, and the plates around it.

Defaults marked [SpaceX] are published figures for the AI1 satellite; sources and dates are
in data/reference/starmind_ai1.yaml. Defaults marked [assumed] are not published by anyone;
they are parameters to vary, not facts.
"""
from dataclasses import dataclass, asdict
import math

# exposure of a flat plate to debris arriving in the horizontal plane, relative to a tumbling plate
RADIATOR_EXPOSURE = {"tumbling": 1.0, "edge_on": 0.03, "face_on": 1.64}


@dataclass
class Design:
    array_kw_per_compute_kw: float = 210.0 / 175.0   # [SpaceX] 210 kW array for 175 kW average compute
    array_w_per_m2: float = 250.0                    # [SpaceX]
    radiator_m2_per_kw: float = 160.0 / 175.0        # [SpaceX] 160 m2 radiator for 175 kW average
    kg_per_kw: float = 1000.0 / 75.0                 # [SpaceX] "75 kW per ton"
    bus_kg: float = 0.0                # [assumed] mass per unit that does not scale with power
    body_m2: float = 21.0              # [SpaceX, FCC letter] bus cross-section, an upper bound
    body_ref_kw: float = 175.0         # the unit that body_m2 refers to
    body_exponent: float = 2.0 / 3.0   # [assumed] body cross-section ~ power^exponent
    array_kg_m2: float = 1.0           # [assumed] mass of array per m2 of array
    radiator_kg_m2: float = 4.0        # [assumed] mass of radiator per m2 of radiator
    radiator_lethal: bool = True       # [assumed] a hit of 1 cm or more on the radiator ends the satellite
    radiator_hit_uncontrolled: float = 0.0   # [assumed] share of those hits that also end control of the
                                             # satellite; the rest is taken down like any retired unit
    radiator_attitude: str = "tumbling"   # [assumed] see RADIATOR_EXPOSURE
    body_hit_uncontrolled: float = 1.0    # [assumed] share of hits on the bus by untracked debris that leave the
                                          # satellite uncontrolled. SpaceX states a design criterion of 1e-4 per
                                          # satellite life for losing the ability to dispose (letter of 2026-05-29),
                                          # which would make this share a few per cent; 1.0 is the cautious end.

    def unit(self, compute_kw: float) -> dict:
        """Physical numbers of one satellite with the given average compute power."""
        a_array = self.array_kw_per_compute_kw * compute_kw * 1000.0 / self.array_w_per_m2
        a_rad = self.radiator_m2_per_kw * compute_kw
        a_body = self.body_m2 * (compute_kw / self.body_ref_kw) ** self.body_exponent
        mass = self.bus_kg + self.kg_per_kw * compute_kw
        # mean cross-section of a thin plate over all directions = half its one-sided area
        xs_array = 0.5 * a_array
        xs_rad = 0.5 * a_rad * RADIATOR_EXPOSURE[self.radiator_attitude]
        xs_plates = xs_array + xs_rad
        mean_xs = xs_plates + a_body
        plate_mass = min(self.array_kg_m2 * a_array + self.radiator_kg_m2 * a_rad, 0.9 * mass)
        lethal = a_body + (xs_rad if self.radiator_lethal else 0.0)
        return {
            "compute_kw": compute_kw,
            "mass_kg": mass,
            "array_m2": a_array,
            "radiator_m2": a_rad,
            "body_m2": a_body,
            "mean_xs_m2": mean_xs,
            "radius_m": math.sqrt(mean_xs / math.pi),
            "body_radius_m": math.sqrt(a_body / math.pi),
            "plate_mass_kg": plate_mass,
            # plate material met by an impactor, per m2 of its own cross-section
            "plate_kg_m2": plate_mass / xs_plates,
            "plate_lethal_share": (xs_rad / xs_plates) if self.radiator_lethal else 0.0,
            "plate_dead_share": self.radiator_hit_uncontrolled,
            "body_dead_share": self.body_hit_uncontrolled,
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
        print(f"{kw:5d} kW  {u['mass_kg']:8.0f} kg  cross-section {u['mean_xs_m2']:7.1f} m2  body {u['body_m2']:5.1f} m2  "
              f"lethal {u['lethal_m2']:6.1f} m2 ({100 * u['lethal_fraction']:.1f}%)  plates {u['plate_mass_kg']:6.0f} kg")
