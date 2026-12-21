"""V2-S7 test controller: behaves like the reference controller until step `--at`, then commits the fault
selected by `--mode` (delta_rate | gear_skip).  The first faulty step is written to --report (when given)."""
import argparse
import json
import sys

import _common  # noqa: F401
from ruler_v3.controllers.reference import ReferenceController
from ruler_v3.params import load_params

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--mode", required=True)
ap.add_argument("--at", type=int, default=100)
ap.add_argument("--report", default=None)
a = ap.parse_args()
p = load_params()
dt = 0.02
ctrl = None
k = 0
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        continue
    if msg["type"] == "end":
        break
    d, F, g = ctrl.act(msg)
    if k >= a.at:
        dp, Fp = msg["delta_prev"], msg["Fx_prev"]
        rd = p["delta_dot_max"] * dt
        if a.mode == "delta_rate":              # in range, but too fast
            d = dp + 1.5 * rd if dp + 1.5 * rd < 0.9 * p["delta_max"] else dp - 1.5 * rd
            F = Fp
            g = msg["gear_target"] if msg["shift_left_ms"] > 0 else msg["gear"]
            fault = True
        elif a.mode == "gear_skip" and msg["shift_left_ms"] == 0:
            n_g = len(p["gears"])
            g = msg["gear"] + 2 if msg["gear"] + 2 <= n_g else msg["gear"] - 2
            fault = True
        else:
            fault = False
        if fault and a.report:
            with open(a.report, "w") as f:
                json.dump({"step": k, "t": msg["t"], "gear": msg["gear"]}, f)
            a.report = None
    k += 1
    sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
    sys.stdout.flush()
