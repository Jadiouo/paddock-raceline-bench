"""P7 austin diagnosis, experiment 1: the v2 FLAT plan (v2 OCP finals -> studies.B_study.rb2_plan, no 3D) on (a) the v2 simulator, (b) the v3 simulator with flat=True,
(c) the v3 simulator with default params (3D road).  Same teacher tracker (RecPolicy, mode RB), nominal + K disturbance seeds.  Diagnosis only.
python -B -m studies.B_study_v3.diag_v2flat --track austin [--disturb 10]"""
import argparse, json, sys
from studies.B_study.common import *  # noqa
from studies.B_study import rb2_plan as rb2
import studies.B_study_v3.teacher_lap_v3 as tl


def run(track, plan_dir, seeds, sim, load_track, params, dist_mod):
    sys.path.insert(0, str(ROOT / "methods" / "G"))
    import teach
    tr = load_track(track)
    out = {}
    for tag, seed in [("nominal", None)] + [(f"seed{1000 + k}", 1000 + k) for k in range(seeds)]:
        te = teach.Teacher(track, str(plan_dir)); te.set_mode("RB"); te.reset()
        dist = None if seed is None else dist_mod.sample_disturbance(seed, dist_mod.load_disturbance_cfg())
        r = sim.run_policy(te.act, tr, params, disturb=dist)
        out[tag] = dict(valid=bool(r["valid"]), reason=r["reason"], lap2=r["lap2"], min_margin_lap2=r["min_margin_lap2"], t_end=r["t_end"], s_viol=r.get("s_violation"))
        print(tag, out[tag], flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--track", required=True); ap.add_argument("--disturb", type=int, default=0)
    a = ap.parse_args()
    d = ROOT / ".scratch" / "p7" / a.track; dd = d / "diag"; dd.mkdir(exist_ok=True)
    pd = dd / "v2plan"; pd.mkdir(exist_ok=True)
    full = dd / "v2plan_full.npz"
    if not full.exists():
        rb2.build(a.track, str(d / "C1.0_lsd1.0.npz"), str(full), True, margin=1.0, warm_npz=str(d / "WSb_nolsd.npz"))
    tl.slim(a.track, full, pd)
    import ruler_v2.sim as s2, ruler_v2.track as t2, ruler_v2.disturb as d2
    import ruler_v3.sim as s3, ruler_v3.track as t3, ruler_v3.disturb as d3, ruler_v3.params as p3
    res = {}
    res["v2_sim"] = run(a.track, pd, a.disturb, s2, t2.load_track, None, d2)
    res["v3_sim_flat"] = run(a.track, pd, a.disturb, s3, t3.load_track, p3.load_params(dict(flat=True)), d3)
    res["v3_sim_3d_with_v2plan"] = run(a.track, pd, 0, s3, t3.load_track, p3.load_params(), d3)
    (dd / "exp1.json").write_text(json.dumps(res, indent=1, default=float))
