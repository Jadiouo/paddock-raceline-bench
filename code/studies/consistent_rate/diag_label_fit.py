"""Descriptive diagnostic after the evaluation (PLAN.md, "Fit to the labels"; not a reading): for the version `bc` and the chosen version of a run,
the RMSE of the network output against the label, and the RMSE of "copy the previous command" against the label, on a fixed set of teacher
states: the teacher alone drives the 8 heavily trained tracks without noise (4 episodes per track, fixed random seeds).  The label is the one of
the arm: the original label (5 control steps ahead) for arms A and C, the teacher's command at the current step for arm B.

    python -B studies/consistent_rate/diag_label_fit.py --arm A|B|C --seed S --run-dir studies/consistent_rate/run
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT / "studies" / "consistent_rate"), str(ROOT)]
import dagger as DG
import obs_lib as OL
import teach
import rollout_stepwise as RS
from ruler_v2 import params as prm

TRACKS = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["A", "B", "C"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    ap.add_argument("--episodes", type=int, default=4)
    a = ap.parse_args()
    run = Path(a.run_dir)
    d = run / f"arm{a.arm}_s{a.seed}"
    c = OL.consts_from_params(prm.load_params())
    fn = RS.rollout_job_B if a.arm == "B" else DG.rollout_job
    Xs, Ys = [], []
    for i, t in enumerate(TRACKS):
        job = dict(track=t, n_episodes=a.episodes, seed=31000 + i, beta=1.0, noise=0.0, student=None, ep_min_s=4.0, ep_max_s=30.0, repeat=5,
                   line_s=140.0, cfg={}, plan_dir="data_aux/teacher_plans", launch_ramp_m=150.0, slow_w=1.0)
        r = fn(job)
        Xs.append(r["X"]); Ys.append(r["Y"])
    X, Y = np.concatenate(Xs), np.concatenate(Ys)
    prev = np.stack([teach.to_action(float(x[7]) * c["delta_max"], float(x[8]) * 20000.0, c) for x in X])
    rm = lambda p: np.sqrt(((p - Y) ** 2).mean(0))
    sel = json.loads((run / f"selection_{a.arm}_s{a.seed}.json").read_text())
    out = {"arm": a.arm, "seed": a.seed, "n_states": int(len(X)), "copy_previous_rmse": rm(prev).tolist(), "versions": {}}
    for lab, tag in (("bc", "bc"), ("chosen", sel["chosen"])):
        net = OL.NumpyMLP(str(d / f"ckpt_{tag}.npz"))
        P = np.stack([net(x) for x in X])
        out["versions"][lab] = {"tag": tag, "network_rmse": rm(P).tolist()}
    (run / f"labelfit_{a.arm}_s{a.seed}.json").write_text(json.dumps(out, indent=1))
    print(f"arm {a.arm} seed {a.seed}: label fit on {len(X)} states written", flush=True)


if __name__ == "__main__":
    main()
