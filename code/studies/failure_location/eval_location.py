"""Failure location (studies/failure_location/PLAN.md): the in-process two-lap evaluation of a network driving alone, with the place and the time
of the end of every evaluation recorded.

Evaluation path: the one validated in studies/hold_check (hold length 1; `eval_hold._HoldCtl` with H = 1, which runs the same operations in
the same order as `methods/G/eval_shield.py: _Ctl.act` and the same simulator loop as `ruler_v2.sim.run_policy`).  The only difference is that the
simulator object is kept, so that the cumulative arc length at the end can be read.

Recorded per evaluation, in addition to valid / reason / lap2 / min_margin:
  s_end         cumulative arc length in metres from the start line at the end of the evaluation (`Simulator.S[S_SUNW]`; it is not wrapped, so it
                includes the first lap; a valid evaluation ends at 2 L)
  track_length  L in metres
  steps         number of control steps executed (time = steps * 0.02 s)
  t_end         end time in seconds from the simulator (`Simulator.t`)
Note: the field called `s_end` in the result files of studies/hold_check holds `t_end` (seconds), not an arc length.

NOT a harness score.  Test tracks are refused.  Run with python -B.

    python -B studies/failure_location/eval_location.py --weights s0=...npz s1=...npz s2=...npz --sha s0=e9d3288994777954 ... \
        --real-group HEAVY=a,b,c ... --group AUX-TRAINED=<list> --out out.json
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
sys.path.insert(0, str(ROOT / "studies" / "rg2_eval"))
sys.path.insert(0, str(ROOT / "studies" / "hold_check"))
sys.path.insert(0, str(ROOT))

import dagger as DG
import aux_tracks as AT
import eval_hold as EH                 # the validated evaluation path (hold length 1) and the list reader
from ruler_v2.sim import Simulator, S_SUNW
from ruler_v2.track import load_track
from harness_v2 import splits

HOLD = 1
TEST_NAMES = EH.TEST_NAMES


def run_one(name, weights, kind):
    tr = load_track(name)
    t0 = time.process_time()
    ctl = EH._HoldCtl(tr, weights, HOLD)
    sim = Simulator(tr)                              # same construction as ruler_v2.sim.run_policy (default parameters, 2 laps, no disturbance)
    while not sim.finished:
        sim.step(*ctl.act(sim.obs()))
    res = sim.result()
    cpu = time.process_time() - t0
    return {"kind": kind, "track": name, "valid": bool(res["valid"]), "reason": res["reason"], "lap2": res["lap2"],
            "s_end": float(sim.S[S_SUNW]), "track_length": float(res["track_length"]), "steps": int(res["steps"]), "t_end": float(res["t_end"]),
            "min_margin": res.get("min_margin"), "cpu_s": cpu, "hold": HOLD}


def safe_job(j):
    try:
        r = run_one(j["name"], j["weights"], j["kind"])
        r["error"] = None
        return r
    except Exception:
        return {"kind": j["kind"], "track": j["name"], "valid": False, "reason": "ERROR", "lap2": None, "s_end": None, "track_length": None,
                "steps": None, "t_end": None, "min_margin": None, "cpu_s": None, "hold": HOLD, "error": traceback.format_exc()[-600:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True, help="name=path.npz")
    ap.add_argument("--sha", nargs="*", default=[], help="name=sha256 prefix that the weight file must have")
    ap.add_argument("--real-group", action="append", default=[], help="GROUPNAME=name,name,... real tracks of data_v2 (training or validation group)")
    ap.add_argument("--group", action="append", default=[], help="GROUPNAME=listfile|json(usable)|comma list of auxiliary tracks")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--track-dir", default=str(ROOT / "studies" / "failure_location" / "run" / "track_dir"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.workers = max(1, min(a.workers, 2))
    real, aux = {}, {}
    for g in a.real_group:
        k, v = g.split("=", 1)
        real[k] = EH.read_list(v)
    for g in a.group:
        k, v = g.split("=", 1)
        aux[k] = EH.read_list(v)
    names = [t for v in real.values() for t in v] + [t for v in aux.values() for t in v]
    if any(t.strip().lower() in TEST_NAMES or t in splits.TEST for t in names):
        raise SystemExit("refused: test-group track")
    if any(t not in (splits.TRAIN | splits.VAL) for v in real.values() for t in v):
        raise SystemExit("refused: --real-group names must be training or validation tracks")
    W = dict(x.split("=", 1) for x in a.weights)
    sha = {nm: hashlib.sha256(Path(p).read_bytes()).hexdigest() for nm, p in W.items()}
    for x in a.sha:
        nm, pre = x.split("=", 1)
        if not sha[nm].startswith(pre):
            raise SystemExit(f"refused: sha256 of {nm} is {sha[nm][:16]}, expected prefix {pre}")
    AT.install_track_dir(a.track_dir, ROOT / "data_aux" / "tracks", sorted({t for v in aux.values() for t in v}))
    grp_of = {}
    for k, v in list(real.items()) + list(aux.items()):
        for t in v:
            grp_of[t] = k if t not in grp_of else grp_of[t] + "+" + k
    tracks = [t for v in real.values() for t in v] + [t for v in aux.values() for t in v]
    jobs = [dict(name=t, weights=str(Path(p).resolve()), kind=nm) for nm, p in W.items() for t in tracks]
    t0 = time.time()
    res = DG.pmap(safe_job, jobs, a.workers)
    wall = time.time() - t0
    for r in res:
        r["group"] = grp_of[r["track"]]
        r["weights_name"] = r["kind"]
    out = {"wall_s": wall, "n_jobs": len(jobs), "hold": HOLD, "weights": {k: str(Path(v)) for k, v in W.items()}, "sha256": sha,
           "track_dir": "studies/failure_location/run/track_dir", "students": res}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1))
    n_err = sum(1 for r in res if r.get("error"))
    print(f"done {len(res)} jobs in {wall:.1f}s, errors {n_err}")


if __name__ == "__main__":
    main()
