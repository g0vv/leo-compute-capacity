"""Development aid: time each stage of building and running one engine."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import numpy as np, sympy as sp
import leocc.engine as E
from leocc.engine import active_species, debris_species, rocket_body_species
from pyssem.model import Model

n_shells = int(sys.argv[1]) if len(sys.argv) > 1 else 16
T = [time.time()]
def lap(tag):
    T.append(time.time()); print(f"{tag:28s} {T[-1]-T[-2]:8.1f} s", flush=True)

classes = sorted([(0.00141372, 0.005), (0.03, 0.02), (0.5, 0.06), (20.0, 0.3), (300.0, 1.0), (575.0, 3.43), (2333.3, 12.88)])
species = [active_species("S", 2333.3, 12.88, 5, 0.99), active_species("A", 575.0, 3.43, 5, 0.99),
           rocket_body_species(1400.0, 2.0), debris_species([m for m, _ in classes], [r for _, r in classes])]
model = Model(start_date="01/01/2027", simulation_duration=100, steps=101, min_altitude=300, max_altitude=1100,
              n_shells=n_shells, launch_function="Constant", integrator="BDF", density_model="static_exp_dens_func",
              LC=0.01, v_imp=10.0, fragment_spreading=True, parallel_processing=False, baseline=True,
              indicator_variables=None, launch_scenario=None)
lap("Model()")
model.configure_species(species); lap("configure_species")
P = model.scenario_properties
from pyssem.utils.simulation.build_run_model_helpers import process_species_terms, process_collision_terms, process_drag_and_density
P.full_lambda, P.full_Cdot_PMD, P.drag_term_upper, P.drag_term_cur = process_species_terms(P); lap("species terms")
P.equations, _, _, _ = process_collision_terms(P); lap("collision terms (sum)")
P.full_drag, P.sym_drag = process_drag_and_density(P, P.drag_term_upper, P.drag_term_cur); lap("drag")
eqs = P.equations + P.full_drag; lap("add drag")
flat = [eqs[i, j] for j in range(eqs.cols) for i in range(eqs.rows)]
print("states:", len(flat), " ops in eq[0]:", sp.count_ops(flat[0]), " max ops:", max(sp.count_ops(e) for e in flat), flush=True); lap("count ops")
f = sp.lambdify(P.all_symbolic_vars, flat, "numpy", cse=False); lap("lambdify no cse")
x = np.ones(len(flat)); 
for _ in range(20): f(*x)
lap("20 rhs calls")
