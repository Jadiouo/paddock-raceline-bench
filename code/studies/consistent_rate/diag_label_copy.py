"""Pre-run diagnostic of the arm B label (PLAN.md, "Known limit of arm B"): how close is a label to "the previous command", which is part of the
observation (`delta_prev`, `Fx_prev`)?  Teacher-only data of the 8 heavily trained tracks.

  1. standard deviation of (label - previous command) in action units, for the original label (5 control steps ahead) and the arm B label
     (the teacher's command at the current step);
  2. a small fit (256 x 256 tanh network, 40 epochs, Adam, cosine schedule, batch 512, 6 tracks for training, 2 tracks never seen for testing):
     test RMSE of the network, test RMSE of "copy the previous command", and the improvement of the network over the copy.

    python -B studies/consistent_rate/diag_label_copy.py > studies/consistent_rate/run/label_copy_diagnostic.txt
"""
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT / "studies" / "consistent_rate"), str(ROOT)]
import dagger as DG
import obs_lib as OL
import teach
import rollout_stepwise as RS
from ruler_v2 import params as prm

torch.set_num_threads(1)
TR = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
TEST = ["sepang", "zandvoort"]
C = OL.consts_from_params(prm.load_params())


def prev_act(X):
    """The previous command as a normalised action: the inverse of the shield mapping, as the teacher label is expressed."""
    return np.stack([teach.to_action(float(x[7]) * C["delta_max"], float(x[8]) * 20000.0, C) for x in X])


def gen(fn, noises, n_ep, seed0):
    D = {}
    for nz in noises:
        for i, t in enumerate(TR):
            job = dict(track=t, n_episodes=n_ep, seed=seed0 + i + (50 if nz > 0.03 else 0), beta=1.0, noise=nz, student=None, ep_min_s=4.0,
                       ep_max_s=30.0, repeat=5, line_s=140.0, cfg={}, plan_dir="data_aux/teacher_plans", launch_ramp_m=150.0, slow_w=1.0)
            r = fn(job)
            D.setdefault(t, []).append((r["X"], r["Y"]))
    return {t: (np.concatenate([a for a, _ in v]), np.concatenate([b for _, b in v])) for t, v in D.items()}


def rmse(a, b):
    return np.sqrt(((a - b) ** 2).mean(0))


def fit_eval(D, name):
    X_all = np.concatenate([D[t][0] for t in TR]); Y_all = np.concatenate([D[t][1] for t in TR])
    inc = Y_all - prev_act(X_all)
    print(f"{name}: samples {len(X_all)}; std of (label - previous command): steer {inc[:, 0].std():.4f} throttle/brake {inc[:, 1].std():.4f}")
    Xtr = np.concatenate([D[t][0] for t in TR if t not in TEST]); Ytr = np.concatenate([D[t][1] for t in TR if t not in TEST])
    Xte = np.concatenate([D[t][0] for t in TEST]); Yte = np.concatenate([D[t][1] for t in TEST])
    torch.manual_seed(0)
    net = torch.nn.Sequential(torch.nn.Linear(Xtr.shape[1], 256), torch.nn.Tanh(), torch.nn.Linear(256, 256), torch.nn.Tanh(), torch.nn.Linear(256, 2))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 40)
    Xt, Yt = torch.as_tensor(Xtr), torch.as_tensor(Ytr)
    for _ in range(40):
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 512):
            idx = perm[i:i + 512]
            loss = torch.nn.functional.mse_loss(net(Xt[idx]), Yt[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sch.step()
    with torch.no_grad():
        P = net(torch.as_tensor(Xte)).numpy()
    base = prev_act(Xte)
    rn, rb = rmse(P, Yte), rmse(base, Yte)
    print(f"   train samples {len(Xtr)}, test samples {len(Xte)}; test RMSE network {rn[0]:.4f} / {rn[1]:.4f}; test RMSE copy-previous-command {rb[0]:.4f} / {rb[1]:.4f}; "
          f"improvement of the network over the copy {100 * (1 - rn[0] / rb[0]):.0f} % / {100 * (1 - rn[1] / rb[1]):.0f} % (steer / throttle-brake)", flush=True)


RS.TEACHER_BLOCK = "held5"
t0 = time.time()
print("teacher-only data, noise 0.02 and 0.05, 8 heavily trained tracks; original label = shadow_label(.., 5), arm B label = shadow_label(.., 1)")
fit_eval(gen(DG.rollout_job, (0.02, 0.05), 30, 11000), "original label (5 steps ahead)")
fit_eval(gen(RS.rollout_job_B, (0.02, 0.05), 30, 11000), "arm B label (current command)")
print(f"seconds {time.time() - t0:.0f}")
