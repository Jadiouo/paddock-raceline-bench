"""V2-T5 test controller: behaves like the reference controller until control step `--at`, then commits the fault
selected by `--mode` (reply format {"delta", "Fx", "gear"}).  Used by V2-T5, V2-T5b, V2-T5c, V2-P8 (multi).

Modes (SDD_v2 T.2 V2-T5):  the 17 v1 modes (delta_range fx_range delta_rate fx_rate garbage missing_key nan string exit bigint
bool null str_num list oversize extra_line late_extra), `timeout`, `none` (never faulty), the 13 gear modes
(gear_range_low gear_range_high gear_skip_up gear_skip_down gear_in_shift_other gear_in_shift_back gear_overrev gear_missing
gear_float gear_bool gear_str gear_null gear_nan), the control modes `gear_repeat_target` and `gear_boundary_ok`
(legal commands, must NOT be rejected) and `multi --rows a,b[,c]` (several violated rows of T.1.8 at once, V2-P8 loop part).
Gear modes that need a particular state (shift not running, a gear that can be shifted) wait for the first control step
>= --at where it holds.  `--report FILE` receives {"step", "t", ...} of the first faulty / special step.
"""
import argparse
import json
import sys
import time

import _common  # noqa: F401
from ruler_v3.controllers.reference import ReferenceController
from ruler_v3.params import load_params

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--mode", required=True)
ap.add_argument("--at", type=int, default=100)
ap.add_argument("--rows", default="")
ap.add_argument("--report", default=None)
a = ap.parse_args()
p = load_params()
N = len(p["gears"])
dt = 0.02
ctrl = None
k = 0
phase = 0
base_gear = None
rows = {int(x) for x in a.rows.split(",") if x}


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def report(step, t, **kw):
    global phase
    if a.report:
        with open(a.report, "a") as f:
            f.write(json.dumps(dict(step=step, t=t, **kw)) + "\n")


def ratio_down(msg):
    """g_{k-1} i_f vx / R_w in units of omega_max (needs gear >= 2)"""
    return p["gears"][msg["gear"] - 2] * p["i_f"] * max(msg["vx"], 0.0) / p["R_w"] / p["omega_max"]


