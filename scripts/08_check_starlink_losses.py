"""Check against what has happened: Starlink satellites lost to debris in 2025-2026.

Observed (SpaceX's half-yearly reports to the FCC and McDowell's satellite log, collected on
2026-12-10; sources in data/reference/starlink_losses_2025_2026.yaml):
    17,750 satellite-years; 5 sudden losses outside planned de-orbit; none attributed to debris
    (SpaceX: "suspected hardware failure"; LeoLabs on two of them: an internal source).
    With complete attribution only, the 95% Poisson upper limit is about 3.0 events.

The model: a hit by a piece of 1 cm or more on the lethal part of a satellite ends it. This
script counts how many losses that predicts for the same satellite-years if the whole mean
cross-section of a Starlink (36.964 m2, Lewis 2026) were lethal, and if only the bus is (what
the model uses for today's satellites), and a conditional area limit assuming perfect attribution and proxy flux.
Writes results/check_starlink_losses.json.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.scenario import ACTIVE_BUS_SHARE, ACTIVE_MEAN_AREA_M2, H_EDGES, background, fragment_classes

SAT_YEARS = 17750.0
SEEN_SUDDEN, SEEN_DEBRIS = 5, 0
UPPER_95_IF_NONE_SEEN = 3.0            # Poisson: P(0) = 5% at 3.0 expected
V_KMS = 10.0


def main():
    tab, small, _ = background()
    active = tab["n_active"].values.astype(float)
    r_km = 6378.137 + 0.5 * (H_EDGES[:-1] + H_EDGES[1:])
    volume = 4.0 * math.pi * r_km ** 2 * (H_EDGES[1:] - H_EDGES[:-1])          # km3
    flux = small / volume * V_KMS * 3.15576e7 / 1e6                             # pieces of 1-10 cm per m2 per year
    mean_flux = float((flux * active).sum() / active.sum())
    fc = fragment_classes()
    r_frag = float(np.average(fc["radius"][:2], weights=fc["share_small"][:2]))
    whole = math.pi * (math.sqrt(ACTIVE_MEAN_AREA_M2 / math.pi) + r_frag) ** 2
    bus = math.pi * (math.sqrt(ACTIVE_BUS_SHARE * ACTIVE_MEAN_AREA_M2 / math.pi) + r_frag) ** 2
    rows = []
    for name, area in (("whole cross-section", whole), ("bus only, as the model takes today's satellites", bus)):
        expected = mean_flux * area * SAT_YEARS
        rows.append({"lethal": name, "lethal_m2": area, "per_10000_per_year": 1e4 * mean_flux * area,
                     "expected_in_the_observed_years": expected, "chance_of_seeing_none": math.exp(-expected)})
    allowed = UPPER_95_IF_NONE_SEEN / (mean_flux * SAT_YEARS)
    out = {"satellite_years": SAT_YEARS, "sudden_losses_seen": SEEN_SUDDEN, "attributed_to_debris": SEEN_DEBRIS,
           "mean_flux_per_m2_year_at_todays_satellites": mean_flux, "rows": rows,
           "largest_lethal_area_m2_allowed_at_95pct": allowed}
    print(f"flux of 1-10 cm pieces where today's active satellites fly: {mean_flux:.2e} per m2 per year "
          f"(the model's start population)")
    for r in rows:
        print(f"  lethal = {r['lethal']}: {r['lethal_m2']:.1f} m2 -> {r['per_10000_per_year']:.2f} per 10,000 per year, "
              f"{r['expected_in_the_observed_years']:.1f} expected in {SAT_YEARS:,.0f} satellite-years "
              f"(chance of seeing none: {100 * r['chance_of_seeing_none']:.1f}%)")
    print(f"seen: {SEEN_DEBRIS} attributed to debris, {SEEN_SUDDEN} sudden losses of any cause")
    print(f"conditional 95% area limit with complete attribution and proxy flux: {allowed:.1f} m2")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "check_starlink_losses.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
