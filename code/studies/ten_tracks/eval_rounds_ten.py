"""Evaluation of the saved networks of the ten-track runs (studies/ten_tracks/PLAN.md): the structure of `studies/consistent_rate/eval_rounds.py`, steps 1 to 3.

    python -B studies/ten_tracks/eval_rounds_ten.py --seeds 0 1 2 --workers 2       (run from the repository root)

Differences from the original, and only these: the folders are `run/ten_s<seed>/`, the output files are `*_ten_s<seed>.json`, the version choice is not a new rule
(the chosen version is the one `methods/G/train.py` kept as `policy_alone.npz`, the way the networks of the paper were chosen; its tag is read from the training log), and the full
evaluation is at hold 1 only.  The track groups and the evaluation function are those of `studies/consistent_rate/evalcore.py` (imported, not copied; it refuses test tracks).
The network is driving alone (no safety layer).

For every seed the nine networks `ckpt_<tag>.npz` (bc, dagger1 ... dagger8) of `run/ten_s<seed>/` are evaluated:

1. Per round, on the 21 real tracks: the 4 validation tracks, the 9 real tracks of the original unused group (two of them, catalunya and montreal, are taught in these runs) and the 8 original
   heavily trained tracks.  Every control step (hold 1, the evaluation of the paper) and, as a description, hold 5 (the way the network is trained).  -> `evalrounds_ten_s<seed>.json`
2. Version choice: the tag of the last row of `train_log.jsonl` that has `best_alone` true (what `train.py` saved as `policy_alone.npz`); checked against the `meta_tag` of `policy_alone.npz`
   and against the weights of the checkpoint of that tag.  -> `selection_ten_s<seed>.json`
3. Full evaluation (all 275 non-test tracks, hold 1) of three versions: bc, dagger8 (the last round) and the chosen one.  -> `evalfull_ten_s<seed>.json`

`--limit N` keeps the first N tracks of every group; `--tags`, `--skip-full` select a subset; they are for smoke tests only and are recorded in the output.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))

import evalcore as EC                           # also puts methods/G and the repository root on sys.path
import dagger as DG
import obs_lib as OL


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def chosen_tag(folder):
    """The version `train.py` kept as policy_alone.npz: the tag of the last log row with best_alone true.  Returns (tag, meta_tag of policy_alone.npz, weights equal)."""
    rows = [json.loads(l) for l in (folder / "train_log.jsonl").read_text().splitlines() if l.strip()]
    best = [("bc" if r["stage"] == "bc" else f"dagger{r['round']}") for r in rows if r.get("best_alone")]
    tag = best[-1]
    pa = np.load(folder / "policy_alone.npz", allow_pickle=True)
    if not (folder / f"ckpt_{tag}.npz").exists():
        return tag, str(pa["meta_tag"]), None, best
    ck = np.load(folder / f"ckpt_{tag}.npz", allow_pickle=True)
    same = all(np.array_equal(pa[k], ck[k]) for k in pa.files if not k.startswith("meta_"))
    return tag, str(pa["meta_tag"]), bool(same), best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--track-dir", default=None, help="folder of links to the tracks (default <run-dir>/track_dir)")
    ap.add_argument("--limit", type=int, default=None, help="smoke tests only: first N tracks of every group")
    ap.add_argument("--tags", nargs="*", default=None, help="smoke tests only: subset of the nine tags")
    ap.add_argument("--skip-full", action="store_true", help="smoke tests only: do not run the 275-track evaluation")
    a = ap.parse_args()
    a.workers = max(1, min(a.workers, 2))
    run = Path(a.run_dir)
    holds = [1, 5]
    tags_wanted = a.tags or EC.TAGS
    EC.install(a.track_dir or run / "track_dir")
    g_real = EC.groups(False)
    g_full = EC.groups(True)
    if a.limit:
        g_real = {k: v[:a.limit] for k, v in g_real.items()}
        g_full = {k: v[:a.limit] for k, v in g_full.items()}
    t0 = time.time()
    for seed in a.seeds:
        d = run / f"ten_s{seed}"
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
        out = {"seed": seed, "limit": a.limit, "holds": holds, "select_hold": 1, "ckpt_sha256": shas, "groups": g_real, "rows": rows}
        (run / f"evalrounds_ten_s{seed}.json").write_text(json.dumps(out, indent=1))

        # ---- 2. version choice (the one train.py kept; no new rule)
        tag, meta_tag, same_w, all_best = chosen_tag(d)
        sel = {"seed": seed, "limit": a.limit, "rule": "the version methods/G/train.py saved as policy_alone.npz: the last log row with best_alone true", "chosen": tag,
               "policy_alone_meta_tag": meta_tag, "policy_alone_weights_equal_checkpoint": same_w, "best_alone_rows": all_best,
               "n_error_rows_in_rounds": sum(1 for r in rows if r.get("error"))}
        (run / f"selection_ten_s{seed}.json").write_text(json.dumps(sel, indent=1))
        print(f"seed {seed}: chosen {tag} (policy_alone meta tag {meta_tag}, weights equal {same_w}); validation completed at hold 1: "
              + " ".join(f"{t}:{sum(int(r['valid']) for r in rows if r['tag'] == t and r['hold'] == 1 and r['group'] == 'VAL')}" for t in tags_wanted), flush=True)

        # ---- 3. full evaluation of bc, dagger8, chosen (hold 1)
        if not a.skip_full:
            labels = {"bc": "bc", "dagger8": "dagger8" if "dagger8" in ck else tags_wanted[-1], "chosen": tag}
            uniq = sorted(set(labels.values()), key=EC.TAGS.index)
            if any(t not in ck for t in uniq):
                raise SystemExit(f"the full evaluation needs the versions {uniq}")
            jobs = [dict(tag=t, weights=str(ck[t].resolve()), hold=1, track=tr, group=gname)
                    for t in uniq for gname, trs in g_full.items() for tr in trs]
            frows = DG.pmap(EC.job, jobs, a.workers)
            out = {"seed": seed, "limit": a.limit, "hold": 1, "labels": labels, "ckpt_sha256": {t: shas[t] for t in uniq},
                   "groups": g_full, "rows": frows, "n_errors": sum(1 for r in frows if r["error"])}
            (run / f"evalfull_ten_s{seed}.json").write_text(json.dumps(out, indent=1))
            print(f"seed {seed}: full evaluation {len(frows)} rows, errors {out['n_errors']}", flush=True)
    print(f"done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
