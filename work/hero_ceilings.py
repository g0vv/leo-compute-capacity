"""Ceiling (largest power without runaway in 50 years) for every layer, set of assumptions and satellite size of the hero figure."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import importlib.util, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hg", ROOT / "work" / "hero_grid.py")
hg = importlib.util.module_from_spec(spec); spec.loader.exec_module(hg)
from leocc.scenario import run_case          # the snapshot, through hero_grid's path


def one(args):
    shell, preset, kw = args
    design, extra = hg.PRESETS[preset]
    cache, lo, hi = {}, 0.05, 2000.0
    ok = lambda gw: run_case(unit_kw=kw, total_gw=gw, shell_km=shell, design=design, model_cache=cache, **extra)["runaway_year"] is None
    if ok(hi):
        return shell, preset, kw, None
    if not ok(lo):
        return shell, preset, kw, 0.0
    for _ in range(11):
        mid = (lo * hi) ** 0.5
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return shell, preset, kw, lo


if __name__ == "__main__":
    import multiprocessing as mp
    jobs = [(s, p, k) for s in hg.SHELLS for p in hg.PRESETS for k in hg.SIZES]
    out, t0 = {}, time.time()
    with mp.Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool:
        for n, (shell, preset, kw, cap) in enumerate(pool.imap_unordered(one, jobs)):
            out[f"{int(shell)}|{preset}|{kw}"] = None if cap is None else round(cap, 2)
            print(f"{n + 1}/{len(jobs)} {shell} {preset} {kw}: {cap} [{time.time() - t0:.0f} s]", flush=True)
    (ROOT / "work" / "hero_ceilings.json").write_text(json.dumps(out))
