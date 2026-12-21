"""Local-optimum check for mu_p10 (Monza): solve mu +10% from different initial guesses (homotopy-free, one step).
  A: R-B1 F2 solution (margin 0.2, different limits) as start;  B: baseline solution with speed x0.9 and ay/ax scaled.
python -B -m studies.B_study.gap.cold --track monza
"""
import argparse, json, time
from ..common import *  # noqa: F401,F403
from .. import ocp_v2
from . import sens

ap = argparse.ArgumentParser(); ap.add_argument("--track", default="monza"); a = ap.parse_args()
T0, p0 = load(a.track)
p, kw = sens.make_p(p0, sens.CASES["mu_p10"], 1.0)
ocp_v2.load = lambda tr, _p=p: (T0, _p)
kws = dict(sens.BASE_KW); kws.update(kw); kws["max_iter"] = 600
out = sens.OUT / a.track; out.mkdir(parents=True, exist_ok=True)
b = np.load(out / "base.npz")
res = {}
starts = {}
f2 = ROOT / "results_v2/studies/B_study/r_b1" / a.track / "F2_ds3_m0.2.npz"
if f2.exists():
    z = np.load(f2); starts["A_RB1_F2"] = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
X = b["X"].copy(); X[2] *= 0.9; X[3] *= 0.9; X[4] *= 0.9
starts["B_speed_x0.9"] = dict(s=b["s"], X=X, U=b["U"] * 0.9, AL=b["AL"] * 0.8)
for k, g in starts.items():
    t0 = time.time()
    for mi, ms in ((1e-6, "monotone"), (1e-3, "adaptive")):
        kws["mu_init"] = mi; kws["mu_strategy"] = ms
        r = ocp_v2.solve(a.track, None, guess=g, **kws)
        if r["success"]:
            break
    res[k] = dict(T=r["T"], status=str(r["status"]), iters=r["iters"], success=bool(r["success"]), strategy=ms, wall=time.time() - t0)
    print(k, res[k], flush=True)
    (out / "cold_mu_p10.json").write_text(json.dumps(res, indent=1))
