"""P7 trial (SDD v3 s7, D4 revision: quasi-static R6/R7a teacher): v3 steps for ONE track, after scripts/v3/p7_baseline.sh has produced the v2 chain.
  1. 3D elevation homotopy lambda = 0.25, 0.5, 0.75, 1.0 on the main plan (C1.0_lsd1.0) and on the slow out-lap plan (WSb_nolsd);
     D12: one retry per step with RELAXED SOLVER SETTINGS only (max_iter x2, tol 1e-5, mu_init 1e-1), never a relaxed model.
  2. 3D LQR plan (rb2_plan_v3) from both finals, slimmed for the teacher tracker.
  3. Legality on the v3 SIMULATOR: the R-G teacher tracker (RecPolicy, mode RB) from the real start, 2 laps, default parameters (3D, dyn_body on).
Output: .scratch/p7/<track>/p7_result.json.   Single process.   python -B -m studies.B_study_v3.run_p7 --track brandshatch"""
import argparse, json, sys, time
from studies.B_study.common import *  # noqa
from studies.B_study_v3 import ocp_v3, rb2_plan_v3
MAIN = dict(base="C1.0_lsd1.0", margin=1.0, q_max=0.85, alpha_max=0.08, alpha_max_r=0.07, lsd=True)
WARM = dict(base="WSb_nolsd", margin=1.0, q_max=0.70, alpha_max=0.060, alpha_max_r=0.055, lsd=False)
LAMS = (0.25, 0.5, 0.75, 1.0)
RELAX = dict(max_iter=1000, tol=1e-5, mu_init=1e-1)


def homotopy(track, out, name, cfg):
    z = np.load(out / f"{cfg['base']}.npz")
    g = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
    steps = []
    for lam in LAMS:
        kw = dict(margin=cfg["margin"], q_max=cfg["q_max"], alpha_max=cfg["alpha_max"], alpha_max_r=cfg["alpha_max_r"], lsd=cfg["lsd"], max_iter=600)
        r = ocp_v3.solve(track, g, lam=lam, **kw)
        retried = False
        if not r["success"]:                                       # D12: one retry, solver settings only, warm start from its own iterate
            retried = True
            g2 = dict(s=r["s"], X=r["X"], U=r["U"], AL=r["AL"])
            r2 = ocp_v3.solve(track, g2, lam=lam, **dict(kw, **RELAX))
            r2["cpu"] += r["cpu"]; r2["iters"] += r["iters"]
            r = r2
        steps.append(dict(lam=lam, T=r["T"], iters=r["iters"], cpu=r["cpu"], status=str(r["status"]), success=bool(r["success"]), inf_pr=r["inf_pr"], retried=retried))
        print(name, steps[-1], flush=True)
        np.savez(out / f"{name}_lam{lam}.npz", **{k: v for k, v in r.items() if isinstance(v, np.ndarray) or k in ("ds", "dT")})
        if not r["success"]:
            return steps, None
        g = dict(s=r["s"], X=r["X"], U=r["U"], AL=r["AL"])
    return steps, out / f"{name}_lam1.0.npz"


def baseline_stats(out):
    import re
    log = (out / "baseline.log").read_text()
    return dict(iters=sum(int(x) for x in re.findall(r"iters=(\d+)", log)),
                cpu=sum(float(a) + float(b) for a, b in re.findall(r"CPU ([\d.]+)\+([\d.]+) s", log)), retries=log.count("RETRY"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--skip-warm", action="store_true")
    a = ap.parse_args()
    out = ROOT / ".scratch" / "p7" / a.track
    res = dict(track=a.track, baseline=baseline_stats(out))
    res["main"], fin = homotopy(a.track, out, "main", MAIN)
    ok = fin is not None
    wfin = None
    if ok and not a.skip_warm:
        res["warm"], wfin = homotopy(a.track, out, "warm", WARM)
        ok = wfin is not None
    res["homotopy_ok"] = ok
    (out / "p7_result.json").write_text(json.dumps(res, indent=1, default=float))
    if not ok:
        print("HOMOTOPY FAILED -> trial track fails criterion 1", flush=True)
        sys.exit(2)
    rb2_plan_v3.build(a.track, str(fin), str(out / "plan3d_full.npz"), True, margin=MAIN["margin"], warm_npz=str(wfin) if wfin else None)
    print("plan built", flush=True)
