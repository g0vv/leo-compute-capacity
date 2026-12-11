"""What other operators plan for the same heights, and what it does to the ceiling.

data/reference/other_constellations_2026-12.json lists constellations licensed, filed or announced
for 300-1,100 km (a survey of public sources, 2026-12-11; each row says who granted what and how
well the number is confirmed). Three scenarios, each added to today's active satellites over ten
years, every new satellite taken as one of today's typical active satellites (575 kg, the
cross-section of a Starlink's bus, five years of service, 99% brought down), which understates
the large compute satellites among the filings:

  licensed       what a regulator has granted, less what already flies
  and pending    the same and the applications pending at the FCC
  on paper       every row: licences, pending applications, ITU filings, programmes, announcements;
                 most of it will never fly, so this is an upper bound, not a forecast

For each: 50 years with no compute fleet at all, then the ceiling at AI1's size (175 kW) for the
shells nearest to the three filed bands. Writes results/other_constellations.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design
from leocc.scenario import H_EDGES, background, run_case

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

KW = 175.0
SHELLS = [575.0, 725.0, 975.0]
EDGES = np.asarray(H_EDGES, dtype=float)


def added(classes):
    """Satellites per shell still to be launched by the systems of the given status classes."""
    data = json.loads((ROOT / "data" / "reference" / "other_constellations_2026-12.json").read_text(encoding="utf-8"))
    add = np.zeros(len(EDGES) - 1)
    for s in data["systems"]:
        if classes is not None and s["status_class"] not in classes:
            continue
        total = s["satellites_total"] or 0
        shells = s["shells"] or []
        known = sum(x["satellites"] or 0 for x in shells)
        unknown = [x for x in shells if x.get("satellites") is None]
        still = max(0.0, 1.0 - (s.get("in_orbit") or 0) / total) if total else 0.0
        for x in shells:
            n = x["satellites"] if x.get("satellites") is not None else max(0.0, total - known) / len(unknown)
            if x.get("altitude_range_km"):
                lo, hi = x["altitude_range_km"]
            elif x.get("altitude_km") is not None:
                lo = hi = x["altitude_km"]
            else:
                continue
            if hi <= lo:                                             # one height
                k = int(np.searchsorted(EDGES, lo, side="right") - 1)
                if 0 <= k < len(add) and EDGES[0] <= lo < EDGES[-1]:
                    add[k] += n * still
            else:                                                    # several shells summed: spread evenly over the range
                over = np.clip(np.minimum(EDGES[1:], hi) - np.maximum(EDGES[:-1], lo), 0.0, None)
                add += n * still * over / (hi - lo)
    return add


CASES = {"licensed by a regulator": ("licensed",),
         "licensed, and pending at the FCC": ("licensed", "filed_not_granted"),
         "everything on paper": None}


def extra(name):
    return {"others_add": added(CASES[name]).tolist()} if name != "today" else {}


def alone(name):
    """50 years with no compute fleet: the year the fragments pass 30 times today's, and their growth."""
    o = run_case(unit_kw=KW, total_gw=0.0, exact_jacobian=True, **extra(name))
    f = o["fragments_1_10cm"]
    return name, {"runaway_year": o["runaway_year"], "fragments_1_10cm_growth": f[-1] / f[0]}


def one(job):
    name, shell = job
    cap, ok = sweep.ceiling(Design(), KW, dict(extra(name), shell_km=shell, exact_jacobian=True), {})
    return name, shell, cap, ok


def main():
    import multiprocessing as mp
    today = background()[0]["n_active"].values.astype(float)
    path = ROOT / "results" / "other_constellations.json"
    old = json.loads(path.read_text()) if path.exists() else {}                     # computed before: not again
    out = {"unit_kw": KW, "h_edges_km": EDGES.tolist(), "active_today": today.tolist(),
           "added": {n: np.round(added(c)).tolist() for n, c in CASES.items()},
           "without_a_compute_fleet": dict(old.get("without_a_compute_fleet", {})),
           "ceiling_gw": {n: v for n, v in old.get("ceiling_gw", {}).items() if n == "today" or n in CASES}}
    print("shell      today " + "".join(f"{n[:22]:>24s}" for n in CASES))
    for k in range(len(today)):
        print(f"{EDGES[k]:5.0f}-{EDGES[k + 1]:<5.0f}{today[k]:6.0f} " + "".join(f"{out['added'][n][k]:24,.0f}" for n in CASES))
    names = ["today"] + list(CASES)
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as pool:
        for name, res in pool.imap_unordered(alone, [n for n in names if n not in out["without_a_compute_fleet"]]):
            out["without_a_compute_fleet"][name] = res
        # a ceiling means something only where the shells hold without the compute fleet
        jobs = [(n, s) for n in names for s in SHELLS
                if out["without_a_compute_fleet"][n]["runaway_year"] is None and str(int(s)) not in out["ceiling_gw"].get(n, {})]
        for name, shell, cap, ok in pool.imap_unordered(one, jobs):
            out["ceiling_gw"].setdefault(name, {})[str(int(shell))] = {"gw": cap, "bracketed": ok}
    for n in names:
        w = out["without_a_compute_fleet"][n]
        if w["runaway_year"] is not None:
            out["ceiling_gw"].pop(n, None)
            print(f"{n:34s} runs away in year {w['runaway_year']:.0f} with no compute fleet", flush=True)
        else:
            print(f"{n:34s}" + "".join(f"{out['ceiling_gw'][n][str(int(s))]['gw']:9.2f}" for s in SHELLS)
                  + f"   (no fleet: fragments x{w['fragments_1_10cm_growth']:.2f} in 50 years)", flush=True)
    path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
