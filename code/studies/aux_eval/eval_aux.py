"""Auxiliary-track closed-loop diagnostic (studies/aux_eval/PREREG.md): the SAME evaluation as studies/rg2_eval/eval_students.py
(same job dicts, same shield CFG, same ES.job -> methods/G/eval_shield.run_one -> ruler_v2 run_policy), pointed at a merged track
folder that also holds the auxiliary tracks (methods/G/aux_tracks.install_track_dir, the training-time mechanism).  Only differences:
  * modes are selectable (default student alone; eval_students always runs student and shield);
  * a job that raises is recorded as an error row instead of aborting the whole pool;
  * every row gets extra fields: seed (weights name), group, wall time of the whole call is not per-row.
Test tracks are refused.  NOT a harness score.  Run with python -B (the evaluation imports frozen modules).

    python -B studies/aux_eval/eval_aux.py --weights s0=studies/rg2_eval/run/v_w8/policy_alone.npz ... \
        --group AUX-TRAINED=<list file> [--group NAME=<list file or name,name,..>] [--real ims norisring ...] --out out.json
"""
import argparse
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
import eval_students as EV            # CFG and VAL come from here, so the configuration cannot drift
import aux_tracks as AT
from harness_v2 import splits


def read_list(spec):
    p = Path(spec)
    if p.is_file():
        if p.suffix == ".json":
            return json.loads(p.read_text())["usable"]
        return [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    return [x for x in spec.split(",") if x]


def safe_job(j):
    try:
        r = ES.job(j)
        r["error"] = None
        return r
    except Exception:
        return {"kind": j["kind"], "track": j["name"], "mode": j["mode"], "mirror": j["mirror"], "valid": False, "reason": "ERROR",
                "lap2": None, "s_end": None, "error": traceback.format_exc()[-600:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", nargs="+", required=True, help="name=path.npz")
    ap.add_argument("--group", action="append", default=[], help="GROUPNAME=listfile|json(usable)|comma list of auxiliary tracks")
    ap.add_argument("--real", nargs="*", default=[], help="real validation/training track names (data_v2), group label REAL")
    ap.add_argument("--modes", nargs="+", default=["student"], choices=["student", "shield"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--track-dir", default=str(ROOT / "studies" / "aux_eval" / "run" / "track_dir"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.workers = max(1, min(a.workers, 4))
    groups = {}
    for g in a.group:
        k, v = g.split("=", 1)
        groups[k] = read_list(v)
    aux = sorted({t for v in groups.values() for t in v})
    if any(t in splits.TEST for t in aux + a.real):
        raise SystemExit("refused: test-group track")
    AT.install_track_dir(a.track_dir, ROOT / "data_aux" / "tracks", aux)   # symlinks (21 real data_v2 tracks + aux); _DATA_DIR -> it
    grp_of = {t: "REAL" for t in a.real}
    for k, v in groups.items():
        for t in v:
            grp_of[t] = k if t not in grp_of else grp_of[t] + "+" + k
    W = dict(x.split("=", 1) for x in a.weights)
    jobs = []
    for nm, p in W.items():
        for t in list(a.real) + [t for v in groups.values() for t in v]:
            for m in a.modes:
                jobs.append(dict(name=t, mode=m, weights=str(Path(p).resolve()), mirror=False, shield_cfg=EV.CFG, kind=nm))
    t0 = time.time()
    res = DG.pmap(safe_job, jobs, a.workers)
    wall = time.time() - t0
    for r in res:
        r["group"] = grp_of[r["track"]]
        r["weights_name"] = r["kind"]
    out = {"wall_s": wall, "n_jobs": len(jobs), "weights": {k: str(Path(v)) for k, v in W.items()}, "modes": a.modes,
           "track_dir": str(a.track_dir), "students": res}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1))
    n_err = sum(1 for r in res if r.get("error"))
    print(f"done {len(res)} jobs in {wall:.1f}s, errors {n_err}")


if __name__ == "__main__":
    main()
