"""Legality check of the RG2 retry plans (64-track single retry), same check as scripts/rg2/legality.py + legality_ramp.py:
static plan checks (finite, in bounds, keys) + closed-loop 2 laps from the real start with the recoverable teacher RB,
no shield, no disturbance, launch ramp 150 m (dagger.LAUNCH_RAMP_M).  valid = no off_track / constraint violation.
Run on the school machine (ROOT = ~/rg2-teacher; needs ROOT/ruler_v2, ROOT/methods/G, ROOT/data_aux/tracks, ROOT/retry/<t>/).
usage: nice -n 10 python scripts/rg2/legality_retry.py [--workers 4] [--only T ...] ; writes ROOT/legal2/legality_retry.json"""
import argparse, json, math, multiprocessing as mp, sys, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "methods" / "G")]
import ruler_v2.track as trk
trk._DATA_DIR = ROOT / "data_aux" / "tracks"
KEEP = ("w_X", "w_U", "w_AL", "w_K", "X", "U", "AL", "K", "s", "ds", "L", "wl", "wr", "gv", "gbest", "ev", "eF")  # = slim_plan.py
SLIM = ROOT / "legal2" / "slim"
RAMP = 150.0
SRC = "retry"          # --src out  : control run on the original (first-attempt) school plans
OUTN = "legality_retry.json"


def check(t):
    r = {"track": t, "launch_ramp_m": RAMP}
    try:
        z = np.load(ROOT / SRC / t / "plan_cons_full.npz")
        SLIM.mkdir(parents=True, exist_ok=True)
        np.savez(SLIM / f"{t}.npz", **{k: z[k] for k in KEEP if k in z.files})
        arrs = {k: np.asarray(z[k], float) for k in KEEP if k in z.files}
        r["missing_keys"] = [k for k in KEEP if k not in z.files]
        r["all_finite"] = bool(all(np.isfinite(a).all() for a in arrs.values()))
        X, wl, wr = arrs["X"], arrs["wl"], arrs["wr"]
        r["plan_edge_margin_m"] = float(min((wl - X[:, 0]).min(), (X[:, 0] + wr).min()))
        r["plan_in_bounds"] = r["plan_edge_margin_m"] >= -1e-6
        r["plan_vx_min"] = float(X[:, 2].min())
        r["plan_lap_s"] = float(np.sum(arrs["ds"] / np.maximum(X[:, 2], 1e-3)))
        import dagger as DG, mirror as MR
        from ruler_v2.sim import run_policy
        DG.LAUNCH_RAMP_M = RAMP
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
    ap.add_argument("--src", default="retry"); ap.add_argument("--outname", default="legality_retry.json")
    a = ap.parse_args(); SRC = a.src; OUTN = a.outname
    jobs = sorted(p.parent.name for p in (ROOT / SRC).glob("*/plan_cons_full.npz"))
    jobs = [t for t in jobs if not a.only or t in a.only]
    out_p = ROOT / "legal2" / OUTN; out_p.parent.mkdir(exist_ok=True)
    out = {}
    with mp.get_context("fork").Pool(min(a.workers, 4)) as pool:
        for r in pool.imap_unordered(check, jobs):
            out[r["track"]] = r
            out_p.write_text(json.dumps(out, indent=1, sort_keys=True))
            print(r["track"], r.get("legal"), r.get("reason"), r.get("lap2"), r.get("error", ""), flush=True)
