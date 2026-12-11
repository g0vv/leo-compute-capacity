"""Two small tables for the page, at its baseline (src/leocc/page.py), 175 kW:
the share of the fleet lost to debris each year by how the radiator is flown, and by layer.
Writes results/page_extras.json.
"""
import json, sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from leocc import page
from leocc.design import Design
from leocc.scenario import run_case


def lost(shell, gw, design):
    r = run_case(unit_kw=175.0, total_gw=gw, design=design, **page.settings(shell))
    t = np.asarray(r["t"])
    sel = (t >= 20) & (t <= 30)
    k = np.asarray(r["killed_per_year_small_debris"]) + np.asarray(r["killed_per_year_tracked_objects"])
    return None if r["runaway_year"] is not None else float(np.mean(k[sel]) / r["n_units"])


out = {"unit_kw": 175.0, "gw": 0.5, "lost_share_per_year": {}}
for shell in page.SHELLS:
    out["lost_share_per_year"][str(int(shell))] = {
        att: lost(shell, 0.5, replace(Design(), radiator_attitude=att)) for att in ("edge_on", "tumbling", "face_on")}
    print(shell, out["lost_share_per_year"][str(int(shell))], flush=True)
(ROOT / "results" / "page_extras.json").write_text(json.dumps(out, indent=1))
