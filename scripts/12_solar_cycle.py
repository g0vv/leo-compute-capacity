"""The Sun: ceilings with NRLMSISE-00 air at a quiet, a middling and an active Sun, and with an 11-year cycle.

The sweep uses pySSEM's static profile (Vallado), which equals NRLMSISE-00 at F10.7 of 130 to 140.
At AI1's size (175 kW), for the shells nearest to the three filed bands. Writes results/solar_cycle.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import atmosphere
from leocc.core import density_vallado
from leocc.design import Design

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

KW = 175.0
SHELLS = [575.0, 725.0, 975.0]
CASES = {
    "static profile of the sweep (Vallado)": {},
    "quiet Sun, F10.7 = 70": {"atmosphere": "msis:70"},
    "middling Sun, F10.7 = 110": {"atmosphere": "msis:110"},
    "active Sun, F10.7 = 150": {"atmosphere": "msis:150"},
    "11-year cycle, 70 to 150": {"atmosphere": "cycle"},      # about ten times slower than a static run
}


def one(job):
    name, shell = job
    cap, ok = sweep.ceiling(Design(), KW, dict(CASES[name], shell_km=shell, exact_jacobian=True), {})
    return name, shell, cap, ok


def main():
    import multiprocessing as mp
    h = np.array([400.0, 500, 600, 700, 800, 900, 1000])
    v = density_vallado(h)
    f = atmosphere.nodes()
    table = np.array([atmosphere.density(h, x) for x in f])
    equal = [float(np.interp(np.log(v[k]), np.log(table[:, k]), f)) for k in range(len(h))]
    out = {"unit_kw": KW, "shells_km": SHELLS,
           "vallado_equals_f107": dict(zip([int(x) for x in h], [round(x) for x in equal])),
           "ceiling_gw": {n: {} for n in CASES}}
    print("the static profile equals NRLMSISE-00 at F10.7 =", out["vallado_equals_f107"], flush=True)
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 5) as pool:
        for name, shell, cap, ok in pool.imap_unordered(one, [(n, s) for n in CASES for s in SHELLS]):
            out["ceiling_gw"][name][str(int(shell))] = {"gw": cap, "bracketed": ok}
            print(f"{name:40s} {shell:6.0f} km {cap:8.2f} GW{'' if ok else ' (outside the search range)'}", flush=True)
            (ROOT / "results" / "solar_cycle.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
