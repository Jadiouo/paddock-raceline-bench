"""P7 legality check ON THE v3 SIMULATOR (not the OCP): slim the 3D plan, run the R-G teacher tracker (RecPolicy, mode RB; no shield, no disturbance)
for 2 laps from the real start in ruler_v3.sim with DEFAULT parameters (3D road, dyn_body on); optionally K in-model disturbance seeds.
python -B -m studies.B_study_v3.teacher_lap_v3 --track brandshatch [--plan .scratch/p7/brandshatch/plan3d_full.npz] [--disturb 10]"""
import argparse, json, sys
from pathlib import Path
from studies.B_study.common import *  # noqa
import ruler_v3.params as p3, ruler_v3.sim as s3, ruler_v3.track as t3
from ruler_v3.disturb import load_disturbance_cfg, sample_disturbance
from ruler_v3.controllers.reference import ReferenceController
KEEP = ("w_X", "w_U", "w_AL", "w_K", "X", "U", "AL", "K", "s", "ds", "L", "wl", "wr", "gv", "gbest", "ev", "eF")


def slim(track, full, plan_dir):
    z = np.load(full)
    plan_dir.mkdir(parents=True, exist_ok=True)
    np.savez(plan_dir / f"{track}.npz", **{k: z[k] for k in KEEP if k in z.files})
    return "w_X" in z.files


def run(track, plan_dir, seeds):
    sys.path.insert(0, str(ROOT / "methods" / "G"))
    import teach
    tr = t3.load_track(track)
    out = {}
    for tag, seed in [("nominal", None)] + [(f"seed{1000 + k}", 1000 + k) for k in range(seeds)]:
        te = teach.Teacher(track, str(plan_dir))
        te.set_mode("RB")
        te.reset()
        dist = None if seed is None else sample_disturbance(seed, load_disturbance_cfg())
        r = s3.run_policy(te.act, tr, p3.load_params(), disturb=dist)
        out[tag] = dict(valid=bool(r["valid"]), reason=r["reason"], lap2=r["lap2"], min_margin_lap2=r["min_margin_lap2"], t_end=r["t_end"], airborne=r["airborne_steps"])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--plan", default=None)
    ap.add_argument("--disturb", type=int, default=0)
    a = ap.parse_args()
    d = ROOT / ".scratch" / "p7" / a.track
    plan = a.plan or str(d / "plan3d_full.npz")
    has_warm = slim(a.track, plan, d / "plans")
    res = run(a.track, d / "plans", a.disturb)
    ref = s3.run_policy(ReferenceController(a.track).act, t3.load_track(a.track), p3.load_params())
    res["has_warm_plan"] = has_warm
    res["ref_lap2"] = ref["lap2"]
    (d / "legality.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))