for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        continue
    if msg["type"] == "end":
        break
    d, F, g = ctrl.act(msg)
    g = int(g)
    mode = a.mode
    gear, tgt, sl = msg["gear"], msg["gear_target"], msg["shift_left_ms"]
    dp, Fp = msg["delta_prev"], msg["Fx_prev"]
    rd, rf = p["delta_dot_max"] * dt, p["Fx_dot_max"] * dt
    out = {"delta": d, "Fx": F, "gear": g}
    if k >= a.at:
        if mode == "delta_range":                     # walk past delta_max in legal rate steps
            out = {"delta": dp + 0.9 * rd, "Fx": Fp, "gear": g}
        elif mode == "fx_range":
            out = {"delta": dp, "Fx": Fp + 0.9 * rf, "gear": g}
        elif mode == "delta_rate":                    # in range, but too fast
            out = {"delta": dp + 1.5 * rd if dp + 1.5 * rd < 0.9 * p["delta_max"] else dp - 1.5 * rd, "Fx": Fp, "gear": g}
        elif mode == "fx_rate":
            out = {"delta": dp, "Fx": Fp + 1.5 * rf if Fp + 1.5 * rf < 0.9 * p["Fd_max"] else Fp - 1.5 * rf, "gear": g}
        elif mode == "timeout":
            time.sleep(3.0)
        elif mode == "garbage":
            sys.stdout.write("this is not json\n")
            sys.stdout.flush()
            k += 1
            continue
        elif mode == "missing_key":
            emit({"delta": 0.0})
            k += 1
            continue
        elif mode == "nan":
            sys.stdout.write('{"delta": NaN, "Fx": 0.0, "gear": %d}\n' % g)
            sys.stdout.flush()
            k += 1
            continue
        elif mode == "string":
            emit({"delta": "0.1", "Fx": 0.0, "gear": g})
            k += 1
            continue
        elif mode in ("bigint", "bool", "null", "str_num", "list"):
            val = {"bigint": int("1" + "0" * 400), "bool": True, "null": None, "str_num": "0.1", "list": [0.0]}[mode]
            emit({"delta": val, "Fx": 0.0, "gear": g})
            k += 1
            continue
        elif mode == "oversize":                      # > 1 MiB without a newline
            sys.stdout.write("x" * (2 << 20))
            sys.stdout.flush()
            time.sleep(5)
            k += 1
            continue
        elif mode == "extra_line":                    # reply + an unsolicited second line in one write
            sys.stdout.write(json.dumps(out) + "\n" + json.dumps(out) + "\n")
            sys.stdout.flush()
            k += 1
            continue
        elif mode == "late_extra":                    # reply, then an unsolicited line a bit later
            sys.stdout.write(json.dumps(out) + "\n")
            sys.stdout.flush()
            time.sleep(0.05)
            sys.stdout.write("unsolicited\n")
            sys.stdout.flush()
            k += 1
            continue
        elif mode == "exit":
            sys.exit(3)
        # ----- gear modes
        elif mode == "gear_range_low":
            out["gear"] = 0
            report(k, msg["t"])
        elif mode == "gear_range_high":
            out["gear"] = N + 1
            report(k, msg["t"])
        elif mode == "gear_skip_up" and sl == 0 and gear <= N - 2:
            out["gear"] = gear + 2
            report(k, msg["t"], gear=gear)
        elif mode == "gear_skip_down" and sl == 0 and gear >= 3:
            out["gear"] = gear - 2
            report(k, msg["t"], gear=gear)
        elif mode in ("gear_in_shift_other", "gear_in_shift_back"):
            if phase == 0 and sl == 0 and gear <= N - 2:
                out["gear"] = gear + 1                # a legal up-shift first ...
                base_gear = gear
                phase = 1
                report(k, msg["t"], gear=gear, phase=0)
            elif phase == 1:
                assert sl > 0 and tgt == base_gear + 1   # ... then, one control step later, the illegal one
                out["gear"] = base_gear + 2 if mode == "gear_in_shift_other" else base_gear
                report(k, msg["t"], gear=gear, phase=1, shift_left_ms=sl)
                phase = 2
            elif phase == 2:
                pass
        elif mode == "gear_overrev" and sl == 0 and gear >= 2 and ratio_down(msg) >= 1.01:
            out["gear"] = gear - 1
            report(k, msg["t"], gear=gear, ratio=ratio_down(msg))
        elif mode == "gear_missing":
            emit({"delta": d, "Fx": F})
            k += 1
            continue
        elif mode in ("gear_float", "gear_bool", "gear_str", "gear_null", "gear_nan"):
            lit = {"gear_float": "2.0", "gear_bool": "true", "gear_str": '"2"', "gear_null": "null", "gear_nan": "NaN"}[mode]
            sys.stdout.write('{"delta": %r, "Fx": %r, "gear": %s}\n' % (d, F, lit))
            sys.stdout.flush()
            k += 1
            continue
        # ----- control modes (legal commands)
        elif mode == "gear_repeat_target":
            if phase == 0 and sl == 0 and gear <= N - 1:
                out["gear"] = gear + 1
                phase = 1
                report(k, msg["t"], gear=gear, phase=0)
            elif phase == 1 and sl > 0:
                out["gear"] = tgt                      # repeat the target gear while the shift runs (no restart)
                report(k, msg["t"], gear=gear, phase=1, shift_left_ms=sl, gear_target=tgt)
            elif phase == 1 and sl == 0:
                phase = 2
        elif mode == "gear_boundary_ok":
            if phase == 0 and sl == 0 and gear >= 2 and 0.99 <= ratio_down(msg) <= 1.0:
                out["gear"] = gear - 1                 # down-shift landing at 0.99 omega_max <= ... <= omega_max: legal
                phase = 1
                report(k, msg["t"], gear=gear, ratio=ratio_down(msg))
        # ----- several violated rows at once
        elif mode == "multi":
            o = {"delta": d, "Fx": F, "gear": g}
            if 2 in rows:
                o["delta"] = 0.5
            elif 4 in rows:
                o["delta"] = dp + 0.1 if dp + 0.1 < 0.9 * p["delta_max"] else dp - 0.1
            if 3 in rows:
                o["Fx"] = p["Fd_max"] + 20000.0
            elif 5 in rows:
                o["Fx"] = Fp + 5000.0 if Fp + 5000.0 < p["Fd_max"] else Fp - 5000.0
            if 6 in rows:
                o["gear"] = 0
            out = o
            report(k, msg["t"], rows=sorted(rows))
    k += 1
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()
