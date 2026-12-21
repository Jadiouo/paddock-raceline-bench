"""Diagnostic replay (NOT a scoring): nominal 2-lap run of methods/G/policy.py (student + shield) in the in-process ruler Simulator,
recording at every control step which source drove the car (student / backup / envelope).  Used only for the shield attribution
and for marking shield segments in the DEMO / replay.  The lap2 it prints must equal the harness lap2 of the same track (determinism check).
    python -B studies/G_eval/shield_trace.py TRACK OUT.json
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
G = ROOT / "methods" / "G"
sys.path.insert(0, str(G))
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ.setdefault("RACELINE_ROOT", str(ROOT))
import numpy as np
import policy as PO
from ruler_v2.sim import run_policy
from ruler_v2.track import load_track


def main(track, out):
    tr = load_track(track)
    ctl = PO.GeneralistController(track)
    rec = []
    def act(o):
        cmd = ctl.act(o)
        rec.append((int(o["lap"]), float(o["s"]), float(o["t"]), ctl.shield.last_source if ctl.shield else "student"))
        return cmd
    t0 = time.process_time()
    res = run_policy(act, tr)
    cpu = time.process_time() - t0
    L = float(tr.length)
    lap = np.array([r[0] for r in rec]); s = np.array([r[1] for r in rec]); src = np.array([r[3] for r in rec])
    # segments of lap index 1 (the second lap = the scored one): [s_start, s_end, kind]
    segs = []
    m = lap == 1
    idx = np.flatnonzero(m)
    cur = None
    for i in idx:
        k = src[i]
        if k != "student":
            if cur and cur[2] == k and s[i] - cur[1] < 15.0:
                cur[1] = s[i]
            else:
                if cur: segs.append(cur)
                cur = [float(s[i]), float(s[i]), k]
        # student steps do not close a segment immediately (merge gaps < 15 m)
    if cur: segs.append(cur)
    per = {}
    for name, mm in (("all", np.ones_like(m)), ("lap2", m)):
        n = int(mm.sum())
        per[name] = {"steps": n, "backup_frac": float((src[mm] == "backup").sum() / max(n, 1)), "env_frac": float((src[mm] == "env").sum() / max(n, 1))}
        ds = np.diff(np.where(mm, lap * L + s, np.nan), prepend=np.nan)
        ds = np.nan_to_num(np.clip(ds, 0, None))
        tot = ds.sum()
        per[name]["backup_dist_frac"] = float(ds[src == "backup"].sum() / max(tot, 1e-9))
        per[name]["env_dist_frac"] = float(ds[src == "env"].sum() / max(tot, 1e-9))
    doc = {"track": track, "valid": bool(res["valid"]), "lap2": res["lap2"], "reason": res["reason"], "length": L, "cpu_s": cpu,
           "stats": per, "shield_stats": ctl.shield.stats() if ctl.shield else None, "segments_lap2": [[round(a, 1), round(b, 1), k] for a, b, k in segs],
           "n_segments": len(segs)}
    Path(out).write_text(json.dumps(doc, indent=1))
    print(json.dumps({k: doc[k] for k in ("track", "valid", "lap2", "n_segments", "stats")}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
