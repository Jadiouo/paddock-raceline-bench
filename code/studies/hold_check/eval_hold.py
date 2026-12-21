"""Control-rate check (studies/hold_check/PLAN.md): the in-process two-lap evaluation of a network driving alone, with a hold length H.

With hold H the network is queried at control steps 0, H, 2H, ... of an evaluation (counter reset for every evaluation) and its output
`a` (normalised action in [-1, 1]) is kept for the steps in between.  At EVERY control step the rate limiter `OL.shield(a, o, c)` is
applied with that step's observation `o`, and the gearbox runs, as in training (`methods/G/env.py: GenEnv.step`).  H = 1 executes the
same operations in the same order as `methods/G/eval_shield.py: _Ctl.act` (network, shield, gearbox) on the same track loading and the
same `run_policy`; it is the existing evaluation.  Only the network alone is run (no safety layer).

Same wrapper mechanics as studies/aux_eval/eval_aux.py: the track folder is a merged folder of symlinks installed with
`methods/G/aux_tracks.install_track_dir` (17 training + 4 validation tracks from data_v2, the requested auxiliary tracks from data_aux);
a job that raises is stored as an error row.  Test tracks are refused.  NOT a harness score.  Run with python -B.

    python -B studies/hold_check/eval_hold.py --hold 1 --weights s0=...npz s1=...npz s2=...npz \
        --sha s0=e9d3288994777954 ... --real-group HEAVY=a,b,c ... --group AUX-TRAINED=<list> --out out.json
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
sys.path.insert(0, str(ROOT))

import dagger as DG
import eval_shield as ES
import eval_students as EV            # CFG is not used by the network-alone mode; imported only so the module set matches eval_aux
import obs_lib as OL
import aux_tracks as AT
from ruler_v2.sim import run_policy
from ruler_v2.track import load_track
from harness_v2 import splits

TEST_NAMES = {"suzuka", "monza", "spa", "budapest"}


class _HoldCtl(ES._Ctl):
    """ES._Ctl with a hold: the network output is recomputed only at control steps that are multiples of H."""

    def __init__(self, tr, weights, hold):
        super().__init__(tr, weights, None, None)
        self.hold = int(hold)
        self.k = 0                  # control-step counter, zero at the start of every evaluation (one controller per evaluation)
        self.a = None

    def act(self, o):
        if self.k % self.hold == 0:
            self.a = self.net(OL.build_obs(o, self.feat, self.c))
        self.k += 1
        d, F = OL.shield(self.a, o, self.c)
        return (float(d), float(F), int(self.gearbox(o)))


def run_one(name, weights, hold, kind):
    tr = load_track(name)
    t0 = time.process_time()
    ctl = _HoldCtl(tr, weights, hold)
    res = run_policy(ctl.act, tr)
    cpu = time.process_time() - t0
    return {"kind": kind, "scenario": None, "seed": None, "track": name, "mirror": False, "mode": "student", "valid": bool(res["valid"]),
            "reason": res["reason"], "lap2": res["lap2"], "s_end": res.get("t_end"), "min_margin": res.get("min_margin"), "cpu_s": cpu,
            "hold": int(hold), "n_ctrl_steps": ctl.k}


def safe_job(j):
    try:
        r = run_one(j["name"], j["weights"], j["hold"], j["kind"])
        r["error"] = None
        return r
    except Exception:
        return {"kind": j["kind"], "scenario": None, "seed": None, "track": j["name"], "mirror": False, "mode": "student", "valid": False,
                "reason": "ERROR", "lap2": None, "s_end": None, "min_margin": None, "cpu_s": None, "hold": int(j["hold"]),
                "error": traceback.format_exc()[-600:]}


def read_list(spec):
    p = Path(spec)
    if p.is_file():
        if p.suffix == ".json":
            return json.loads(p.read_text())["usable"]
        return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    return [x for x in spec.split(",") if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", type=int, required=True)
    ap.add_argument("--weights", nargs="+", required=True, help="name=path.npz")
    ap.add_argument("--sha", nargs="*", default=[], help="name=sha256 prefix that the weight file must have")
    ap.add_argument("--real-group", action="append", default=[], help="GROUPNAME=name,name,... real tracks of data_v2 (training or validation group)")
    ap.add_argument("--group", action="append", default=[], help="GROUPNAME=listfile|json(usable)|comma list of auxiliary tracks")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--track-dir", default=str(ROOT / "studies" / "hold_check" / "run" / "track_dir"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.hold < 1:
        raise SystemExit("hold must be >= 1")
    a.workers = max(1, min(a.workers, 2))
    real, aux = {}, {}
    for g in a.real_group:
        k, v = g.split("=", 1)
        real[k] = read_list(v)
    for g in a.group:
        k, v = g.split("=", 1)
        aux[k] = read_list(v)
    names = [t for v in real.values() for t in v] + [t for v in aux.values() for t in v]
    if any(t.strip().lower() in TEST_NAMES or t in splits.TEST for t in names):
        raise SystemExit("refused: test-group track")
    if any(t not in (splits.TRAIN | splits.VAL) for v in real.values() for t in v):
        raise SystemExit("refused: --real-group names must be training or validation tracks")
    W = dict(x.split("=", 1) for x in a.weights)
    sha = {}
    for nm, p in W.items():
        h = hashlib.sha256(Path(p).read_bytes()).hexdigest()
        sha[nm] = h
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
    jobs = [dict(name=t, weights=str(Path(p).resolve()), hold=a.hold, kind=nm) for nm, p in W.items() for t in tracks]
    t0 = time.time()
    res = DG.pmap(safe_job, jobs, a.workers)
    wall = time.time() - t0
    for r in res:
        r["group"] = grp_of[r["track"]]
        r["weights_name"] = r["kind"]
    out = {"wall_s": wall, "n_jobs": len(jobs), "hold": a.hold, "weights": {k: str(Path(v)) for k, v in W.items()},
           "sha256": sha, "track_dir": "studies/hold_check/run/track_dir", "students": res}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1))
    n_err = sum(1 for r in res if r.get("error"))
    print(f"done {len(res)} jobs in {wall:.1f}s, errors {n_err}")


if __name__ == "__main__":
    main()
