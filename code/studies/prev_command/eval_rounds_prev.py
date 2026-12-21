"""Evaluation of the saved networks of one run of studies/prev_command/ (PLAN.md): a copy of `studies/consistent_rate/eval_rounds.py` for the runs P1, P2 and P3.

    python -B studies/prev_command/eval_rounds_prev.py --arm P1|P2|P3 --seeds 0 1 2 --workers 2       (run from the repository root)

Differences from the original, and only these: the arm name is P1, P2 or P3 (it names the folders `run/<arm>_s<seed>/` and the output files), the default run
folder is `studies/prev_command/run`, and the network is always queried at every control step (hold 1), which is the mode of arm C.  The track groups, the
evaluation function (`studies/consistent_rate/evalcore.py`, imported), the version choice and the three versions of the full evaluation are the original ones.

For every seed the nine networks `ckpt_<tag>.npz` (bc, dagger1 ... dagger8) of `run/<arm>_s<seed>/` are evaluated driving alone (no safety layer).

1. Per round: the 4 validation tracks, the 9 never-trained pool tracks and the 8 heavily trained tracks.  -> `evalrounds_<ARM>_s<seed>.json`
2. Version choice (written before any run, PLAN.md): score = 100 x (validation tracks completed) + 10 x (mean fitness over the validation
   tracks), fitness as `train.fitness` (T_ref from `train.reference_times`); in the order bc, dagger1 ... dagger8 a version replaces the
   current best only if its score is strictly larger.  -> `selection_<ARM>_s<seed>.json`
3. Full evaluation (all 275 tracks) of three versions: bc, dagger8 and the chosen one.  -> `evalfull_<ARM>_s<seed>.json`

No test track is evaluated (evalcore refuses them).  `--limit N` keeps the first N tracks of every group; it is for smoke tests only and is
recorded in the output.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))      # evalcore (imported, not copied)

import evalcore as EC                           # also puts methods/G and the repository root on sys.path
import dagger as DG
import obs_lib as OL
import train as TR


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["P1", "P2", "P3"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--run-dir", default=str(ROOT / "studies" / "prev_command" / "run"))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--track-dir", default=None, help="folder of links to the tracks (default <run-dir>/track_dir)")
    ap.add_argument("--limit", type=int, default=None, help="smoke tests only: first N tracks of every group")
    ap.add_argument("--tags", nargs="*", default=None, help="smoke tests only: subset of the nine tags")
    ap.add_argument("--skip-full", action="store_true", help="smoke tests only: do not run the 275-track evaluation")
    a = ap.parse_args()
    a.workers = max(1, min(a.workers, 2))
    run = Path(a.run_dir)
    hold_sel = 1                                      # the network is queried at every control step
    holds = [1]
    tags_wanted = a.tags or EC.TAGS
    EC.install(a.track_dir or run / "track_dir")
    g_real = EC.groups(False)
    g_full = EC.groups(True)
    if a.limit:
        g_real = {k: v[:a.limit] for k, v in g_real.items()}
        g_full = {k: v[:a.limit] for k, v in g_full.items()}
    val = g_real["VAL"]
    t0 = time.time()
    for seed in a.seeds:
        d = run / f"{a.arm}_s{seed}"
        ck = {t: d / f"ckpt_{t}.npz" for t in tags_wanted}
        missing = [t for t, p in ck.items() if not p.exists()]
        if missing:
            raise SystemExit(f"missing checkpoints in {d}: {missing}")
        for t, p in ck.items():
            OL.NumpyMLP(str(p))                      # must load with the loader policy.py uses
        shas = {t: sha(p) for t, p in ck.items()}

        # ---- 1. per round
        jobs = [dict(tag=t, weights=str(p.resolve()), hold=h, track=tr, group=gname)
                for t, p in ck.items() for h in holds for gname, trs in g_real.items() for tr in trs]
        rows = DG.pmap(EC.job, jobs, a.workers)
        out = {"arm": a.arm, "seed": seed, "limit": a.limit, "holds": holds, "select_hold": hold_sel, "ckpt_sha256": shas,
               "groups": g_real, "rows": rows}
        (run / f"evalrounds_{a.arm}_s{seed}.json").write_text(json.dumps(out, indent=1))

        # ---- 2. version choice
        tref = TR.reference_times(val)
        det, best, best_tag = {}, None, None
        for t in tags_wanted:
            vr = [r for r in rows if r["tag"] == t and r["hold"] == hold_sel and r["group"] == "VAL"]
            assert len(vr) == len(val)
            nv = sum(int(r["valid"]) for r in vr)
            fit = [0.0 if r.get("error") else TR.fitness(r, tref.get(r["track"])) for r in vr]      # an error row has no distance: fitness 0 (flagged below)
            score = 100.0 * nv + 10.0 * (sum(fit) / len(fit))
            det[t] = {"val_error_rows": sum(1 for r in vr if r.get("error")), "val_completed": nv, "mean_fitness": sum(fit) / len(fit), "score": score,
                      "fitness": {r["track"]: f for r, f in zip(vr, fit)}}
            if best is None or score > best:
                best, best_tag = score, t
        n_err_rows = sum(1 for r in rows if r.get("error"))
        sel = {"n_error_rows_in_rounds": n_err_rows, "arm": a.arm, "seed": seed, "limit": a.limit, "hold": hold_sel, "rule": "score = 100 * val_completed + 10 * mean_fitness; "
               "order bc, dagger1..dagger8; replace only if strictly larger", "t_ref": tref, "versions": det, "chosen": best_tag,
               "best_possible_val_completed": max(v["val_completed"] for v in det.values())}
        (run / f"selection_{a.arm}_s{seed}.json").write_text(json.dumps(sel, indent=1))
        print(f"arm {a.arm} seed {seed}: chosen {best_tag}, val completed " + " ".join(f"{t}:{det[t]['val_completed']}" for t in tags_wanted), flush=True)

        # ---- 3. full evaluation of bc, dagger8, chosen
        if not a.skip_full:
            labels = {"bc": "bc", "dagger8": "dagger8" if "dagger8" in ck else tags_wanted[-1], "chosen": best_tag}
            uniq = sorted(set(labels.values()), key=EC.TAGS.index)
            jobs = [dict(tag=t, weights=str(ck[t].resolve()), hold=hold_sel, track=tr, group=gname)
                    for t in uniq for gname, trs in g_full.items() for tr in trs]
            frows = DG.pmap(EC.job, jobs, a.workers)
            out = {"arm": a.arm, "seed": seed, "limit": a.limit, "hold": hold_sel, "labels": labels, "ckpt_sha256": {t: shas[t] for t in uniq},
                   "groups": g_full, "rows": frows, "n_errors": sum(1 for r in frows if r["error"])}
            (run / f"evalfull_{a.arm}_s{seed}.json").write_text(json.dumps(out, indent=1))
            print(f"arm {a.arm} seed {seed}: full evaluation {len(frows)} rows, errors {out['n_errors']}", flush=True)
    print(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
