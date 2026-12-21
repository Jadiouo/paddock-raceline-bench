"""Test controller for V2-V9 / V2-V10 (fork D): behaves like the v2 reference controller until control step `--at`,
then commits the fault selected by `--mode`.  Run as `python -s -B vd_faulty.py --track <t> --mode <m> --at <k>`.

modes: none | float_gear | delta_rate | gear_skip | never_read (never reads stdin) | garbage | oversize | silent_after (stops
answering at step `at`: sleeps) | exit
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[3]))   # appended: repo root must not shadow installed packages

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--mode", default="none")
ap.add_argument("--at", type=int, default=100)
a = ap.parse_args()

if a.mode == "never_read":
    while True:
        time.sleep(1)

from ruler_v3.controllers.reference import ReferenceController  # noqa: E402
from ruler_v3.params import load_params  # noqa: E402

p = load_params()
DT = 0.02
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
        rate = p["delta_dot_max"] * DT
        if a.mode == "delta_rate":          # in range but 1.5x too fast
            dp = msg["delta_prev"]
            d = dp + 1.5 * rate if dp + 1.5 * rate < 0.9 * p["delta_max"] else dp - 1.5 * rate
        elif a.mode == "gear_skip":         # only when no shift is running: jump two gears
            if msg["shift_left_ms"] == 0:
                g = msg["gear"] + 2 if msg["gear"] + 2 <= len(p["gears"]) else msg["gear"] - 2
        elif a.mode == "garbage":
            sys.stdout.write("this is not json\n")
            sys.stdout.flush()
            continue
        elif a.mode == "oversize":          # > 1 MiB without a newline
            sys.stdout.write("x" * (2 << 20))
            sys.stdout.flush()
            time.sleep(5)
            continue
        elif a.mode == "silent_after":
            time.sleep(5)
        elif a.mode == "exit":
            sys.exit(3)
    k += 1
    if a.mode == "float_gear" and k > a.at:                 # gear as a JSON float (2.0) is malformed_output
        sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": float(g)}) + "\n")
        sys.stdout.flush()
        continue
    sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
    sys.stdout.flush()
