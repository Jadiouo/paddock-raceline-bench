"""Full-lap check of the teacher (in-process Simulator, 50 Hz, no shield, no disturbance; NOT an official score): 2 laps from the
real start, valid? lap-2 time, minimum edge margin.  Also with the K = 10 in-model disturbance seeds (--disturb K) to see how often
the 2-lap run stays valid.

    python methods/G/teacher_lap.py --tracks sakhir oschersleben --mode RB [--plan-dir D] [--disturb 10] [--out f.json]
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dagger as DG
from ruler_v2.sim import run_policy
import mirror as MR
load_track = MR.load_track
from ruler_v2.disturb import load_disturbance_cfg, sample_disturbance


TREF = False


def one(job):
    t, mode, plan_dir, seed = job
    plan, teacher = DG._get(t, plan_dir)
    teacher.set_mode(mode)
    teacher.reset()
    dist = None if seed is None else sample_disturbance(seed, load_disturbance_cfg())
    r = run_policy(teacher.act, load_track(t), disturb=dist)
    out = {"track": t, "mode": mode, "seed": seed, "valid": bool(r["valid"]), "lap2": r["lap2"], "reason": r["reason"],
           "min_margin": r.get("min_margin")}
    if TREF and seed is None:                       # reference controller (T_ref) on the same track, same simulator
        rr = run_policy(MR.mirrored_reference(t).act, load_track(t))
        out["T_ref"] = rr["lap2"] if rr["valid"] else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", nargs="+", required=True)
    ap.add_argument("--mode", default="RB")
    ap.add_argument("--plan-dir", default=None)
    ap.add_argument("--disturb", type=int, default=0, help="number of in-model disturbance seeds (0 = none)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--tref", action="store_true", help="also run the reference controller (T_ref)")
    ap.add_argument("--launch-ramp-m", type=float, default=0.0, help="R-G2: ramp the launch-lap lateral reference over this many m (0 = R-G)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    DG.LAUNCH_RAMP_M = a.launch_ramp_m
    global TREF
    TREF = a.tref
    jobs = [(t, a.mode, a.plan_dir, None) for t in a.tracks] + [(t, a.mode, a.plan_dir, 1000 + k) for t in a.tracks for k in range(a.disturb)]
    res = DG.pmap(one, jobs, a.workers)
    for r in res:
        print(json.dumps(r))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
