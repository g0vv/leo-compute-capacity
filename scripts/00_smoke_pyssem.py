"""Smoke test: run pySSEM's own bundled 'simple' scenario unchanged and time it.

On 2026-12-11 this stops at "Launch file ... does not exist": pySSEM 0.1.dev465 downloads its
reference population from a shared drive that answers 404. That is why src/leocc/engine.py
supplies the starting population itself. Kept to re-check when upstream restores the file.

Usage (from the repository root):  .venv/Scripts/python scripts/00_smoke_pyssem.py
pySSEM stores its reference launch file under ./pyssem/utils/launch/data relative to the
current directory, so this script changes into ./work first.
"""
import json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT / "work")

import pyssem
from pyssem.model import Model

cfg_path = Path(pyssem.__file__).parent / "simulation_configurations" / (sys.argv[1] if len(sys.argv) > 1 else "simple.json")
cfg = json.loads(cfg_path.read_text())
sp = cfg["scenario_properties"]

t0 = time.time()
model = Model(
    start_date=sp["start_date"].split("T")[0], simulation_duration=sp["simulation_duration"], steps=sp["steps"],
    min_altitude=sp["min_altitude"], max_altitude=sp["max_altitude"], n_shells=sp["n_shells"],
    launch_function=sp["launch_function"], integrator=sp["integrator"], density_model=sp["density_model"],
    LC=sp["LC"], v_imp=sp.get("v_imp"), fragment_spreading=sp.get("fragment_spreading", False),
    parallel_processing=False, baseline=sp.get("baseline", False),
    indicator_variables=sp.get("indicator_variables"), launch_scenario=sp["launch_scenario"],
    SEP_mapping=cfg.get("SEP_mapping"),
)
model.configure_species(cfg["species"])
t1 = time.time()
model.run_model()
t2 = time.time()

P = model.scenario_properties
out = P.output
names = P.species_names
n = P.n_shells
print("species:", names)
print("configure s:", round(t1 - t0, 1), " run s:", round(t2 - t1, 1))
print("solver success:", out.success, " steps:", len(out.t))
import numpy as np
y = np.asarray(out.y)
for i, nm in enumerate(names):
    tot = y[i * n:(i + 1) * n, :].sum(axis=0)
    print(f"{nm:>14s}  start {tot[0]:12.1f}  end {tot[-1]:12.1f}")
