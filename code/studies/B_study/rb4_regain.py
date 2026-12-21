"""R-B4 tracker re-gain: rebuild the LQR gains of existing plans with other Q/R sigmas (no OCP).  專精研究，不排名.

python -m studies.B_study.rb4_regain --track sakhir --tag Q1 --qscale "1,1,1,3,3,1,1" [--rscale "1,1"] [--pairs "0.9,0.9;1.0,1.0"]
Writes studies/B_study/plans_alt/<tag>/<track>.npz (nominal+warm plan, new K / w_K) and plans_alt/<tag>/lib/<track>/K*.npz.
Policy cfg {"alt": "<tag>"} selects it.
"""
import argparse
import json
from .common import *  # noqa: F401,F403
from . import rb2_plan as RP, rb3_lib as RL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--qscale", default="1,1,1,1,1,1,1")
    ap.add_argument("--rscale", default="1,1")
    ap.add_argument("--pairs", default=";".join(f"{a},{b}" for a in (0.8, 0.9, 1.0, 1.1, 1.2) for b in (0.8, 0.9, 1.0, 1.1, 1.2)))
    ap.add_argument("--ocp-dir", default=None)
    ap.add_argument("--no-nominal", action="store_true")
    ap.add_argument("--out-root", default=None, help="gain output root (default plans_alt/<tag>)")
    a = ap.parse_args()
    qs = list(np.asarray(RP.Q_SIGMA) * np.array([float(x) for x in a.qscale.split(",")]))
    rs = list(np.asarray(RP.R_SIGMA) * np.array([float(x) for x in a.rscale.split(",")]))
    root = Path(a.out_root) if a.out_root else ROOT / "studies" / "B_study" / "plans_alt" / a.tag
    (root / "lib" / a.track).mkdir(parents=True, exist_ok=True)
    src = ROOT / "studies" / "B_study" / "plans" / f"{a.track}.npz"
    if not a.no_nominal:
        z = dict(np.load(src))
        K, _ = RP.riccati(z["A"], z["B"], qs, rs)
        z["K"] = K; z["qs"] = np.asarray(qs); z["rs"] = np.asarray(rs)
        if "w_X" in z:      # warm-up plan: relinearise (no LSD), new gains
            zw = dict(s=z["s"], X=z["w_X"].T, U=z["w_U"].T, AL=z["w_AL"].T, ds=float(z["ds"]))
            Aw, Bw, _ = RP.linearise(a.track, zw, False, True, 1.0)
            z["w_K"], _ = RP.riccati(Aw, Bw, qs, rs)
        keep = {k: z[k] for k in ("K", "w_K", "qs", "rs") if k in z}          # gains only; everything else is read from plans/<track>.npz
        keep["K"] = keep["K"].astype(np.float32)
        if "w_K" in keep:
            keep["w_K"] = keep["w_K"].astype(np.float32)
        np.savez_compressed(root / f"{a.track}.npz", **keep)
        print("nominal+warm done", flush=True)
    ocp = Path(a.ocp_dir) if a.ocp_dir else ROOT / "results_v2" / "studies" / "B_study" / "r_b3" / "ocp" / a.track
    for q in a.pairs.split(";"):
        kf, kr = (float(x) for x in q.split(","))
        tag = RL.tag_of(kf, kr)
        f = ocp / f"{tag}.npz"
        if not f.exists():
            f = ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "ocp" / a.track / f"{tag}.npz"
        if not f.exists() and (kf, kr) == (1.0, 1.0):
            f = ocp / "K1.000_1.000_m0.4.npz"
        if not f.exists():
            print("missing OCP", tag, flush=True); continue
        out = root / "lib" / a.track / f"{tag}.npz"
        if out.exists():
            continue
        z = dict(np.load(f))
        tmp = out.with_suffix(".tmp.npz")
        RL.slim_plan(a.track, z, tmp, kf, kr, 0.4, qs=qs, rs=rs)
        q = np.load(tmp)
        np.savez_compressed(out, K=q["K"].astype(np.float32), rho=q["rho"])        # gains only; X, U, AL, wl, wr come from plans_lib
        tmp.unlink()
        print("lib", tag, flush=True)


if __name__ == "__main__":
    main()
