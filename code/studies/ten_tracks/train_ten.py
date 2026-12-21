"""Ten-track retraining (studies/ten_tracks/PLAN.md): one training run of the V-w8 recipe, the original training unchanged, with a different teacher-plan folder.

    python -B studies/ten_tracks/train_ten.py --plan-dir DIR --seed S --out DIR --workers N     (run from the repository root)

This is `studies/consistent_rate/train_consistent.py --arm A` (the original training, rollouts and fits untouched: the network is queried every 5 control steps and
its output is held) with one argument changed: `--plan-dir`.  The argument list of `methods/G/train.py` is that of `studies/rg2_eval/run/cmds/run_w8.sh`, the same
as in `train_consistent.py`; the wrapper that saves the network of every round as `ckpt_<tag>.npz` is a copy of the one there (`consider` is wrapped from outside; nothing
under `methods/G` is edited).

  --plan-dir data_aux/teacher_plans              the original folder: the heavily trained tracks are the 8 plans of `methods/G/teacher/plans` (validity check V)
  --plan-dir studies/ten_tracks/run/plans10      the plan folder of the plan (`build_plan_dir.py`): the same files plus `catalunya.npz` and `montreal.npz` -> 10 heavily trained tracks

`methods/G/train.py` takes as teacher tracks of the real group every name of `--tracks` that has a plan file in `methods/G/teacher/plans` or in `--plan-dir`
(`teach.available_plans`), so adding the two plan files is all it takes: they get an equal share of `--teacher-share` with the others, their mirrored twins
are added by `--mirror-tracks`, the total number of episodes of a round does not change.  The `--tracks` string is the original one (the 17 real training tracks).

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
sys.path.insert(0, str(ROOT))

TRAIN_TRACKS = ("austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,"
                "saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort")
ORIGINAL_PLAN_DIR = "data_aux/teacher_plans"
NEW_TRACKS = ("catalunya", "montreal")


def argv_of(a, out):
    """The argument list of `methods/G/train.py`: that of train_consistent.py (= run_w8.sh) with the plan folder of this run."""
    return ["--tracks", TRAIN_TRACKS,
            "--aux-tracks", "data_aux/teacher/train_set.json", "--aux-dir", "data_aux/tracks", "--plan-dir", a.plan_dir,
            "--launch-ramp-m", "150", "--weighting", "uniform", "--teacher-share", "0.5", "--mirror-tracks", "--select", "alone",
            "--seed", str(a.seed), "--workers", str(a.workers), "--stages", "bc,dagger",
            "--bc-episodes", str(a.bc_episodes), "--bc-epochs", str(a.bc_epochs),
            "--dagger-rounds", str(a.dagger_rounds), "--dagger-episodes", str(a.dagger_episodes), "--dagger-epochs", str(a.dagger_epochs),
            "--monitor-tracks", str(a.monitor_tracks), "--out", str(out)]


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan-dir", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--bc-episodes", type=int, default=3000)
    ap.add_argument("--bc-epochs", type=int, default=40)
    ap.add_argument("--dagger-rounds", type=int, default=8)
    ap.add_argument("--dagger-episodes", type=int, default=2000)
    ap.add_argument("--dagger-epochs", type=int, default=20)
    ap.add_argument("--monitor-tracks", type=int, default=3)
    return ap


def main(argv=None):
    a = parser().parse_args(argv)
    plan_dir = Path(a.plan_dir)
    has_new = [(plan_dir / f"{t}.npz").exists() for t in NEW_TRACKS]
    if a.plan_dir != ORIGINAL_PLAN_DIR and not all(has_new):
        raise SystemExit(f"refused: {a.plan_dir} does not hold the plans of {NEW_TRACKS} (run build_plan_dir.py)")
    if a.plan_dir == ORIGINAL_PLAN_DIR and any(has_new):
        raise SystemExit(f"refused: the original plan folder holds a plan of {NEW_TRACKS}")
    out = Path(a.out)
    if (out / "train_log.jsonl").exists():
        raise SystemExit(f"refused: {out}/train_log.jsonl exists (train.py appends to its log; use an empty folder)")
    out.mkdir(parents=True, exist_ok=True)

    import train as TR

    orig_consider = TR.Run.consider

    def consider(self, ac, tag, meta):
        TR.export_npz(ac, self.out / f"ckpt_{tag}.npz", {**meta, "tag": tag})
        return orig_consider(self, ac, tag, meta)

    TR.Run.consider = consider

    files = sorted(HERE.glob("*.py")) + [ROOT / "studies" / "consistent_rate" / "train_consistent.py"]
    (out / "driver_meta.json").write_text(json.dumps({
        "seed": a.seed, "args": vars(a), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "method_sha256": TR.PROV["method_sha256"], "commit": TR.PROV["commit"],
        "new_plan_sha256": {t: hashlib.sha256((plan_dir / f"{t}.npz").read_bytes()).hexdigest() for t in NEW_TRACKS if (plan_dir / f"{t}.npz").exists()},
        "driver_files_sha256": {f.parent.name + "/" + f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16] for f in files}}, indent=1))
    return TR.main(argv_of(a, out))


if __name__ == "__main__":
    sys.exit(main())
