"""Descriptive diagnostics of studies/prev_command/PLAN.md (section "Descriptive diagnostics").  None of them enters a reading or a decision.

    python -B studies/prev_command/diag_prev_command.py [--run-dir DIR] [--cr-run-dir DIR] > run/diag_prev_command.txt      (run from the repository root)

All three use teacher-driven states of the 8 heavily trained tracks and no test or validation track.

D1  Sensitivity.  Fixed states: the teacher alone drives the 8 heavily trained tracks without noise, 4 episodes per track, job seeds 31000 + track index
    (the set of `studies/consistent_rate/diag_label_fit.py`; 11,808 states).  For a network and a group of inputs, the values of the group are replaced in
    every state by those of another state (a random permutation of the 11,808 states; the same 5 permutations, seeds 1000 to 1004, for every network and
    group) and the root mean square change of the two outputs (steering, throttle/brake; action units) is reported, as the mean over the 5 permutations
    with their minimum and maximum.  The groups cover the 33 inputs once: previous steering command (input 7), previous throttle/brake command (input 8), curvature preview (15 to 27, 13 values),
    motion (0, 1, 2, 4: vx, vy, yaw rate, heading error), position (3, 5, 6: lateral offset and the two edge distances), gearbox (9 to 14, 28, 29: gear, engine
    speed, shift flag) and other (30, 31, 32: width ahead, lateral-demand hint, out-lap flag).  Networks: bc and dagger8 and the chosen version of
    arms A and C (`studies/consistent_rate/run/`) and of the runs P1, P2 and P3 (`run/`), every seed present.
D2  Fit to the labels.  On the same states: RMSE of the network output against the label (the original label: the teacher's command at the fifth control step of the window, four steps after the sampled state) and RMSE of "copy the
    previous command" against it (as `diag_label_fit.py`), for the same networks.
D3  Can the previous commands be read off the other 31 inputs?  Teacher-only data of the 8 heavily trained tracks (noise 0.02 and 0.05, 30 episodes per
    track and level, the generation of `diag_label_copy.py`), a 256 x 256 tanh network (31 inputs, the two previous commands as targets, 40 epochs, Adam,
    cosine schedule, batch 512, seed 0; 6 tracks for training, sepang and zandvoort never seen for testing) and a linear least-squares fit.  Reported on
    the test tracks: the share of the variance of each target that is explained (R^2) and the RMSE.  Both fits are simple; a better regressor could
    explain more, so R^2 is a lower bound of what can be read off.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT)]
import dagger as DG
import obs_lib as OL
import teach
from ruler_v2 import params as prm

TRACKS = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
D3_TEST = ["sepang", "zandvoort"]
PERM_SEEDS = (1000, 1001, 1002, 1003, 1004)
GROUPS = {"previous steering command": [7],
          "previous throttle/brake command": [8],
          "curvature preview": list(range(15, 28)),
          "motion": [0, 1, 2, 4],
          "position": [3, 5, 6],
          "gearbox": list(range(9, 15)) + [28, 29],
          "other": [30, 31, 32]}
assert sorted(i for v in GROUPS.values() for i in v) == list(range(OL.OBS_DIM))
CHANNELS = ("steering", "throttle/brake")


def job(track, n, seed, noise):
    return dict(track=track, n_episodes=n, seed=seed, beta=1.0, noise=noise, student=None, ep_min_s=4.0, ep_max_s=30.0, repeat=5, line_s=140.0, cfg={},
                plan_dir="data_aux/teacher_plans", launch_ramp_m=150.0, slow_w=1.0)


def fixed_states(episodes):
    Xs, Ys = [], []
    for i, t in enumerate(TRACKS):
        r = DG.rollout_job(job(t, episodes, 31000 + i, 0.0))
        Xs.append(r["X"]); Ys.append(r["Y"])
    return np.concatenate(Xs), np.concatenate(Ys)


def forward(net, X):
    h = np.asarray(X, dtype=np.float64)
    for i in range(net.n - 1):
        h = np.tanh(h @ net.W[i].T + net.b[i])
    return np.clip(h @ net.W[-1].T + net.b[-1], -1.0, 1.0)


def rms(d):
    return np.sqrt((d ** 2).mean(0))


def find_nets(a):
    """[(label, arm, seed, tag, path)] for every network present."""
    out = []
    for arm in a.arms:
        base = Path(a.run_dir).resolve() if arm in ("P1", "P2", "P3", "V") else Path(a.cr_run_dir).resolve()
        for seed in a.seeds:
            d = base / (f"{arm}_s{seed}" if arm in ("P1", "P2", "P3", "V") else f"arm{arm}_s{seed}")
            selp = base / f"selection_{arm}_s{seed}.json"
            for tag in a.tags:
                if tag == "chosen":
                    if not selp.exists():
                        continue
                    tag_real = json.loads(selp.read_text())["chosen"]
                else:
                    tag_real = tag
                p = d / f"ckpt_{tag_real}.npz"
                if p.exists():
                    out.append((f"{arm}{seed}", arm, seed, tag if tag != "chosen" else f"chosen ({tag_real})", p))
    return out


def d1_d2(a, X, Y):
    c = OL.consts_from_params(prm.load_params())
    prev = np.stack([teach.to_action(float(x[7]) * c["delta_max"], float(x[8]) * 20000.0, c) for x in X])
    copy_rmse = rms(prev - Y)
    perms = [np.random.default_rng(s).permutation(len(X)) for s in PERM_SEEDS]
    res = []
    for label, arm, seed, tag, p in find_nets(a):
        net = OL.NumpyMLP(str(p))
        out0 = forward(net, X)
        row = {"run": label, "arm": arm, "seed": seed, "version": tag, "ckpt": str(Path(p).resolve().relative_to(ROOT)), "output_std": out0.std(0).tolist(),
               "label_rmse": rms(out0 - Y).tolist(), "sensitivity": {}}
        for g, cols in GROUPS.items():
            vals = []
            for pm in perms:
                X2 = X.copy()
                X2[:, cols] = X[pm][:, cols]
                vals.append(rms(forward(net, X2) - out0))
            vals = np.array(vals)
            row["sensitivity"][g] = {"mean": vals.mean(0).tolist(), "min": vals.min(0).tolist(), "max": vals.max(0).tolist()}
        res.append(row)
    return {"n_states": int(len(X)), "perm_seeds": list(PERM_SEEDS), "groups": GROUPS, "copy_previous_command_rmse": copy_rmse.tolist(), "networks": res}


def d3(a):
    import torch
    torch.set_num_threads(1)
    D = {}
    for nz in (0.02, 0.05):
        for i, t in enumerate(TRACKS):
            r = DG.rollout_job(job(t, a.d3_episodes, 11000 + i + (50 if nz > 0.03 else 0), nz))
            D.setdefault(t, []).append(r["X"])
    D = {t: np.concatenate(v) for t, v in D.items()}
    keep = [i for i in range(OL.OBS_DIM) if i not in (7, 8)]
    tr_t = [t for t in TRACKS if t not in D3_TEST]
    Xtr, Xte = np.concatenate([D[t] for t in tr_t]), np.concatenate([D[t] for t in D3_TEST])
    Ttr, Tte = Xtr[:, [7, 8]], Xte[:, [7, 8]]
    Xtr, Xte = Xtr[:, keep], Xte[:, keep]
    var = Tte.var(0)
    out = {"train_samples": int(len(Xtr)), "test_samples": int(len(Xte)), "target_units": "obs units: delta_prev / delta_max, Fx_prev / 20000",
           "test_std": np.sqrt(var).tolist()}
    base = np.sqrt(((Tte - Ttr.mean(0)) ** 2).mean(0))
    out["mean_predictor_rmse"] = base.tolist()
    A = np.c_[Xtr.astype(np.float64), np.ones(len(Xtr))]
    coef = np.linalg.lstsq(A, Ttr.astype(np.float64), rcond=None)[0]
    P = np.c_[Xte.astype(np.float64), np.ones(len(Xte))] @ coef
    mse = ((P - Tte) ** 2).mean(0)
    out["linear"] = {"rmse": np.sqrt(mse).tolist(), "r2": (1 - mse / var).tolist()}
    torch.manual_seed(0)
    net = torch.nn.Sequential(torch.nn.Linear(len(keep), 256), torch.nn.Tanh(), torch.nn.Linear(256, 256), torch.nn.Tanh(), torch.nn.Linear(256, 2))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.d3_epochs)
    Xt, Yt = torch.as_tensor(Xtr), torch.as_tensor(Ttr)
    for _ in range(a.d3_epochs):
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 512):
            idx = perm[i:i + 512]
            loss = torch.nn.functional.mse_loss(net(Xt[idx]), Yt[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sch.step()
    with torch.no_grad():
        P = net(torch.as_tensor(Xte)).numpy()
    mse = ((P - Tte) ** 2).mean(0)
    out["network"] = {"rmse": np.sqrt(mse).tolist(), "r2": (1 - mse / var).tolist(), "epochs": a.d3_epochs}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--cr-run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    ap.add_argument("--arms", nargs="+", default=["A", "C", "P3", "P2", "P1"])
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--tags", nargs="+", default=["bc", "dagger8", "chosen"])
    ap.add_argument("--episodes", type=int, default=4, help="D1, D2: episodes per track")
    ap.add_argument("--d3-episodes", type=int, default=30)
    ap.add_argument("--d3-epochs", type=int, default=40)
    ap.add_argument("--skip-d3", action="store_true")
    ap.add_argument("--out", default=None, help="JSON output (default <run-dir>/diag_prev_command.json)")
    a = ap.parse_args()
    t0 = time.time()
    X, Y = fixed_states(a.episodes)
    res = d1_d2(a, X, Y)
    print(f"states {res['n_states']}; networks {len(res['networks'])}; copy previous command vs label {res['copy_previous_command_rmse']}")
    for r in res["networks"]:
        s = " | ".join(f"{g}: {r['sensitivity'][g]['mean'][0]:.4f} / {r['sensitivity'][g]['mean'][1]:.4f}" for g in GROUPS)
        print(f"{r['run']} {r['version']}: label RMSE {r['label_rmse'][0]:.4f} / {r['label_rmse'][1]:.4f}; sensitivity (steering / throttle-brake) {s}", flush=True)
    res = {"d1_d2": res}
    if not a.skip_d3:
        res["d3"] = d3(a)
        print("D3", json.dumps(res["d3"]), flush=True)
    res["args"] = {k: v for k, v in vars(a).items()}
    res["seconds"] = time.time() - t0
    outp = Path(a.out) if a.out else Path(a.run_dir) / "diag_prev_command.json"
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(res, indent=1))
    print(f"written {outp}; seconds {res['seconds']:.0f}")


if __name__ == "__main__":
    main()
