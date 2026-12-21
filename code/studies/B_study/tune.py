"""Dev-only LQR weight search (in-process Simulator, nominal car).  Reads/writes nothing in the ruler.
python -m studies.B_study.tune --track sakhir --npz <ocp.npz> --nolsd --mu-scale 0.97 --n 40 --seed 1"""
import argparse, json, os, tempfile
from .common import *  # noqa
from ruler_v2 import sim
from . import rb2_plan as RP, policy as P
import multiprocessing as mp


def evaluate(args):
    track, npz, lsd, mu_scale, qs, rs, cfg = args
    T, p = load(track)
    z = dict(np.load(npz))
    A, B, ds = RP.linearise(track, z, lsd, True, mu_scale)
    d = tempfile.mkdtemp(dir=str(ROOT / ".scratch"))
    out = os.path.join(d, "p.npz")
    RP.build(track, npz, out, lsd, qs, rs, 0.3, mu_scale)
    pol = P.Policy(track, out, cfg)
    res = sim.run_policy(pol.act, T, p, record=False)
    sv = res["s_violation"] if res["s_violation"] is not None else 3 * T.length
    score = res["lap2"] if res["valid"] else 1e3 - sv / T.length * 100
    return score, res["valid"], res["reason"], sv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True); ap.add_argument("--npz", required=True)
    ap.add_argument("--nolsd", action="store_true"); ap.add_argument("--mu-scale", type=float, default=1.0)
    ap.add_argument("--n", type=int, default=24); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cfg", default="{}"); ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--spread", type=float, default=0.7)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    cands = [(np.array(RP.Q_SIGMA), np.array(RP.R_SIGMA))]
    for _ in range(a.n - 1):
        cands.append((np.array(RP.Q_SIGMA) * np.exp(rng.normal(0, a.spread, 7)), np.array(RP.R_SIGMA) * np.exp(rng.normal(0, a.spread, 2))))
    jobs = [(a.track, a.npz, not a.nolsd, a.mu_scale, list(q), list(r), json.loads(a.cfg)) for q, r in cands]
    import sys
    with mp.Pool(a.procs) as pool:
        out = pool.map(evaluate, jobs)
    order = np.argsort([o[0] for o in out])
    for k in order[:8]:
        print(f"{out[k][0]:.3f} {out[k][1]} {out[k][2]} sv={out[k][3]:.0f}  qs={np.round(cands[k][0],4).tolist()} rs={np.round(cands[k][1],1).tolist()}")
    print("base:", out[0])
