"""Consistent-rate retraining (studies/consistent_rate/PLAN.md): one training run of the V-w8 recipe, arm A, B or C.

    python -B studies/consistent_rate/train_consistent.py --arm A|B|C --seed S --out DIR --workers N     (run from the repository root)

The wrapper imports `methods/G/train.py` and changes its behaviour from outside, without editing anything under `methods/G`:

  (a) `train.Run.consider` is wrapped: before the original function runs, the network of every round is saved as `ckpt_<tag>.npz` in
      the output folder (tags bc, dagger1, ..., dagger8).  The original function (its own selection evaluation without hold, with the
      safety-layer term) runs unchanged and stays in `train_log.jsonl`; it is not the selection rule of this check.
  (b) arms B and C: `dagger.rollout_job` is replaced by `rollout_stepwise.rollout_job_B` / `rollout_job_C` (the network is queried at every
      control step; the exact differences are listed in that module).  Arm A leaves training unchanged.

All other arguments of `train.main` are those of `studies/rg2_eval/run/cmds/run_w8.sh`.  The folder must not hold a train_log.jsonl yet.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))
sys.path.insert(0, str(ROOT))

TRAIN_TRACKS = ("austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,"
                "saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["A", "B", "C"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--bc-episodes", type=int, default=3000)
    ap.add_argument("--bc-epochs", type=int, default=40)
    ap.add_argument("--dagger-rounds", type=int, default=8)
    ap.add_argument("--dagger-episodes", type=int, default=2000)
    ap.add_argument("--dagger-epochs", type=int, default=20)
    ap.add_argument("--monitor-tracks", type=int, default=3)
    ap.add_argument("--b-noise", choices=["step", "kick"], default=None,
                    help="arm B only, required there: how the block's noise enters a network block (see rollout_stepwise.NET_NOISE)")
    a = ap.parse_args()
    if (a.arm == "B") != (a.b_noise is not None):
        raise SystemExit("--b-noise is required for arm B and not allowed for arms A and C")
    out = Path(a.out)
    if (out / "train_log.jsonl").exists():
        raise SystemExit(f"refused: {out}/train_log.jsonl exists (train.py appends to its log; use an empty folder)")
    out.mkdir(parents=True, exist_ok=True)

    import train as TR
    import dagger as DG

    orig_consider = TR.Run.consider

    def consider(self, ac, tag, meta):
        TR.export_npz(ac, self.out / f"ckpt_{tag}.npz", {**meta, "tag": tag})
        return orig_consider(self, ac, tag, meta)

    TR.Run.consider = consider
    if a.arm in ("B", "C"):
        import rollout_stepwise as RS
        if a.arm == "B":
            RS.NET_NOISE = a.b_noise
        DG.rollout_job = RS.rollout_job_B if a.arm == "B" else RS.rollout_job_C      # dagger.collect looks the name up at call time; pmap forks after this line

    files = sorted(Path(__file__).resolve().parent.glob("*.py"))
    (out / "driver_meta.json").write_text(json.dumps({
        "arm": a.arm, "seed": a.seed, "args": vars(a), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "method_sha256": TR.PROV["method_sha256"], "commit": TR.PROV["commit"],
        "rollout_job": DG.rollout_job.__module__ + "." + DG.rollout_job.__name__,
        "driver_files_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16] for f in files}}, indent=1))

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
