"""Re-run the closed-loop 2-lap legality check of the RG2 teacher plans with the launch-lap ramp (Teacher.ramp_launch, launch_ramp_m).
Same check as scripts/rg2/legality.py (static fields are taken from legality.json); only the teacher's lap-0 lateral reference differs.
usage: python scripts/rg2/legality_ramp.py [--ramp 150] [--workers 4] [--only T ...]    writes data_aux/teacher/legality_ramp.json"""
import argparse, json, math, multiprocessing as mp, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "methods" / "G")]
import ruler_v2.track as trk
trk._DATA_DIR = ROOT / "data_aux" / "tracks"
SLIM = ROOT / ".scratch" / "slim_plans"
OLD = json.loads((ROOT / "data_aux/teacher/legality.json").read_text())
RAMP = 150.0


def check(t):
    import dagger as DG, mirror as MR
    from ruler_v2.sim import run_policy
    DG.LAUNCH_RAMP_M = RAMP
    o = OLD[t]
    r = {"track": t, "platform": o["platform"], "launch_ramp_m": RAMP}
    try:
        plan, teacher = DG._get(t, str(SLIM))
        teacher.set_mode("RB"); teacher.reset()
        res = run_policy(teacher.act, MR.load_track(t))
        r.update(valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"], min_margin=res.get("min_margin"))
        r["lap2_finite"] = res["lap2"] is not None and math.isfinite(float(res["lap2"]))
        static = o["all_finite"] and o["plan_in_bounds"] and not o["missing_keys"]
        r["legal"] = bool(static and r["valid"] and r["lap2_finite"])
        r["legal_before"] = bool(o["legal"])
    except Exception as e:
        r.update(legal=False, legal_before=bool(o["legal"]), error=f"{type(e).__name__}: {e}")
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ramp", type=float, default=150.0); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="*"); ap.add_argument("--out", default=str(ROOT / "data_aux/teacher/legality_ramp.json"))
    a = ap.parse_args(); RAMP = a.ramp
    jobs = [t for t in sorted(OLD) if not a.only or t in a.only]
    out = {}
    with mp.get_context("fork").Pool(min(a.workers, 4)) as pool:
        for r in pool.imap_unordered(check, jobs):
            out[r["track"]] = r
            Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True))
            print(r["track"], r.get("legal"), r.get("legal_before"), r.get("reason"), r.get("error", ""), flush=True)
