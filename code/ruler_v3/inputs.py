"""Control-input checks (reject) and the command side of the shift state machine (SDD_v2 s4.3.2, s4.2.5, T.1.8).

Principle (T.1.8): an input violation that is decidable from what the controller sees at command time
(observation + contract constants) is REJECTED (run invalid, never corrected); consequences of the
physical state afterwards are CLIPPED inside the model (vehicle.py).  The two are never mixed.
"""
import math
import numbers

import numpy as np

from .params import (P_DMAX, P_DDMAX, P_FDMAX, P_FBMAX, P_FXDMAX, P_GEARS, P_IF, P_RW, P_WMAX,
                     P_NGEARS, P_TSHIFT, DT_CTRL, H_STEP)

TOL = 1e-9   # float tolerance for range / rate comparisons only (T.1.8)

REASON_ORDER = ("malformed_output", "input_delta_range", "input_fx_range", "input_delta_rate",
                "input_fx_rate", "input_gear_range", "input_gear_in_shift", "input_gear_skip",
                "input_gear_overrev")


def _real(v):
    """float(v) for a finite real that is not bool/str/None/list; None otherwise."""
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, numbers.Real):
        return None
    try:
        f = float(v)
    except (OverflowError, ValueError, TypeError):
        return None
    return f if math.isfinite(f) else None


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_))


def check(u3, u3_prev, aux, P, vx=None):
    """T.1.8 checks in the table's order; first hit is the reason code, None if the command is legal.

    u3 = (delta, Fx, gear); u3_prev = (delta_prev, Fx_prev, ...) (only the first two are used: the gear
    reference is the engaged state k, k*, tau_s in aux); aux = (a_x, a_y, k, k*, tau_s).
    `vx` (observed forward speed) is needed by check 9 (down-shift over-rev); T.1.10 lists the signature
    without it although T.1.8 row 9 uses v+ -- an extra optional argument is allowed ("may add, never omit").
    It is a TypeError, not a silent default, to omit it when check 9 is reachable (see report/p1_issues.md)."""
    if len(u3) != 3:
        return "malformed_output"
    delta, Fx, gear = u3
    d = _real(delta)
    f = _real(Fx)
    if d is None or f is None or not _is_int(gear):
        return "malformed_output"
    if abs(d) > P[P_DMAX] + TOL:
        return "input_delta_range"
    if f > P[P_FDMAX] + TOL or f < -P[P_FBMAX] - TOL:
        return "input_fx_range"
    if abs(d - u3_prev[0]) > P[P_DDMAX] * DT_CTRL + TOL:
        return "input_delta_rate"
    if abs(f - u3_prev[1]) > P[P_FXDMAX] * DT_CTRL + TOL:
        return "input_fx_rate"
    k, ks, tau = int(aux[2]), int(aux[3]), int(aux[4])
    gear = int(gear)
    if gear < 1 or gear > int(P[P_NGEARS]):
        return "input_gear_range"
    if tau > 0:
        if gear != ks:
            return "input_gear_in_shift"
        return None
    if abs(gear - k) >= 2:
        return "input_gear_skip"
    if gear < k:
        if vx is None:
            raise TypeError("inputs.check: vx is required to evaluate input_gear_overrev (T.1.8 row 9)")
        vp = vx if vx > 0.0 else 0.0
        if P[P_GEARS + gear - 1] * P[P_IF] * vp / P[P_RW] > P[P_WMAX]:
            return "input_gear_overrev"
    return None


def apply_gear_cmd(aux, gear_cmd, vx, P):
    """T.1.6 item 1 / SDD §4.2.5: shift state machine, command side.  Call only after check() passed.
    gear_cmd != k and tau_s = 0 -> k* := gear_cmd, tau_s := t_shift/h ; otherwise nothing (no restart).
    `vx` is accepted for interface symmetry (the over-rev rule is a reject in check())."""
    ax, ay, k, ks, tau = aux
    k, ks, tau = int(k), int(ks), int(tau)
    if tau == 0 and int(gear_cmd) != k:
        ks = int(gear_cmd)
        tau = int(round(P[P_TSHIFT] / H_STEP))
    return (ax, ay, k, ks, tau)
