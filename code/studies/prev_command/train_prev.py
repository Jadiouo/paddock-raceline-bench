"""Previous-command retraining (studies/prev_command/PLAN.md): one training run of the V-w8 recipe in the way of arm C of
`studies/consistent_rate/`, with both previous commands removed (P1), masked at random in training (P2), only the previous steering command removed (P3), or untouched (OFF, the validity check).

    python -B studies/prev_command/train_prev.py --mode OFF|P1|P2|P3 [--mask-prob 0.5] --seed S --out DIR --workers N     (run from the repository root)

Everything is the one of `studies/consistent_rate/train_consistent.py --arm C`: the same argument list of `methods/G/train.py`, the same rollout job
(`studies/consistent_rate/rollout_stepwise.py: rollout_job_C`, imported, not copied), the same wrapper that saves the network of every round as
`ckpt_<tag>.npz`.  The only change is the supervised fit: `dagger.fit` is replaced by `fit_masked.make_fit(mode, p)`, a copy of it with the masking of the
two inputs "previous steering command" and "previous throttle/brake command" (see that file).  `methods/G` and `studies/consistent_rate` are not edited.

The folder must not hold a train_log.jsonl yet.  `--bc-episodes`, `--bc-epochs`, `--dagger-rounds`, `--dagger-episodes`, `--dagger-epochs` are for the validity
check (`--dagger-rounds 1`) and smoke tests; the runs of the plan use the defaults.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

TRAIN_TRACKS = ("austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,"
                "saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["OFF", "P1", "P2", "P3"])
    ap.add_argument("--mask-prob", type=float, default=None, help="P2 only, required there")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--bc-episodes", type=int, default=3000)
    ap.add_argument("--bc-epochs", type=int, default=40)
    ap.add_argument("--dagger-rounds", type=int, default=8)
    ap.add_argument("--dagger-episodes", type=int, default=2000)
    ap.add_argument("--dagger-epochs", type=int, default=20)
    ap.add_argument("--monitor-tracks", type=int, default=3)
    a = ap.parse_args(argv)
    if (a.mode == "P2") != (a.mask_prob is not None):
        raise SystemExit("--mask-prob is required for P2 and not allowed for OFF, P1 and P3")
    out = Path(a.out)
    if (out / "train_log.jsonl").exists():
        raise SystemExit(f"refused: {out}/train_log.jsonl exists (train.py appends to its log; use an empty folder)")
    out.mkdir(parents=True, exist_ok=True)

    import train as TR
    import dagger as DG
    import rollout_stepwise as RS
    import fit_masked as FM

    orig_consider = TR.Run.consider

    def consider(self, ac, tag, meta):
        TR.export_npz(ac, self.out / f"ckpt_{tag}.npz", {**meta, "tag": tag})
        return orig_consider(self, ac, tag, meta)

    TR.Run.consider = consider
    DG.rollout_job = RS.rollout_job_C                          # arm C: dagger.collect looks the name up at call time; pmap forks after this line
    DG.fit = FM.make_fit(a.mode, a.mask_prob, out / "mask_log.jsonl")      # train.py calls dagger.fit(...) at call time

    files = sorted(HERE.glob("*.py")) + [ROOT / "studies" / "consistent_rate" / n for n in ("rollout_stepwise.py", "evalcore.py", "train_consistent.py")]
    (out / "driver_meta.json").write_text(json.dumps({
        "mode": a.mode, "mask_prob": a.mask_prob, "seed": a.seed, "args": vars(a), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "method_sha256": TR.PROV["method_sha256"], "commit": TR.PROV["commit"],
        "rollout_job": DG.rollout_job.__module__ + "." + DG.rollout_job.__name__, "fit": DG.fit.__module__ + ".make_fit",
        "driver_files_sha256": {f.parent.name + "/" + f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16] for f in files}}, indent=1))

    # the argument list of studies/consistent_rate/train_consistent.py (arm C), which is that of studies/rg2_eval/run/cmds/run_w8.sh
    argv = ["--tracks", TRAIN_TRACKS,
            "--aux-tracks", "data_aux/teacher/train_set.json", "--aux-dir", "data_aux/tracks", "--plan-dir", "data_aux/teacher_plans",
            "--launch-ramp-m", "150", "--weighting", "uniform", "--teacher-share", "0.5", "--mirror-tracks", "--select", "alone",
            "--seed", str(a.seed), "--workers", str(a.workers), "--stages", "bc,dagger",
            "--bc-episodes", str(a.bc_episodes), "--bc-epochs", str(a.bc_epochs),
            "--dagger-rounds", str(a.dagger_rounds), "--dagger-episodes", str(a.dagger_episodes), "--dagger-epochs", str(a.dagger_epochs),
            "--monitor-tracks", str(a.monitor_tracks), "--out", str(out)]
    return TR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
