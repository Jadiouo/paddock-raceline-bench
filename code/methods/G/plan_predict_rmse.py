"""Feasibility estimate for "learn the plan, not the control" (phase B, evaluation only -- not part of the method).
Can n*(s) / v*(s) of the teacher plan be predicted from track GEOMETRY alone (curvature context -100..+320 m, width)?  Leave-one-track-out
MLP regression on the teacher tracks' plans; reports RMSE in metres / m/s and the free-width fraction against two baselines (n* = 0 and
v* = quasi-steady profile of the reference law).  Training-group tracks only.

    python methods/G/plan_predict_rmse.py --plan-dir D --out f.json
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, torch
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ruler_v2.track import load_track
from ruler_v2.controllers.reference import ReferenceController

OFFS = np.arange(-100.0, 321.0, 20.0)


def feats(name, plan):
    tr = load_track(name)
    ds = plan["ds"]; N = len(plan["s"]); s = np.arange(N) * ds
    kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
    from scipy.ndimage import uniform_filter1d
    ks = uniform_filter1d(kap, size=max(1, int(round(10.0 / tr.ds))), mode="wrap")
    F = np.stack([[tr.interp(ks, si + o) * 40.0 for o in OFFS] for si in s])
    w = np.array([min(tr.interp(tr.wL, si), tr.interp(tr.wR, si)) - 0.95 for si in s])
    vref = ReferenceController(name).v_ref
    vq = np.array([tr.interp(vref, si) for si in s])
    X = plan["X"][:N]
    free = np.where(X[:, 0] >= 0, np.array([tr.interp(tr.wL, si) for si in s]), np.array([tr.interp(tr.wR, si) for si in s])) - 0.95
    return np.concatenate([F, w[:, None] / 5.0, (vq[:, None] / 50.0)], 1).astype(np.float32), X[:, 0].astype(np.float32), X[:, 2].astype(np.float32), free.astype(np.float32), vq.astype(np.float32)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan-dir", required=True); ap.add_argument("--out", required=True); ap.add_argument("--epochs", type=int, default=400)
    a = ap.parse_args()
    torch.set_num_threads(1)
    names = sorted(p.stem for p in Path(a.plan_dir).glob("*.npz"))
    D = {}
    for n in names:
        z = np.load(Path(a.plan_dir) / f"{n}.npz")
        D[n] = feats(n, {"s": z["s"], "X": z["X"], "ds": float(z["ds"])})
    out = {}
    for held in names:
        tr = [n for n in names if n != held]
        X = torch.tensor(np.concatenate([D[n][0] for n in tr])); Yn = torch.tensor(np.concatenate([D[n][1] for n in tr])); Yv = torch.tensor(np.concatenate([D[n][2] for n in tr]))
        Y = torch.stack([Yn / 5.0, Yv / 50.0], 1)
        net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 128), torch.nn.Tanh(), torch.nn.Linear(128, 128), torch.nn.Tanh(), torch.nn.Linear(128, 2))
        opt = torch.optim.Adam(net.parameters(), 2e-3)
        for ep in range(a.epochs):
            perm = torch.randperm(len(X))
            for i in range(0, len(X), 1024):
                idx = perm[i:i + 1024]; loss = torch.nn.functional.mse_loss(net(X[idx]), Y[idx]); opt.zero_grad(); loss.backward(); opt.step()
        Xh, nh, vh, fh, vq = D[held]
        with torch.no_grad():
            P = net(torch.tensor(Xh)).numpy()
        out[held] = {"rmse_n_m": float(np.sqrt(np.mean((P[:, 0] * 5 - nh) ** 2))), "rmse_v_mps": float(np.sqrt(np.mean((P[:, 1] * 50 - vh) ** 2))),
                     "base_n0_rmse_m": float(np.sqrt(np.mean(nh ** 2))), "base_vqs_rmse_mps": float(np.sqrt(np.mean((vq - vh) ** 2))),
                     "rmse_n_over_free": float(np.sqrt(np.mean(((P[:, 0] * 5 - nh) / np.maximum(fh, 0.5)) ** 2))), "mean_free_m": float(fh.mean())}
        print(held, out[held], flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
