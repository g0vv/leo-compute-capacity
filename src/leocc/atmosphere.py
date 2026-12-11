"""Air density for the drag term.

"vallado"      the static profile of pySSEM (core.density_vallado); the default. Between 300 and
               1,100 km it equals NRLMSISE-00 at F10.7 of 130 to 140: a fairly active Sun.
"msis:<F>"     NRLMSISE-00 averaged round the orbit, at a fixed solar flux F10.7 = F.
"cycle"        the same table with F10.7 following an 11-year cycle between 70 and 150
               (F = 70 + 80 sin^2(pi (t + 7.5) / 11), t in years: two years after a maximum at the
               start, as in late 2026). "cycle:<min>:<max>:<years after the minimum at the start>".

The table is data/reference/nrlmsise00_orbit_mean.json (source and date inside).
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

TABLE = Path(__file__).resolve().parents[2] / "data" / "reference" / "nrlmsise00_orbit_mean.json"
F_QUIET, F_ACTIVE, PERIOD_YR, START_YR = 70.0, 150.0, 11.0, 7.5


@lru_cache(maxsize=1)
def _table():
    d = json.loads(TABLE.read_text())
    return np.asarray(d["h_km"], float), np.asarray(d["f107"], float), np.asarray(d["rho"], float)


def density(h_km, f107):
    """kg/m3 at heights h_km for one F10.7: log-linear in height, linear in F10.7 between the table's values."""
    h, f, rho = _table()
    f107 = float(np.clip(f107, f[0], f[-1]))
    k = int(min(np.searchsorted(f, f107, side="right") - 1, len(f) - 2))
    w = (f107 - f[k]) / (f[k + 1] - f[k])
    at = lambda row: np.exp(np.interp(np.asarray(h_km, float), h, np.log(row)))
    return (1.0 - w) * at(rho[k]) + w * at(rho[k + 1])


def parse(spec):
    """-> ("vallado",) | ("static", F) | ("cycle", f_min, f_max, start)"""
    if spec in (None, "vallado"):
        return ("vallado",)
    parts = str(spec).split(":")
    if parts[0] == "msis":
        return ("static", float(parts[1]))
    if parts[0] == "cycle":
        f_min = float(parts[1]) if len(parts) > 1 else F_QUIET
        f_max = float(parts[2]) if len(parts) > 2 else F_ACTIVE
        start = float(parts[3]) if len(parts) > 3 else START_YR
        return ("cycle", f_min, f_max, start)
    raise ValueError(spec)


def cycle_f107(t_yr, f_min=F_QUIET, f_max=F_ACTIVE, start=START_YR):
    return f_min + (f_max - f_min) * np.sin(np.pi * (np.asarray(t_yr, float) + start) / PERIOD_YR) ** 2


def nodes():
    """The table's F10.7 values: the drag operator is built at each and interpolated between them."""
    return _table()[1]
