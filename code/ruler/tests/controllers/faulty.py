"""T5 test controller: behaves like the reference controller until step
`--at`, then commits the fault selected by `--mode`."""
import argparse
import json
import sys
import time

import _common  # noqa: F401  (adds repo root to sys.path)
from ruler.controllers.reference import ReferenceController
from ruler.params import load_params

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--mode", required=True)
ap.add_argument("--at", type=int, default=100)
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
    d, F = ctrl.act(msg)
    if k >= a.at:
        dp, Fp = msg["delta_prev"], msg["Fx_prev"]
        rd, rf = p["delta_dot_max"] * dt, p["Fx_dot_max"] * dt
        if a.mode == "delta_range":     # walk past delta_max in legal rate steps
            d = dp + 0.9 * rd
            F = Fp
        elif a.mode == "fx_range":
            d = dp
            F = Fp + 0.9 * rf
        elif a.mode == "delta_rate":    # in range, but too fast
            d = dp + 1.5 * rd if dp + 1.5 * rd < 0.9 * p["delta_max"] else dp - 1.5 * rd
            F = Fp
        elif a.mode == "fx_rate":
            d = dp
            F = Fp + 1.5 * rf if Fp + 1.5 * rf < 0.9 * p["Fd_max"] else Fp - 1.5 * rf
        elif a.mode == "timeout":
            time.sleep(3.0)
        elif a.mode == "garbage":
            sys.stdout.write("this is not json\n")
            sys.stdout.flush()
            continue
        elif a.mode == "missing_key":
            sys.stdout.write(json.dumps({"delta": 0.0}) + "\n")
            sys.stdout.flush()
            continue
        elif a.mode == "nan":
            sys.stdout.write('{"delta": NaN, "Fx": 0.0}\n')
            sys.stdout.flush()
            continue
        elif a.mode == "string":
            sys.stdout.write(json.dumps({"delta": "0.1", "Fx": 0.0}) + "\n")
            sys.stdout.flush()
            continue
        elif a.mode in ("bigint", "bool", "null", "str_num", "list"):
            val = {"bigint": int("1" + "0" * 400), "bool": True, "null": None, "str_num": "0.1",
                   "list": [0.0]}[a.mode]
            sys.stdout.write(json.dumps({"delta": val, "Fx": 0.0}) + "\n")
            sys.stdout.flush()
            continue
        elif a.mode == "oversize":      # > 1 MiB without a newline
            sys.stdout.write("x" * (2 << 20))
            sys.stdout.flush()
            time.sleep(5)
            continue
        elif a.mode == "extra_line":    # reply + an unsolicited second line in one write
            sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n" + json.dumps({"delta": d, "Fx": F}) + "\n")
            sys.stdout.flush()
            k += 1
            continue
        elif a.mode == "late_extra":    # reply, then an unsolicited line a bit later
            sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n")
            sys.stdout.flush()
            time.sleep(0.05)
            sys.stdout.write("unsolicited\n")
            sys.stdout.flush()
            k += 1
            continue
        elif a.mode == "exit":
            sys.exit(3)
    k += 1
    sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n")
    sys.stdout.flush()
