"""R-B3 plan library builder: OCP re-solved with per-axle friction scales (kf, kr) + LQR gains -> slim plan files.
專精研究，不排名 (specialist study, not ranked).

python -m studies.B_study.rb3_lib --track sakhir --pairs "0.9,1.0;1.1,1.0" [--nominal <W3_lsd1.0.npz>]
Each plan: OCP with mu0_f*kf, mu0_r*kr (everything else as the R-B2 fast plan W3: margin 0.3, slip caps 0.10/0.09,
q_max 0.95, reg 1e-2, LSD on), warm-started from the nominal solution (chained through intermediate scales if the
direct jump fails).  Output: studies/B_study/plans_lib/<track>/<tag>.npz (slim) and the OCP record under
results_v2/studies/B_study/r_b3/ocp/<track>/.
"""
import argparse
import json
import time
from .common import *  # noqa: F401,F403
from . import ocp_v2 as O, rb2_plan as RP
from .run import save


def tag_of(kf, kr, extra=""):
    return f"K{kf:.3f}_{kr:.3f}{extra}"


def slim_plan(track, z, out, kf, kr, margin, qs=RP.Q_SIGMA, rs=RP.R_SIGMA, extra=None):
    A, B, ds = RP.linearise(track, z, True, True, (kf, kr))
    K, _ = RP.riccati(A, B, qs, rs)
    T, p = load(track)
    s = z["s"]; L = T.length
    hw = 0.5 * p["width"]
    wl = O.periodic_interp(s, T.s, T.wL, L) - hw
    wr = O.periodic_interp(s, T.s, T.wR, L) - hw
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, s=s, ds=ds, L=L, X=z["X"].T, U=z["U"].T, AL=z["AL"].T, K=K.astype(np.float32), wl=wl, wr=wr,
                        kf=kf, kr=kr, margin=margin, T_ocp=float(np.sum(z["dT"])), rho=RP.rho_mono(A, B, K), **(extra or {}))
    return RP.rho_mono(A, B, K)


def solve_one(track, kf, kr, guess, margin, af, ar, qmax, reg, out, tag, mu_init=1e-3, max_iter=500):
    res = O.solve(track, None, model="M1", ds_target=3.0, margin=margin, mu_scale=(kf, kr), max_iter=max_iter,
                  guess=guess, lsd=1.0, lat=1.0, alpha_max=af, alpha_max_r=ar, verbose=0, mu_init=mu_init, q_max=qmax,
                  reg_w=reg, log=out / f"{tag}.ipopt.log")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--pairs", required=True, help='"kf,kr;kf,kr;..."')
    ap.add_argument("--nominal", default=None)
    ap.add_argument("--margin", type=float, default=0.3)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--alpha-r", type=float, default=0.09)
    ap.add_argument("--qmax", type=float, default=0.95)
    ap.add_argument("--reg-w", type=float, default=1e-2)
    ap.add_argument("--suffix", default="")
    ap.add_argument("--lib-dir", default=None)
    ap.add_argument("--ocp-dir", default=None)
    ap.add_argument("--seed-dir", default=None, help="R-B4: extra dir of finished OCP npz (warm starts for new pairs)")
    a = ap.parse_args()
    ocp_dir = Path(a.ocp_dir) if a.ocp_dir else ROOT / "results_v2" / "studies" / "B_study" / "r_b3" / "ocp" / a.track
    lib_dir = Path(a.lib_dir) if a.lib_dir else ROOT / "studies" / "B_study" / "plans_lib" / a.track
    ocp_dir.mkdir(parents=True, exist_ok=True); lib_dir.mkdir(parents=True, exist_ok=True)
    nom = a.nominal or str(ROOT / "results_v2" / "studies" / "B_study" / "r_b2" / "ocp" / a.track / "W3_lsd1.0.npz")
    z0 = np.load(nom)
    solved = {(1.0, 1.0): dict(s=z0["s"], X=z0["X"], U=z0["U"], AL=z0["AL"])}
    pairs = [tuple(float(x) for x in q.split(",")) for q in a.pairs.split(";") if q.strip()]
    pairs.sort(key=lambda q: abs(np.log(q[0])) + abs(np.log(q[1])))
    for d_ in [x for x in (a.seed_dir, str(ocp_dir)) if x]:
        for q in sorted(Path(d_).glob("K*_*.npz")):
            nm = q.stem
            if "_cons" in nm or "_m0" in nm or "_c" in nm.split("_", 2)[-1] or nm.count("_") != 1:
                continue
            try:
                kk = tuple(float(x) for x in nm[1:].split("_"))
                zz = np.load(q)
                solved[kk] = dict(s=zz["s"], X=zz["X"], U=zz["U"], AL=zz["AL"])
            except Exception:
                pass
    for kf, kr in pairs:
        tag = tag_of(kf, kr, a.suffix)
        if (lib_dir / f"{tag}.npz").exists():
            print("skip", tag, flush=True); continue
        # warm start: nearest already-solved pair
        near = min(solved, key=lambda q: (np.log(q[0] / kf)) ** 2 + (np.log(q[1] / kr)) ** 2)
        t0 = time.time()
        res = solve_one(a.track, kf, kr, solved[near], a.margin, a.alpha, a.alpha_r, a.qmax, a.reg_w, ocp_dir, tag)
        print(f"{a.track} {tag} warm={near} status={res['status']} T={res['T']:.3f} iters={res['iters']} wall={res['wall']:.0f}s", flush=True)
        if not res["success"]:       # chain through intermediate scales
            path = [(near[0] + (kf - near[0]) * f, near[1] + (kr - near[1]) * f) for f in (1 / 3, 2 / 3)]
            g = solved[near]
            for j, (qf, qr) in enumerate(path):
                r = solve_one(a.track, qf, qr, g, a.margin, a.alpha, a.alpha_r, a.qmax, a.reg_w, ocp_dir, tag + f"_c{j}")
                print(f"  chain {j} ({qf:.3f},{qr:.3f}) status={r['status']} iters={r['iters']}", flush=True)
                if not r["success"]:
                    break
                g = dict(s=r["s"], X=r["X"], U=r["U"], AL=r["AL"])
            res = solve_one(a.track, kf, kr, g, a.margin, a.alpha, a.alpha_r, a.qmax, a.reg_w, ocp_dir, tag)
            print(f"  final status={res['status']} T={res['T']:.3f} iters={res['iters']}", flush=True)
        save(res, ocp_dir, tag)
        if not res["success"]:
            print("FAILED", tag, flush=True); continue
        solved[(kf, kr)] = dict(s=res["s"], X=res["X"], U=res["U"], AL=res["AL"])
        rho = slim_plan(a.track, res, lib_dir / f"{tag}.npz", kf, kr, a.margin)
        print(f"  plan {tag} rho={rho:.4f} total {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
