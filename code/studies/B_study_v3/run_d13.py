"""D13 prototype, step 2: elevation homotopy lambda = 0.25, 0.5, 0.75, 1.0 on top of the converged v2 optimum (baseline npz), plus the
QSS direction check.  Single process.   python -B -m studies.B_study_v3.run_d13 --track zandvoort"""
import argparse, json, time
from studies.B_study.common import *  # noqa
from studies.B_study_v3 import ocp_v3, qss3d
ap = argparse.ArgumentParser()
ap.add_argument("--track", default="zandvoort")
ap.add_argument("--base", default="C1.0_lsd1.0")
ap.add_argument("--lams", default="0.25,0.5,0.75,1.0")
ap.add_argument("--max-iter", type=int, default=600)
a = ap.parse_args()
OUT = ROOT / ".scratch" / "d13" / a.track
z = np.load(OUT / f"{a.base}.npz")
g = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
base = json.loads((OUT / f"{a.base}.json").read_text())
log = {"base": dict(T=float(z["T"]) if "T" in z.files else base.get("T"), iters=base.get("iters"), status=base.get("status"))}
Tbase = base.get("T")
res_all = []
for lam in [float(x) for x in a.lams.split(",")]:
    r = ocp_v3.solve(a.track, g, lam=lam, max_iter=a.max_iter, log=OUT / f"hom_lam{lam}.ipopt")
    ok = r["success"]
    print(f"lam={lam} T={r['T']:.4f} iters={r['iters']} cpu={r['cpu']:.0f}s status={r['status']} inf_pr={r['inf_pr']:.1e}", flush=True)
    np.savez(OUT / f"hom_lam{lam}.npz", **{k: v for k, v in r.items() if isinstance(v, np.ndarray)})
    res_all.append(dict(lam=lam, T=r["T"], iters=r["iters"], cpu=r["cpu"], wall=r["wall"], status=str(r["status"]), success=bool(ok), inf_pr=r["inf_pr"]))
    (OUT / "homotopy.json").write_text(json.dumps(dict(base=log["base"], steps=res_all), indent=1, default=float))
    if not ok:
        print("STOP: step did not converge", flush=True)
        break
    g = dict(s=r["s"], X=r["X"], U=r["U"], AL=r["AL"])
# QSS direction check on the same data (independent code)
import ruler_v3.track as t3
T3 = t3.load_track(a.track)
T, p = load(a.track)
zero = np.zeros(T3.N)
Tq_flat = qss3d.lap_time(p, T3.s, T3.kappa, zero, zero, zero)
e = T3.elev
Tq_3d = qss3d.lap_time(p, T3.s, T3.kappa, np.arctan(np.tan(e["mu"])), e["phi"], e["kappa_v"])
out = json.loads((OUT / "homotopy.json").read_text())
out["qss"] = dict(T_flat=Tq_flat, T_3d=Tq_3d, delta=Tq_3d - Tq_flat)
(OUT / "homotopy.json").write_text(json.dumps(out, indent=1, default=float))
print("QSS flat %.3f 3d %.3f delta %.3f s" % (Tq_flat, Tq_3d, Tq_3d - Tq_flat))
