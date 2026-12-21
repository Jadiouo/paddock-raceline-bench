"""Legality check of the successful RG2 teacher plans, with the same closed-loop check R-G used for its teacher
(methods/G/teacher_lap.py: in-process ruler_v2 Simulator, 50 Hz, 2 laps from the real start, recoverable teacher RB, no shield,
no disturbance; valid = no off_track / no constraint violation) plus static plan checks.  Only imports ruler_v2 / methods.G.

usage: python scripts/rg2/legality.py [--workers 4] [--only TRACK ...]
reads  data_aux/teacher/status.json ; plans from data_aux/teacher/<t>/ (modal) or .scratch/teacher_full/<t>/ (school)
writes data_aux/teacher/legality.json ; slim plans (the arrays training reads) into .scratch/slim_plans/<t>.npz
"""
import argparse, json, math, multiprocessing as mp, os, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "methods" / "G")]
import ruler_v2.track as trk
trk._DATA_DIR = ROOT / "data_aux" / "tracks"            # aux tracks instead of data_v2 (same redirect as run_aux.py)
KEEP = ("w_X", "w_U", "w_AL", "w_K", "X", "U", "AL", "K", "s", "ds", "L", "wl", "wr", "gv", "gbest", "ev", "eF")  # = slim_plan.py
SLIM = ROOT / ".scratch" / "slim_plans"


def plan_file(t, platform):
    d = ROOT / "data_aux" / "teacher" if platform == "modal" else ROOT / ".scratch" / "teacher_full"
    return d / t / "plan_cons_full.npz"


def check(job):
    t, platform = job
    r = {"track": t, "platform": platform}
    try:
        z = np.load(plan_file(t, platform))
        SLIM.mkdir(parents=True, exist_ok=True)
        np.savez(SLIM / f"{t}.npz", **{k: z[k] for k in KEEP if k in z.files})
        arrs = {k: np.asarray(z[k], float) for k in KEEP if k in z.files}
        r["missing_keys"] = [k for k in KEEP if k not in z.files]
        r["all_finite"] = bool(all(np.isfinite(a).all() for a in arrs.values()))
        X, wl, wr = arrs["X"], arrs["wl"], arrs["wr"]
        r["plan_edge_margin_m"] = float(min((wl - X[:, 0]).min(), (X[:, 0] + wr).min()))      # n within [-wr, wl] (already minus car half-width)
        r["plan_in_bounds"] = r["plan_edge_margin_m"] >= -1e-6
        r["plan_vx_min"] = float(X[:, 2].min())
        r["plan_lap_s"] = float(np.sum(arrs["ds"] / np.maximum(X[:, 2], 1e-3)))
        import dagger as DG                                  # methods/G (training side)
        import mirror as MR
        from ruler_v2.sim import run_policy
        plan, teacher = DG._get(t, str(SLIM))
        teacher.set_mode("RB"); teacher.reset()
        t0 = time.time()
        res = run_policy(teacher.act, MR.load_track(t))
        r.update(valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"], min_margin=res.get("min_margin"),
                 replay_wall_s=round(time.time() - t0, 1))
        r["lap2_finite"] = res["lap2"] is not None and math.isfinite(float(res["lap2"]))
        r["legal"] = bool(r["all_finite"] and r["plan_in_bounds"] and r["valid"] and r["lap2_finite"] and not r["missing_keys"])
    except Exception as e:
        r.update(legal=False, error=f"{type(e).__name__}: {e}")
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    st = json.loads((ROOT / "data_aux/teacher/status.json").read_text())
    jobs = [(t, v["platform"]) for t, v in sorted(st.items()) if v["success"] and (not a.only or t in a.only)]
    out_p = ROOT / "data_aux/teacher/legality.json"
    done = json.loads(out_p.read_text()) if out_p.exists() else {}
    jobs = [j for j in jobs if j[0] not in done or a.only]
    with mp.get_context("fork").Pool(min(a.workers, 4)) as pool:
        for r in pool.imap_unordered(check, jobs):
            done[r["track"]] = r
            out_p.write_text(json.dumps(done, indent=1, sort_keys=True))
            print(r["track"], r.get("legal"), r.get("reason"), r.get("lap2"), r.get("error", ""), flush=True)
