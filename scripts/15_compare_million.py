"""This model against the model of the Starlitics /million page, shell by shell.

The page answers "How many can each shell hold?" with its own model (JavaScript, public/million/model.js
of the site): the largest fleet for which one tracked fragment leads to fewer than one new one (R < 1),
with the Sun quiet, as a cycle, or active; and the largest fleet that "keeps flying to 2100".
scripts/15_million_page_model.mjs runs that model unchanged in node for a satellite like ours
(2,333 kg, 521 m2, 19.4% of hits lethal, 1% left dead) and writes results/million_page_model.json.

This script puts our ceilings beside it, in satellites of 175 kW, and moves our model step by step
towards the page's assumptions to see which difference explains the gap:
  the Sun        static profile of the sweep -> NRLMSISE-00 at F10.7 = 110 (equal to the 11-year cycle
                 within 10%, see results/solar_cycle.json)
  the horizon    30 times today's fragments within 50 years -> within 200 years (R < 1 is the limit
                 of an endless horizon)
  the panels     what crosses a panel is slowed and mostly re-enters -> it breaks up with the piece of
                 panel in its path and stays in orbit (plate_rule="thin", the rule of our withdrawn
                 first run) -> the panel answers like a solid body, ejecta of projectile mass x v^2
                 (plate_rule="thick": an upper bound; the page applies this to dead satellites only)
A ceiling of 0.05 GW (286 satellites) is the floor of the search: read it as "fewer than".
Writes results/compare_million.json.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc.design import Design

spec = importlib.util.spec_from_file_location("sweep", ROOT / "scripts" / "03_unit_size_sweep.py")
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

KW = 175.0
SHELLS = [575.0, 725.0, 975.0]
OURS = {
    "sweep baseline (static air, 50 years, panels slow debris)": {},
    "+ Sun as over a cycle (F10.7 = 110)": {"atmosphere": "msis:110"},
    "+ 200 years": {"atmosphere": "msis:110", "years": 200},
    "+ panels do not slow debris (our withdrawn rule)": {"atmosphere": "msis:110", "years": 200, "plate_rule": "thin"},
    "+ panels answer like a solid body (upper bound)": {"atmosphere": "msis:110", "years": 200, "plate_rule": "thick"},
    "the same with a quiet Sun throughout (F10.7 = 70)": {"atmosphere": "msis:70", "years": 200, "plate_rule": "thick"},
}
# on the page every satellite ended by small debris stays in orbit dead; in ours only those hit on the bus
PAGE_CASES = {"": "our 175 kW unit (2,333 kg, 521 m2, 19.4% lethal, 1% left dead)",
              ", bus only": "our unit, lethal at the bus only (4.0%)"}


def one(job):
    name, shell = job
    cap, ok = sweep.ceiling(Design(), KW, dict(OURS[name], shell_km=shell, exact_jacobian=True), {})
    return name, shell, cap, ok


def main():
    import multiprocessing as mp
    page = json.loads((ROOT / "results" / "million_page_model.json").read_text())
    pair = lambda v: [v[0] + v[1], v[2] + v[3], v[4] + v[5]]          # the two filed shells of each band
    rows = {}
    for suffix, case in PAGE_CASES.items():
        c = page["cases"][case]
        rows["R < 1, Sun as a cycle" + suffix] = pair([x["cycle"] for x in c["capacity_R1"]])
        rows["R < 1, quiet Sun (F10.7 = 70)" + suffix] = pair([x["quiet"] for x in c["capacity_R1"]])
        rows["R < 1, active Sun (F10.7 = 150)" + suffix] = pair([x["active"] for x in c["capacity_R1"]])
        rows["keeps flying to 2100" + suffix] = pair(c["keeps_flying_to_2100"])
    path = ROOT / "results" / "compare_million.json"
    old = json.loads(path.read_text()).get("ours_gw", {}) if path.exists() else {}     # computed before: not again
    out = {"unit_kw": KW, "bands_km": ["550-600", "700-750", "950-1,000"],
           "page_shells": page["shells"], "page_made": page["made"], "page_satellites": rows,
           "page_r_today": c["rToday"], "ours_satellites": {}, "ours_gw": {n: dict(old.get(n, {})) for n in OURS}}
    jobs = [(n, s) for n in OURS for s in SHELLS if str(int(s)) not in out["ours_gw"][n]]
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 2) as pool:
        for name, shell, cap, ok in pool.imap_unordered(one, jobs):
            out["ours_gw"][name][str(int(shell))] = cap
    for n in OURS:
        out["ours_satellites"][n] = [out["ours_gw"][n][str(int(s))] * 1e6 / KW for s in SHELLS]
    w = max(len(n) for n in list(OURS) + list(out["page_satellites"]))
    print(" " * (w + 8) + "".join(f"{b:>14s}" for b in out["bands_km"]))
    for n in OURS:
        print(f"ours    {n:{w}s}" + "".join(f"{x:14,.0f}" for x in out["ours_satellites"][n]))
    for n, v in out["page_satellites"].items():
        print(f"page    {n:{w}s}" + "".join(f"{x:14,.0f}" for x in v))
    path.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
