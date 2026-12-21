"""D4 of studies/prev_command/PLAN.md: the last-round network (dagger8) of every P2 run driving with its previous-command inputs taken away.  Descriptive; no threshold;
it enters no reading.

    .venv/bin/python -B studies/prev_command/eval_d4.py [--run-dir DIR] [--seeds 0 1 2] [--workers 2]       (run from the repository root)

For every seed present, `run/P2_s<seed>/ckpt_dagger8.npz` is copied twice into `run/d4/`: (i) with the first-layer weights of inputs 7 and 8 set to 0 ("zero78": both previous
commands are 0 when driving), (ii) with the weights of input 7 only set to 0 ("zero7": the previous steering command is 0 when driving).  Setting a first-layer weight column to 0
is the same as giving the input 0.  Each variant is evaluated once on all 275 non-test tracks, network alone, every control step (the evaluation of `eval_rounds_prev.py`;
`studies/consistent_rate/evalcore.py` is imported).  Output: `run/d4_P2_s<seed>.json`.  No training, no choice of a version.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))
import evalcore as EC
import dagger as DG

VARIANTS = {"zero78": (7, 9), "zero7": (7, 8)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, default=None, help="smoke tests only: first N tracks of every group")
    ap.add_argument("--tag", default="dagger8", help="smoke tests only")
    a = ap.parse_args()
    run = Path(a.run_dir)
    workers = max(1, min(a.workers, 2))
    EC.install(run / "track_dir")
    g_full = EC.groups(True)
    if a.limit:
        g_full = {k: v[:a.limit] for k, v in g_full.items()}
    (run / "d4").mkdir(exist_ok=True)
    for seed in a.seeds:
        src = run / f"P2_s{seed}" / f"ckpt_{a.tag}.npz"
        if not src.exists():
            raise SystemExit(f"missing {src}")
        z = dict(np.load(src))
        paths = {}
        for name, (c0, c1) in VARIANTS.items():
            y = dict(z)
            y["W0"] = z["W0"].copy()
            y["W0"][:, c0:c1] = 0.0
            p = run / "d4" / f"P2_s{seed}_{a.tag}_{name}.npz"
            np.savez(p, **y)
            paths[name] = p
        jobs = [dict(tag=name, weights=str(p.resolve()), hold=1, track=tr, group=gname) for name, p in paths.items() for gname, trs in g_full.items() for tr in trs]
        rows = DG.pmap(EC.job, jobs, workers)
        out = {"arm": "P2", "seed": seed, "source": str(src.relative_to(ROOT)) if src.is_absolute() else str(src), "source_tag": a.tag, "limit": a.limit,
               "variants": {n: [c0, c1] for n, (c0, c1) in VARIANTS.items()}, "sha256": {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in paths.items()},
               "groups": g_full, "rows": rows, "n_errors": sum(1 for r in rows if r["error"])}
        (run / f"d4_P2_s{seed}.json").write_text(json.dumps(out, indent=1))
        print(f"D4 seed {seed}: {len(rows)} rows, errors {out['n_errors']}", flush=True)


if __name__ == "__main__":
    main()
