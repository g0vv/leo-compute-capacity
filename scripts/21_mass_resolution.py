"""Check sensitivity to mass resolution. Run as a separate process after script 20."""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("paired", Path(__file__).with_name("20_paired_runs.py"))
paired = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paired)
from leocc import scenario


def main():
    directory = paired.ROOT / "results"
    coarse = json.loads((directory / "paired_runs.json").read_text())["rows"]
    # Preserve the lower cutoff, tracking boundary, catalogue breaks and open tail.
    # This process has no cached fragment classes or models when it starts.
    edges = scenario.FRAG_EDGES
    fine = sorted(edges + [(a * b) ** 0.5 for a, b in zip(edges, edges[1:]) if b <= 50])
    scenario.FRAG_EDGES = fine
    control = paired.run(("baseline", 575, 175, 0))
    rows = []
    for case in ("baseline", "linear_body"):
        for shell in paired.page.SHELLS:
            for kw in (10, 175, 1000):
                ref = next(r for r in coarse if r["case"] == case and r["shell_km"] == shell
                           and r["unit_kw"] == kw and r["target_gw"] == 1)
                row = paired.run((case, shell, kw, 1))
                if row["stop_year"] is None:
                    assert row["times"] == control["times"] and row["times"][-1] == 50
                    diff = np.subtract(row["fragments"], control["fragments"])
                    row["excess_fragment_years"] = float(np.trapezoid(diff, row["times"]))
                row["coarse_fragment_years"] = ref.get("excess_fragment_years")
                row["coarse_stop_year"] = ref["stop_year"]
                rows.append(row)
    data = dict(coarse_edges_kg=edges, fine_edges_kg=fine, control=control, rows=rows)
    (directory / "mass_resolution.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(len(rows), "comparisons, 12 vs 23 mass classes")


if __name__ == "__main__":
    main()
