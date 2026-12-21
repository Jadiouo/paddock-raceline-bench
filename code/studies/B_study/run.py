"""Driver: python -m studies.B_study.run --track sakhir --model M3 --ds 5  (CPU only; one thread per process)."""
import argparse
import json
import time
from .common import *  # noqa: F401,F403
from . import ocp_v2, initguess


def save(res, outdir, tag, extra=None):
    outdir.mkdir(parents=True, exist_ok=True)
    np.savez(outdir / f"{tag}.npz", **{k: v for k, v in res.items() if isinstance(v, np.ndarray)})
    meta = {k: (v if not isinstance(v, np.ndarray) else None) for k, v in res.items() if not isinstance(v, np.ndarray)}
    meta["banner"] = BANNER
    meta["note"] = "T is the OCP's PREDICTED lap time (inference), not a ruler measurement."
    if extra:
        meta.update(extra)
    (outdir / f"{tag}.json").write_text(json.dumps(meta, indent=1, default=float))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--model", default="M1")
    ap.add_argument("--ds", type=float, default=4.0)
    ap.add_argument("--margin", type=float, default=0.3)
    ap.add_argument("--mu-scale", type=float, default=1.0)
    ap.add_argument("--max-iter", type=int, default=500)
    ap.add_argument("--warm", default=None, help="npz from a previous solve to warm start")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--no-lsd", action="store_true")
    ap.add_argument("--no-lat", action="store_true")
    ap.add_argument("--lsd-scale", type=float, default=1.0, help="homotopy stage <1 only")
    ap.add_argument("--lat-scale", type=float, default=1.0, help="homotopy stage <1 only")
    ap.add_argument("--alpha", type=float, default=0.14)
    ap.add_argument("--alpha-r", type=float, default=0.12)
    ap.add_argument("--verbose", type=int, default=5)
    ap.add_argument("--mu-init", type=float, default=0.1)
    ap.add_argument("--project", action="store_true", help="project the reference lap onto the shooting equalities first")
    ap.add_argument("--mu-strategy", default="adaptive")
    ap.add_argument("--reg-w", type=float, default=1e-5)
    ap.add_argument("--qmax", type=float, default=0.99)
    ap.add_argument("--out", default=None, help="output dir (R-B2: results_v2/studies/B_study/r_b2/ocp/<track>)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else OUT_ROOT / a.track
    tag = a.tag or f"{a.model}_ds{a.ds:g}_m{a.margin:g}"
    guess = None
    init = None
    if a.warm:
        z = np.load(a.warm)
        guess = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
        if a.model == "M1" and guess["AL"].shape[0] == 1:   # M3 -> M1: make (ax, ay) self-consistent by fixed point
            guess["AL"] = ocp_v2.consistent_alg(a.track, guess)
    else:
        t0 = time.time()
        init = initguess.reference_lap(a.track)
        print(f"reference lap2 = {init['lap2']:.3f} s (init guess, {time.time()-t0:.1f} s)", flush=True)
        if a.project:
            guess = ocp_v2.project(a.track, init, a.model, a.ds)
            print(f"projected start ready ({time.time()-t0:.1f} s)", flush=True)
    res = ocp_v2.solve(a.track, init, model=a.model, ds_target=a.ds, margin=a.margin, mu_scale=a.mu_scale,
                       max_iter=a.max_iter, guess=guess, lsd=0.0 if a.no_lsd else a.lsd_scale, lat=0.0 if a.no_lat else a.lat_scale,
                       alpha_max=a.alpha, alpha_max_r=a.alpha_r, verbose=a.verbose, mu_init=a.mu_init, q_max=a.qmax, reg_w=a.reg_w, mu_strategy=a.mu_strategy, log=out / f"{tag}.ipopt.log"
                       if (out.mkdir(parents=True, exist_ok=True) or True) else None)
    print(f"{a.track} {a.model} ds={res['ds']:.2f} T_ocp={res['T']:.3f} s  status={res['status']} "
          f"iters={res['iters']} wall={res['wall']:.0f}s inf_pr={res['inf_pr']:.2e}", flush=True)
    save(res, out, tag)
