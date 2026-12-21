"""V2-T4c test controller: drives the reference line until shortly before a self-crossing of the track (found from the
track geometry with ruler_v2.track.crossings), then pure-pursuits onto the OTHER branch (a shortcut skipping the loop)."""
import argparse
import json
import math
import sys

import _common  # noqa: F401
from ruler_v2.controllers.reference import ReferenceController
from ruler_v2.track import crossings

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--lead", type=float, default=15.0, help="start turning this far before the crossing [m]")
a = ap.parse_args()
ctrl = None
cross = None
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        cross = crossings(ctrl.track)[0]
        s_a, s_b = (cross["s_a"], cross["s_b"]) if isinstance(cross, dict) else cross
        continue
    if msg["type"] == "end":
        break
    d, F, g = ctrl.act(msg)
    if msg["lap"] == 0 and s_a - a.lead < msg["s"] < s_a + 400:
        tx, ty, _ = ctrl.track.pose(s_b + 40.0)
        ang = math.atan2(ty - msg["Y"], tx - msg["X"]) - msg["psi"]
        ang = (ang + math.pi) % (2 * math.pi) - math.pi
        Ld = max(8.0, math.hypot(tx - msg["X"], ty - msg["Y"]))
        want = math.atan(2 * ctrl.L_wb * math.sin(ang) / Ld)
        dm = 0.98 * ctrl.p["delta_max"]
        rate = 0.95 * ctrl.p["delta_dot_max"] * 0.02
        want = min(max(want, -dm), dm)
        d = min(max(want, msg["delta_prev"] - rate), msg["delta_prev"] + rate)
    sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
    sys.stdout.flush()
