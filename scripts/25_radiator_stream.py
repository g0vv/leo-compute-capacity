"""Directions of approach behind the radiator study, for drawing (web/radiator.py).

Takes the flux model of scripts/22_radiator_roll.py unchanged and writes results/radiator_stream.json:
  elevation   how far above or below level debris arrives, share of flux per degree
  azimuth     how far to the side of the flight direction, share of flux per 5 degrees
  moment      one place in the orbit on one day at which both plates see what they see on average over a year,
              the plate normals there, and a sample of directions of approach at that place
  breakeven   share of isotropic flux at which the larger flat plate becomes the larger target
Run .venv/Scripts/python scripts/25_radiator_stream.py from the repo root (about 20 s).
"""
import importlib.util
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("roll", ROOT / "scripts" / "22_radiator_roll.py")
roll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(roll)
RAD, AREA = roll.RAD, roll.AREA
NPHASE, NDIR = 72, 4000


def main():
    stored = json.loads((ROOT / "results" / "radiator_roll.json").read_text(encoding="utf-8"))
    ref = stored["runs"]["reference"]
    cells, flux, _ = roll.sky(roll.catalogue(), roll.ALT, roll.INC, 50, 360, 3, False)
    mean = np.array(ref["exposure_m2"]) / AREA                                  # flat, standing

    el_edges, az_edges = np.arange(0, 91.0), np.arange(-180, 181, 5.0)
    el, az, level = np.zeros(90), np.zeros(72), {}
    for u, v in cells:                                                          # v: flux-weighted velocity, radial, along, across
        w = np.linalg.norm(v, axis=0)
        e = np.degrees(np.arcsin(np.clip(np.abs(v[0]) / np.maximum(w, 1e-300), 0, 1)))
        el += np.histogram(e, el_edges, weights=w)[0]
        az += np.histogram(np.degrees(np.arctan2(-v[2], -v[1])), az_edges, weights=w)[0]   # where it comes from
        for k in (1, 2, 5, 10):
            level[k] = level.get(k, 0.0) + w[e <= k].sum()
    el, az, level = el / flux, az / flux, {k: x / flux for k, x in level.items()}
    ahead = {k: float(az[np.abs(az_edges[:-1] + 2.5) < k].sum()) for k in (30, 45, 60, 90)}
    assert abs(el.sum() - 1) < 1e-9 and abs(az.sum() - 1) < 1e-9

    # exposure place by place on the study's date, then the place closest to the yearly means
    lon = 262.0                                                                 # solar longitude on 14 December
    decl = np.arcsin(np.sin(23.439 * RAD) * np.sin(lon * RAD))
    i = roll.INC * RAD

    def frame(u):
        node = 90 * RAD                                                         # ascending node at 18 h
        m = np.cos(decl) * np.cos(node)
        p = -np.cos(decl) * np.sin(node) * np.cos(i) + np.sin(decl) * np.sin(i)
        q = np.cos(decl) * np.sin(node) * np.sin(i) + np.sin(decl) * np.cos(i)
        sun = np.array([m * np.cos(u) + p * np.sin(u), -m * np.sin(u) + p * np.cos(u), q])
        d = np.sqrt(1 - sun[0] ** 2)
        return sun, np.array([d, -sun[0] * sun[1] / d, -sun[0] * sun[2] / d]), np.array([0, sun[2] / d, -sun[1] / d])

    phase = (np.arange(NPHASE) + 0.5) * 2 * np.pi / NPHASE
    which = np.array([int((u % (2 * np.pi)) / (2 * np.pi) * NPHASE) for u, _ in cells])
    seen, share = np.full((NPHASE, 2), np.nan), np.zeros(NPHASE)
    for k in range(NPHASE):
        group = [v for (u, v), j in zip(cells, which) if j == k]
        if not group:
            continue
        v = np.concatenate(group, axis=1)
        w = np.linalg.norm(v, axis=0).sum()
        _, flat, stand = frame(phase[k])
        share[k] = w / flux
        seen[k] = [np.maximum(np.abs(n[1:] @ v[1:]), np.abs(n[0]) * v[0]).sum() / w for n in (flat, stand)]
    off = np.abs(seen / mean - 1).max(axis=1)
    k = int(np.nanargmin(off))
    v = np.concatenate([x for (u, x), j in zip(cells, which) if j == k], axis=1)
    w = np.linalg.norm(v, axis=0)
    rng = np.random.default_rng(14122026)
    pick = rng.choice(w.size, NDIR, p=w / w.sum())
    d = v[:, pick] / w[pick]
    d[0] *= rng.choice([-1, 1], NDIR)                                           # climbing and falling legs are equally likely
    sun, flat, stand = frame(phase[k])
    drawn = [float(np.abs(n @ d).mean()) for n in (flat, stand)]
    print("place", np.degrees(phase[k]), "seen", seen[k], "mean", mean, "sample", drawn)
    assert np.all(np.abs(np.array(drawn) / seen[k] - 1) < 0.06)

    need = next(m for m in stored["matched"] if m["temperature_c"] == 60 and m["ir_load"] == "peak")
    (a0, a1), (d0, d1) = need["physical_m2"], mean
    even = {}
    for m in stored["matched"]:
        b0, b1 = m["physical_m2"]
        even[f'{m["temperature_c"]} C, {m["ir_load"]}'] = float((b1 * d1 - b0 * d0) / (b0 * (.5 - d0) - b1 * (.5 - d1)))
    f = even["60 C, peak"]
    assert abs(a0 * ((1 - f) * d0 + f / 2) - a1 * ((1 - f) * d1 + f / 2)) < 1e-9

    out = dict(
        source=stored["metadata"]["source"], note="Same flux model as radiator_roll.json. Shares are of scalar flux. Directions are unit vectors of relative velocity (radial up, along flight, along orbit normal).",
        elevation=dict(step_deg=1, share=[round(float(x), 5) for x in el], within={str(k): float(x) for k, x in level.items()}),
        azimuth=dict(step_deg=5, start_deg=-180, share=[round(float(x), 5) for x in az], within_of_ahead={str(k): x for k, x in ahead.items()}, sunward="negative" if frame(0)[0][2] < 0 else "positive"),
        moment=dict(solar_longitude_deg=lon, argument_of_latitude_deg=float(np.degrees(phase[k])), sun=sun.tolist(), flat=flat.tolist(), standing=stand.tolist(),
                    seen_share=seen[k].tolist(), drawn_share=drawn, directions=np.round(d.T, 4).tolist()),
        yearly_share=mean.tolist(), physical_m2=[a0, a1], breakeven_isotropic_share=even)
    (ROOT / "results" / "radiator_stream.json").write_text(json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print("level", level, "ahead", ahead, "even", even, "sun", sun, "flat", flat, "stand", stand)
    print("az", [(int(a), round(float(x), 3)) for a, x in zip(az_edges, az) if x > .004])


if __name__ == "__main__":
    main()
