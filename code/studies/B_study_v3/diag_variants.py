"""P7 austin diagnosis, experiment 2b: tracker variants that only toggle EXISTING tracker options / swap which plan the out-lap follows (no model, threshold or plan-file change), on the v3 simulator (default params).
  --ramp M      : Teacher(launch_ramp_m=M)  (R-G2 option, default off): ramp the out-lap lateral/heading reference from the centre line over M metres
  --mainplan    : out-lap follows the MAIN (lap>=1) plan instead of the slow out-lap plan (pol.W := main plan, then _set_target)
python -B -m studies.B_study_v3.diag_variants --track austin [--ramp 300] [--mainplan] [--disturb 10]"""
import argparse, sys
from studies.B_study.common import *  # noqa
import ruler_v3.sim as s3, ruler_v3.track as t3, ruler_v3.params as p3, ruler_v3.disturb as d3

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--track", required=True); ap.add_argument("--ramp", type=float, default=0.0)
    ap.add_argument("--mainplan", action="store_true"); ap.add_argument("--disturb", type=int, default=0); ap.add_argument("--plan-dir", default=None)
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "methods" / "G"))
    import teach
    pd = a.plan_dir or str(ROOT / ".scratch" / "p7" / a.track / "plans")
    tr = t3.load_track(a.track); P = p3.load_params()
    for tag, seed in [("nominal", None)] + [(f"seed{1000 + k}", 1000 + k) for k in range(a.disturb)]:
        te = teach.Teacher(a.track, pd); te.set_mode("RB"); te.reset(); pol = te.pol
        if a.mainplan:
            pol.W = tuple(np.array(x, copy=True) for x in pol.plan_nom); pol._set_target(pol.plan_nom)
        if a.ramp > 0:
            te.ramp_launch(a.ramp)
        dist = None if seed is None else d3.sample_disturbance(seed, d3.load_disturbance_cfg())
        r = s3.run_policy(te.act, tr, P, disturb=dist)
        print(f"ramp={a.ramp} mainplan={a.mainplan}", tag, "valid" if r["valid"] else "INVALID", r["reason"], "s_viol=%s" % (None if r["s_violation"] is None else round(r["s_violation"], 1)), "t_end=%.2f" % r["t_end"], "lap2=%s" % r["lap2"], "min_margin_lap2=%s" % r["min_margin_lap2"], flush=True)
