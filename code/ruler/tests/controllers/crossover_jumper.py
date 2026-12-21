"""T4 test controller: drives the reference line until shortly before the
Suzuka crossover, then pure-pursuits onto the OTHER branch of the figure 8
(a shortcut skipping ~2.4 km of track)."""
import argparse
import json
import math
import sys

import _common  # noqa: F401
from ruler.controllers.reference import ReferenceController
from ruler.tests.crossover import find_crossover

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--lead", type=float, default=60.0, help="start turning this far before the crossing [m]")
a = ap.parse_args()
ctrl = None
cross = None
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        cross = find_crossover(ctrl.track)
        continue
    if msg["type"] == "end":
        break
    d, F = ctrl.act(msg)
    s_a, s_b = cross
    if msg["lap"] == 0 and msg["s"] > s_a - a.lead and msg["s"] < s_a + 400:
        tx, ty, _ = ctrl.track.pose(s_b + 40.0)
        ang = math.atan2(ty - msg["Y"], tx - msg["X"]) - msg["psi"]
        ang = (ang + math.pi) % (2 * math.pi) - math.pi
        Ld = max(8.0, math.hypot(tx - msg["X"], ty - msg["Y"]))
        want = math.atan(2 * ctrl.L_wb * math.sin(ang) / Ld)
        dm = 0.98 * ctrl.p["delta_max"]
        rate = 0.95 * ctrl.p["delta_dot_max"] * 0.02
        want = min(max(want, -dm), dm)
        d = min(max(want, msg["delta_prev"] - rate), msg["delta_prev"] + rate)
    sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n")
    sys.stdout.flush()
