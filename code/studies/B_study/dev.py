"""In-process dev loop for R-B2 (uses the ruler's Simulator directly; NOT a scoring).  python -m studies.B_study.dev --track sakhir"""
import argparse, json
from .common import *  # noqa
from ruler_v2 import sim
from . import policy as P

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--plan", default=None)
    ap.add_argument("--cfg", default="{}")
    ap.add_argument("--v0", type=float, default=None)
    ap.add_argument("--gear0", type=int, default=None)
    ap.add_argument("--dump", default=None)
    a = ap.parse_args()
    T, p = load(a.track)
    if a.v0 is not None:
        p = dict(p, v0=a.v0)
    if a.gear0 is not None:
        p = dict(p, gear0=a.gear0)
    pol = P.Policy(a.track, a.plan, json.loads(a.cfg))
    res = sim.run_policy(pol.act, T, p, record=True)
    print(a.track, "valid", res["valid"], res["reason"], "t_viol", res["t_violation"], "s_viol", res["s_violation"],
          "lap2", res["lap2"], "min_margin", res["min_margin"], flush=True)
    if a.dump:
        np.savez(a.dump, log=res["log"], cols=np.array(res["log_cols"]))
