"""R2: choose the 30 validation demos, train the small start-predictor on the others, write the guesses of both non-scratch starts.

usage: python studies/rg2_warm/make_guess.py --out .scratch/r2     (CPU, 1-2 threads, a few minutes)
Outputs: studies/rg2_warm/val30.json, <out>/guess/{nn,model}/<track>.npz, <out>/model.pt, studies/rg2_warm/guess_quality.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C                                   # noqa: E402
from scipy.ndimage import gaussian_filter1d          # noqa: E402


def pick_val(names, lengths, n=30, seed=0):
    """Stratified by length: sort by length, split into n equal groups, take one per group with a seeded RNG."""
    order = np.argsort(lengths, kind="stable")
    rng = np.random.default_rng(seed)
    groups = np.array_split(order, n)
    return sorted(names[int(rng.choice(g))] for g in groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(C.ROOT / ".scratch" / "r2"))
    ap.add_argument("--epochs", type=int, default=25)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out)
    names = C.usable()
    geos = {t: C.Geo(t) for t in names}
    val = pick_val(names, np.array([geos[t].L for t in names]), 30, a.seed)
    lib = [t for t in names if t not in val]
    (C.ROOT / "studies/rg2_warm/val30.json").write_text(json.dumps({"seed": a.seed, "val30": val, "n_library": len(lib),
                                                                      "lengths_m": {t: round(geos[t].L) for t in val}}, indent=1))
    print("val30", val, flush=True)
    sols = {t: C.load_solution(t) for t in names}
    # ---- training data (library only), original + mirrored
    Xf, Yt = [], []
    for t in lib:
        so = sols[t]
        f = C.features(geos[t], so["s"]); y = C.targets(so["X"], so["U"], so["AL"])
        fm = C.features(geos[t], so["s"], mirror=True)
        Xf += [f, fm]; Yt += [y, C.mirror_targets(y)]
    Xf, Yt = np.concatenate(Xf), np.concatenate(Yt)
    mu, sd = Xf.mean(0), Xf.std(0) + 1e-9
    ymu, ysd = Yt.mean(0), Yt.std(0) + 1e-9
    print("train samples", len(Xf), flush=True)
    import torch
    torch.set_num_threads(2)
    torch.manual_seed(a.seed)
    net = torch.nn.Sequential(torch.nn.Linear(Xf.shape[1], 128), torch.nn.Tanh(), torch.nn.Linear(128, 128), torch.nn.Tanh(), torch.nn.Linear(128, 11))
    xt = torch.tensor((Xf - mu) / sd, dtype=torch.float32); yt = torch.tensor((Yt - ymu) / ysd, dtype=torch.float32)
    opt = torch.optim.Adam(net.parameters(), 2e-3)
    steps = a.epochs * (len(xt) // 2048 + 1)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    t0 = time.time()
    for ep in range(a.epochs):
        perm = torch.randperm(len(xt)); tot = 0.0
        for i in range(0, len(xt), 2048):
            idx = perm[i:i + 2048]
            loss = torch.nn.functional.mse_loss(net(xt[idx]), yt[idx])
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); tot += loss.item() * len(idx)
        if ep % 5 == 0 or ep == a.epochs - 1:
            print(f"epoch {ep} train mse {tot/len(xt):.4f} ({time.time()-t0:.0f}s)", flush=True)
    (out).mkdir(parents=True, exist_ok=True)
    torch.save({"net": net.state_dict(), "mu": mu, "sd": sd, "ymu": ymu, "ysd": ysd, "lib": lib}, out / "model.pt")
    # ---- guesses for the validation tracks
    sigs = {t: C.shape_signal(geos[t]) for t in lib}
    q = {}
    for d in ("nn", "model"):
        (out / "guess" / d).mkdir(parents=True, exist_ok=True)
    for t in val:
        g, so = geos[t], sols[t]
        s, ds, N = C.mesh(g, 3.0)
        assert N == so["N"] and abs(ds - so["ds"]) < 1e-6, (t, N, so["N"])
        with torch.no_grad():
            Y = net(torch.tensor((C.features(g, s) - mu) / sd, dtype=torch.float32)).numpy() * ysd + ymu
        Y = gaussian_filter1d(Y, 3.0, axis=0, mode="wrap")
        X, U, AL = C.untargets(Y)
        gm = dict(zip(("s", "X", "U", "AL"), (s, *C.fix_guess(g, s, X, U, AL)[:3])))
        C.save_guess(out / "guess" / "model" / f"{t}.npz", gm)
        name, k, mir, score = C.best_match(sigs_t := C.shape_signal(g), sigs)
        gn = C.nn_guess(g, sols[name], k, mir)
        C.save_guess(out / "guess" / "nn" / f"{t}.npz", gn)
        q[t] = {"L": round(g.L), "nn_track": name, "nn_mirrored": mir, "nn_corr": round(score, 3)}
        for nm, gg in (("model", gm), ("nn", gn)):
            q[t][nm] = {"vx_rmse": float(np.sqrt(np.mean((gg["X"][2] - so["X"][2]) ** 2))), "n_rmse_m": float(np.sqrt(np.mean((gg["X"][0] - so["X"][0]) ** 2))),
                        "n_max_m": float(np.abs(gg["X"][0] - so["X"][0]).max())}
        print(t, q[t], flush=True)
    (C.ROOT / "studies/rg2_warm/guess_quality.json").write_text(json.dumps(q, indent=1))
    for nm in ("model", "nn"):
        print(nm, "median vx_rmse", np.median([q[t][nm]["vx_rmse"] for t in val]), "median n_rmse", np.median([q[t][nm]["n_rmse_m"] for t in val]))


if __name__ == "__main__":
    main()
