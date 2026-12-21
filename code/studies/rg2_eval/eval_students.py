"""R-G2 step 5 evaluation: in-process 2-lap runs (same code path as R-G's eval_shield.py: policy-class controller on the numpy ruler
Simulator, student alone and student + shield with the R-G shield configuration) for several weight files on the 4 validation tracks and
the 17 training tracks; teacher 2-lap laps on the R-G training teacher tracks.  Test tracks are refused.  NOT a harness score.

    python studies/rg2_eval/eval_students.py --weights name=path.npz ... --out out.json [--teacher] [--workers 4]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT))

import dagger as DG
import eval_shield as ES
import teacher_lap as TL
from harness_v2 import splits

VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
CFG = dict(horizon_s=5.0, margin_min=0.4, env_lat_scale=1.25, env_k=1.05, speed_env=True, hold_s=1.5, calm_off=False, slip_brake=False,
           fast_check=True, tick_steps=10, model_sub=2, backup_kind="ref")      # = eval_shield.py defaults = the selection configuration


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True, help="name=path.npz")
    ap.add_argument("--tracks", nargs="*", default=None)
    ap.add_argument("--teacher", action="store_true", help="also the teacher's 2-lap time on the R-G teacher tracks (launch ramp 150)")
    ap.add_argument("--plan-dir", default=str(ROOT / "data_aux" / "teacher_plans"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    tracks = a.tracks or VAL + sorted(splits.TRAIN)
    if any(t in splits.TEST for t in tracks):
        raise SystemExit("refused: test-group track")
    a.workers = max(1, min(a.workers, 4))
    W = dict(x.split("=", 1) for x in a.weights)
    jobs = []
    for nm, p in W.items():
        for t in tracks:
            for m in ("student", "shield"):
                jobs.append(dict(name=t, mode=m, weights=str(Path(p).resolve()), mirror=False, shield_cfg=CFG, kind=nm))
    res = DG.pmap(ES.job, jobs, a.workers)
    out = {"students": res}
    if a.teacher:
        DG.LAUNCH_RAMP_M = 150.0
        import teach
        tt = [t for t in sorted(splits.TRAIN) if t in teach.available_plans(a.plan_dir)]
        out["teacher"] = DG.pmap(TL.one, [(t, "RB", a.plan_dir, None) for t in tt], a.workers)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1))
    for r in res:
        print(r["kind"], r["track"], r["mode"], r["valid"], r["lap2"], r.get("backup_frac"))


if __name__ == "__main__":
    main()
