"""Fidelity Phase 1 driver (CPU only).  Specialist calibration of 3 vehicle multipliers by in-memory overrides.
Reads NO test-group track and NO test-group lap time.  See report/fidelity/phase1_plan.md (hash-sealed).

  python -B -m studies.B_study.fidelity_p1 solve --tracks a,b --cases base,mu105 --workers 4
  python -B -m studies.B_study.fidelity_p1 solve --theta 1.1,1.05,0.98 --tag K1 --tracks ...   (arbitrary theta)
"""
import argparse, json, time, sys, os
from concurrent.futures import ProcessPoolExecutor, as_completed
from .common import *  # noqa: F401,F403
from . import ocp_v2
from .gap import sens

CALIB = ["austin", "brandshatch", "catalunya", "nuerburgring", "sakhir", "saopaulo", "spielberg", "yasmarina"]
VALID = ["silverstone"]
HOLDOUT = ["hockenheim", "sepang", "shanghai"]
M_LO = 1388.3 / 1430.0
BOUNDS = dict(mu=(1.0, 1.15), P=(1.0, 1.075), m=(M_LO, 1.0))
CASES = {
    "base": (1.0, 1.0, 1.0),
    "mu105": (1.05, 1.0, 1.0), "mu110": (1.10, 1.0, 1.0), "mu115": (1.15, 1.0, 1.0),
    "P1037": (1.0, 1.0375, 1.0), "P1075": (1.0, 1.075, 1.0),
    "m985": (1.0, 1.0, 0.985420), "m971": (1.0, 1.0, M_LO),
    "C1": (1.15, 1.075, M_LO), "C2": (1.075, 1.0375, 0.985420),
}
OUT = ROOT / "results_v2" / "studies" / "B_study" / "fidelity_p1"
W3DIR = ROOT / "results_v2" / "studies" / "B_study" / "r_b3" / "ocp"


def check_allowed(track, allow_holdout):
    ok = set(CALIB) | set(VALID) | (set(HOLDOUT) if allow_holdout else set())
    if track not in ok:
        raise SystemExit(f"track {track} not allowed in this phase")


def apply_theta(p0, th, lam):
    smu, sp, sm = [1 + lam * (x - 1) for x in th]
    p = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in p0.items()}
    p["mu0_f"] = p0["mu0_f"] * smu
    p["mu0_r"] = p0["mu0_r"] * smu
    p["torque_curve"] = [[w, t * sp] for w, t in p0["torque_curve"]]
    p["m"] = p0["m"] * sm
    p["Iz"] = p0["Iz"] * sm
    return p


def work(args):
    track, tag, th, allow_holdout, wcase = args
    check_allowed(track, allow_holdout)
    out = OUT / track
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{tag}.json"
    if f.exists():
        return json.loads(f.read_text())
    T0, p0 = load(track)
    t0 = time.time()
    if tag == "base":
        _f = OUT / os.environ.get("CHAIN_DIR", "chain") / track / "W3_lsd1.0.npz"
        z = np.load(_f if _f.exists() else W3DIR / track / "W3_lsd1.0.npz")   # published R-B3 results are read-only (silverstone only)
        g0 = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
    else:
        bz = np.load(out / f"{wcase or 'base'}.npz")
        g0 = dict(s=bz["s"], X=bz["X"], U=bz["U"], AL=bz["AL"])
    res = None
    nst = -1
    for steps in ([1.0], [0.5, 1.0], [0.25, 0.5, 0.75, 1.0], [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]):
        guess = g0
        ok = True
        for lam in steps:
            p = apply_theta(p0, th, lam)
            ocp_v2.load = lambda tr, _p=p: (T0, _p)
            res = ocp_v2.solve(track, None, guess=guess, **sens.BASE_KW)
            if not (res["success"] or str(res["status"]) in ("Solved_To_Acceptable_Level",)):
                ok = False
                break
            guess = dict(s=res["s"], X=res["X"], U=res["U"], AL=res["AL"])
        if ok:
            nst = len(steps)
            break
    np.savez_compressed(out / f"{tag}.npz", s=res["s"], X=res["X"], U=res["U"], AL=res["AL"], dT=res["dT"])
    r = dict(track=track, case=tag, theta=list(th), T=float(res["T"]), status=str(res["status"]), iters=int(res["iters"]),
             steps=nst, converged=nst > 0, wall=time.time() - t0)
    f.write_text(json.dumps(r, indent=1))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--tracks", default=",".join(CALIB))
    ap.add_argument("--cases", default=None)
    ap.add_argument("--theta", default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--allow-holdout", action="store_true")
    ap.add_argument("--max-iter", type=int, default=None)
    ap.add_argument("--warm-case", default=None, help="warm start from this finished case instead of base (same track)")
    a = ap.parse_args()
    if a.max_iter:
        sens.BASE_KW["max_iter"] = a.max_iter
    tracks = a.tracks.split(",")
    if a.theta:
        th = tuple(float(x) for x in a.theta.split(","))
        for x, (lo, hi) in zip(th, (BOUNDS["mu"], BOUNDS["P"], BOUNDS["m"])):
            assert lo - 1e-9 <= x <= hi + 1e-9, f"theta {th} outside approved range"
        cases = {a.tag: th}
    else:
        names = a.cases.split(",") if a.cases else list(CASES)
        cases = {n: CASES[n] for n in names}
    jobs = [(t, n, th, a.allow_holdout, a.warm_case) for n, th in cases.items() for t in tracks]
    # base first (needed as warm start) when present in the request
    base_jobs = [j for j in jobs if j[1] == "base"]
    rest = [j for j in jobs if j[1] != "base"]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for batch in (base_jobs, rest):
            futs = [ex.submit(work, j) for j in batch]
            for fu in as_completed(futs):
                try:
                    r = fu.result()
                except Exception as e:      # missing baseline / failed solve: report and continue
                    print("ERROR", repr(e)[:120], flush=True)
                    continue
                print(r["track"], r["case"], round(r["T"], 3), r["status"], "steps", r["steps"], f"{r['wall']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
