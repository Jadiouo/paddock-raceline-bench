"""UNOFFICIAL in-process lap of the reference controller (ruler_v2/controllers/reference.py) on auxiliary tracks.
ruler_v2.score reads only data_v2/tracks (hard-coded ROOT/data_v2 in main(); _score_policy loads via the default
data dir), so aux tracks cannot go through the official scorer.  Here: ruler_v2.track._DATA_DIR is rebound IN THIS
PROCESS to the track's parent directory (no file is changed), then Simulator + ReferenceController run in-process
(CPU).  Usage: ref_trial.py <out.json> <aux|v2>:<name> ..."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, AUX_DIR, V2_DIR  # noqa: E402
from ruler_v2 import track as trk, sim  # noqa: E402
from ruler_v2.controllers.reference import ReferenceController  # noqa: E402
from ruler_v2.params import load_params  # noqa: E402


def lap(kind, name):
    base = AUX_DIR if kind == "aux" else V2_DIR
    trk._DATA_DIR = base
    T = trk.load_track(name, base)
    p = load_params()
    ctl = ReferenceController(name, p)
    t0 = time.time()
    res = sim.run_policy(ctl.act, T, p)
    L = T.length
    out = dict(track=name, kind=kind, length_m=L, valid=res["valid"], reason=res["reason"], lap2_s=res["lap2"],
               mean_speed_ms=(L / res["lap2"]) if res["lap2"] else None, min_margin_lap2=res["min_margin_lap2"],
               time_limit_s=trk.time_limit_s(T), wall_s=round(time.time() - t0, 1))
    return out


if __name__ == "__main__":
    out = []
    for a in sys.argv[2:]:
        k, n = a.split(":")
        r = lap(k, n)
        print(r, flush=True)
        out.append(r)
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n")
