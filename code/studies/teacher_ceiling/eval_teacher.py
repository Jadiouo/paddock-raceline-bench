"""Teacher under the evaluation conditions (studies/teacher_ceiling/PLAN.md): the in-process two-lap evaluation (start line, centre line, 20 m/s,
two laps, second lap timed, the simulator's validity rules) of the teacher of `methods/G/teach.py` and of the reference controller.

Rows ("kind"):
  teacher    `Teacher(track, plan_dir, launch_ramp_m=RAMP)` in mode RB, reset before the drive, queried at every control step.
             Command interface ("command"):
               native    the teacher's own (delta, Fx, gear).  This is what `methods/G/teacher_lap.py` and `scripts/rg2/legality_ramp.py` do
                         (the check that selected the 234 auxiliary tracks): no rate limiter, the teacher's own gear.
               gearbox   the teacher's (delta, Fx) with the gear taken from the student's rule-based gearbox (`obs_lib.Gearbox`, called once per
                         control step with that step's observation, as `eval_shield._Ctl.act` and `GenEnv.step` do).
               iface     the full student interface: the teacher's (delta, Fx) -> `teach.to_action` (normalised action in [-1, 1]) -> `obs_lib.shield`
                         (range and rate limiter) -> student gearbox.  This is the command path of a network that reproduces the teacher exactly.
  reference  `ruler_v2.controllers.reference.ReferenceController(track)` as in `methods/G/train.py: reference_times`.
All rows come from one simulator loop that keeps the simulator object (identical to `ruler_v2.sim.run_policy`, no disturbance, default parameters)
and so can record s_end (cumulative arc length in metres at the end, not wrapped), track_length, steps and t_end.

Groups: `--group NAME=LIST[@PLANDIR]`.  LIST is a list file, a JSON with "usable", or a comma list.  Every track of every group is driven by the
reference controller.  With `@PLANDIR` the tracks are also driven by the teacher for every (ramp, command) requested; `@default` means the plans
of `methods/G/teacher/plans`, any other value is a directory of plan files (`Teacher(..., plan_dir=)`; a missing file falls back to the default
directory, as in training).  Real tracks of the training and validation groups are linked from data_v2; all other names must be auxiliary tracks.

NOT a harness score.  Test tracks are refused.  Run with python -B.
"""
import argparse
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G"))
sys.path.insert(0, str(ROOT))

import dagger as DG
import obs_lib as OL
import aux_tracks as AT
import teach as TE
from ruler_v2 import params as prm
from ruler_v2.sim import Simulator, S_SUNW
from ruler_v2.track import load_track
from ruler_v2.controllers.reference import ReferenceController
from harness_v2 import splits

TEST_NAMES = {"suzuka", "monza", "spa", "budapest"}
COMMANDS = ("native", "gearbox", "iface")


def drive(act, tr):
    sim = Simulator(tr)                              # same construction as ruler_v2.sim.run_policy (default parameters, 2 laps, no disturbance)
    while not sim.finished:
        sim.step(*act(sim.obs()))
    res = sim.result()
    return {"valid": bool(res["valid"]), "reason": res["reason"], "lap2": res["lap2"], "s_end": float(sim.S[S_SUNW]),
            "track_length": float(res["track_length"]), "steps": int(res["steps"]), "t_end": float(res["t_end"]), "min_margin": res.get("min_margin")}


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def run_teacher(name, plan_dir, ramp, command):
    tr = load_track(name)
    c = OL.consts_from_params(prm.load_params())
    T = TE.Teacher(name, plan_dir, launch_ramp_m=ramp)
    T.set_mode("RB")
    T.reset()
    gb = OL.Gearbox(c)

    if command == "native":
        act = T.act
    elif command == "gearbox":
        def act(o):
            d, F, _g = T.act(o)
            return (d, F, int(gb(o)))
    elif command == "iface":
        def act(o):
            d, F, _g = T.act(o)
            d2, F2 = OL.shield(TE.to_action(d, F, c), o, c)
            return (float(d2), float(F2), int(gb(o)))
    else:
        raise ValueError(command)
    t0 = time.process_time()
    r = drive(act, tr)
    r["cpu_s"] = time.process_time() - t0
    pp = TE.plan_path(name, plan_dir)
    r["plan_file"] = str(Path(pp).resolve().relative_to(ROOT))
    r["plan_sha256"] = _sha(pp)
    return r


def run_reference(name):
    tr = load_track(name)
    t0 = time.process_time()
    r = drive(ReferenceController(name).act, tr)
    r["cpu_s"] = time.process_time() - t0
    return r


def safe_job(j):
    base = {"kind": j["kind"], "track": j["track"], "group": j["group"], "ramp": j.get("ramp"), "command": j.get("command")}
    try:
        r = run_reference(j["track"]) if j["kind"] == "reference" else run_teacher(j["track"], j["plan_dir"], j["ramp"], j["command"])
        base.update(r)
        base["error"] = None
    except Exception:
        base.update({"valid": False, "reason": "ERROR", "lap2": None, "s_end": None, "track_length": None, "steps": None, "t_end": None,
                     "min_margin": None, "cpu_s": None, "error": traceback.format_exc()[-600:]})
    return base


def read_list(spec):
    p = Path(spec)
    if p.is_file():
        if p.suffix == ".json":
            return json.loads(p.read_text())["usable"]
        return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    return [x for x in spec.split(",") if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", action="append", required=True, help="NAME=LIST[@PLANDIR|@default]")
    ap.add_argument("--ramps", nargs="+", type=float, default=[150.0, 0.0])
    ap.add_argument("--commands", nargs="+", default=list(COMMANDS), choices=COMMANDS)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--track-dir", default=str(ROOT / "studies" / "teacher_ceiling" / "run" / "track_dir"))
    ap.add_argument("--no-reference", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.workers = max(1, min(a.workers, 2))
    groups = {}
    for g in a.group:
        k, v = g.split("=", 1)
        lst, _, pd = v.partition("@")
        groups[k] = (read_list(lst), None if pd == "" else (None if pd == "default" else str((ROOT / pd).resolve())), pd != "")
    names = [t for v in groups.values() for t in v[0]]
    if any(t.strip().lower() in TEST_NAMES or t in splits.TEST for t in names):
        raise SystemExit("refused: test-group track")
    if len(set(names)) != len(names):
        raise SystemExit("refused: a track is listed twice")
    aux = sorted(t for t in names if t not in (splits.TRAIN | splits.VAL))
    AT.install_track_dir(a.track_dir, ROOT / "data_aux" / "tracks", aux)
    jobs = []
    for gname, (lst, pdir, has_teacher) in groups.items():
        for t in lst:
            if not a.no_reference:
                jobs.append(dict(kind="reference", track=t, group=gname))
            if has_teacher:
                for ramp in a.ramps:
                    for cmd in a.commands:
                        jobs.append(dict(kind="teacher", track=t, group=gname, plan_dir=pdir, ramp=float(ramp), command=cmd))
    t0 = time.time()
    res = DG.pmap(safe_job, jobs, a.workers)
    wall = time.time() - t0
    out = {"wall_s": wall, "n_jobs": len(jobs), "ramps": a.ramps, "commands": a.commands, "track_dir": "studies/teacher_ceiling/run/track_dir",
           "groups": {k: {"tracks": v[0], "plan_dir": v[1], "teacher": v[2]} for k, v in groups.items()}, "rows": res}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1))
    n_err = sum(1 for r in res if r.get("error"))
    print(f"done {len(res)} jobs in {wall:.1f}s, errors {n_err}")


if __name__ == "__main__":
    main()
