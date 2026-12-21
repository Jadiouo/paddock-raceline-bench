"""V2-P7 (differential), V2-P8 (gear-command legality truth table) -- SDD_v2 T.4.

References: [SD] T.1.7 properties (i)-(iv) and the yaw-moment identity; [OR] oracle.diff_split / ref_wheel_state and a
< 30 line table function for T.1.8 rows 6-9 written in this file; steady-state oracle for V2-P7(g).
Tolerances: TOL-ALG (A), TOL-T2B (B).  Numerical thresholds quoted by the SDD text but not registered in T.9.1 are
named module constants (V2-G3 allows no float literals in comparisons).
"""
import itertools
import math
import os

import numpy as np
import pytest

from ruler_v2 import inputs, loop, params as prm, score, track as trk, vehicle as veh
from ruler_v2.tests import oracle, phys_common as pc, tolerances

V_EPS_LOCK = 10.0              # V2-P7(c): |dv| >= 10 v_eps
F_R_EXAMPLE = 9000.0           # V2-P7(f1) worked example
F_R_MAX, L_MAX = 14000.0, 8000.0   # V2-P7(f2) sampling box
MIN_CLIPPED = 50               # V2-P7(a): states whose rear drive force is tyre-limited / not limited
AT_LOOP = 100                  # V2-P8 loop part: control step at which the multi-violation is committed
N_RANDOM_DIFF = 2000           # V2-P7(f2)


def _state(vx, vy, r, delta, Fx, a=(0.0, 0.0), k=4, ks=None, tau=0):
    ks = k if ks is None else ks
    return (np.array([0.0, 0.0, 0.0, vx, vy, r]), (delta, Fx), (a[0], a[1], k, ks, tau))


# ---------------------------------------------------------------------------------------------- V2-P7
def test_V2_P7_a_open_differential(p, loops):
    """V2-P7(a): F_pre = k_pwr = 0: F_RL = F_RR = min(F_r/2, l_RL, l_RR) -- the weak wheel limits the whole axle
    (tyre limits l_w and F_r from the oracle, 500 random driving states)."""
    loops(1)
    ov = {"F_pre": 0.0, "k_pwr": 0.0}
    pO, PO = pc.make_params(ov)
    oO = pc.make_oracle_params(ov)
    rng = np.random.default_rng(81)
    err = 0.0
    n_clip = n_free = 0
    for _ in range(500):
        s = _state(rng.uniform(5.0, 80.0), rng.uniform(-3.0, 3.0), rng.uniform(-0.8, 0.8), rng.uniform(-0.3, 0.3),
                   rng.uniform(1.0, pO["Fd_max"]), (rng.uniform(-14.0, 10.0), rng.uniform(-16.0, 16.0)),
                   k=int(rng.integers(1, len(pO["gears"]) + 1)))
        ws = veh.wheel_state(*s, PO)
        e = oracle.ref_wheel_state(*s, oO)
        exp = min(e["F_r"] / 2.0, e["lim"][2], e["lim"][3])
        n_clip += int(e["F_r"] / 2.0 > min(e["lim"][2], e["lim"][3]))
        n_free += int(e["F_r"] / 2.0 <= min(e["lim"][2], e["lim"][3]))
        err = max(err, abs(ws["Fdrv_pre"][2] - exp) / (1.0 + e["F_r"]), abs(ws["Fdrv_pre"][3] - exp) / (1.0 + e["F_r"]),
                  abs(ws["Fx"][2] - exp) / (1.0 + e["F_r"]), abs(ws["Fx"][3] - exp) / (1.0 + e["F_r"]),
                  abs(ws["F_r"] - e["F_r"]) / (1.0 + e["F_r"]))
    assert n_clip >= MIN_CLIPPED and n_free >= MIN_CLIPPED          # clipped and unclipped states are both exercised
    assert err < tolerances.TOL_ALG


R_GRID = (-0.6, -0.3, -0.1, 0.0, 0.1, 0.3, 0.6)
FX_GRID = (500.0, 2000.0, 6000.0)


def test_V2_P7_b_bias_formula(p, P, oP, loops):
    """V2-P7(b): default LSD, r x Fx grid, driving force inside the tyre limits: F_RL - F_RR = 2 lambda tanh(r t_r / v_eps),
    F_RL + F_RR = F_r; slow wheel gets more; antisymmetric; zero at r = 0; monotone in |r|."""
    loops(len(FX_GRID))
    for Fx in FX_GRID:
        diffs = []
        for r in R_GRID:
            s = _state(40.0, p["lr"] * r, r, 0.0, Fx, k=4)
            ws = veh.wheel_state(*s, P)
            e = oracle.ref_wheel_state(*s, oP)
            lam = min(p["F_pre"] + p["k_pwr"] * Fx, Fx / 2.0)
            d_exp = 2.0 * lam * math.tanh(r * p["t_r"] / p["v_eps"])
            F_RL, F_RR = ws["Fdrv_pre"][2], ws["Fdrv_pre"][3]
            diffs.append(F_RL - F_RR)
            assert max(F_RL, F_RR) <= min(e["lim"][2], e["lim"][3]) and e["F_r"] == Fx   # premise: unclipped, F_r = Fx
            assert abs((F_RL - F_RR) - d_exp) / Fx < tolerances.TOL_ALG
            assert abs(F_RL + F_RR - Fx) / Fx < tolerances.TOL_ALG
            if r > 0:
                assert F_RL > F_RR                    # left turn: the slow (inner, left) wheel takes more
            if r < 0:
                assert F_RL < F_RR
            if r == 0:
                assert F_RL == F_RR
        # antisymmetry r <-> -r and monotonicity of F_RL - F_RR in r (non-decreasing)
        assert all(abs(diffs[i] + diffs[len(diffs) - 1 - i]) / Fx < tolerances.TOL_ALG for i in range(len(diffs)))
        assert all(diffs[i + 1] >= diffs[i] for i in range(len(diffs) - 1))


def test_V2_P7_c_lock_limit(p, loops):
    """V2-P7(c): F_pre = 1e6, |dv| >= 10 v_eps: the slow wheel gets >= F_r (1 - 1e-8), the fast wheel <= 1e-8 F_r."""
    loops(1)
    pL, PL = pc.make_params({"F_pre": 1.0e6})
    Fx = 2000.0
    slow_dev, fast_dev = 0.0, 0.0
    for r in (3.0, -3.0, 4.0):
        assert abs(r) * pL["t_r"] >= V_EPS_LOCK * pL["v_eps"]
        ws = veh.wheel_state(*_state(40.0, pL["lr"] * r, r, 0.0, Fx, k=4), PL)
        slow, fast = (ws["Fdrv_pre"][2], ws["Fdrv_pre"][3]) if r > 0 else (ws["Fdrv_pre"][3], ws["Fdrv_pre"][2])
        slow_dev = max(slow_dev, abs(slow / Fx - 1.0))         # slow wheel >= F_r (1 - 1e-8) and (no negative fast wheel) <= F_r
        fast_dev = max(fast_dev, abs(fast / Fx))               # fast wheel <= 1e-8 F_r and >= 0 (no negative drive force)
    assert slow_dev <= tolerances.THR_LOCK_RESID
    assert fast_dev <= tolerances.THR_LOCK_RESID


def test_V2_P7_d_yaw_moment_anchor(p, P, loops):
    """V2-P7(d): rear slip angles zero (vy = lr r), driving: Mz(LSD) - Mz(open) = -t_r Delta_lsd, Delta_lsd = lambda tanh(r t_r/v_eps)."""
    loops(1)
    pO, PO = pc.make_params({"F_pre": 0.0, "k_pwr": 0.0})
    err = 0.0
    n = 0
    mag = np.inf
    for r in (-0.5, -0.2, 0.2, 0.5):
        for Fx in (1000.0, 3000.0):
            for delta in (0.0, 0.05):
                for vx in (25.0, 45.0):
                    s = _state(vx, p["lr"] * r, r, delta, Fx, k=4)
                    mz_l = veh.wheel_state(*s, P)["Mz"]
                    ws_o = veh.wheel_state(*s, PO)
                    lam = min(p["F_pre"] + p["k_pwr"] * Fx, Fx / 2.0)
                    d_lsd = lam * math.tanh(r * p["t_r"] / p["v_eps"])
                    err = max(err, abs((mz_l - ws_o["Mz"]) - (-p["t_r"] * d_lsd)) / (p["t_r"] * Fx))
                    mag = min(mag, abs(mz_l - ws_o["Mz"]))
                    n += 1
    assert n == 32
    assert mag > 0                                         # the LSD does change the yaw moment (not vacuous)
    assert err < tolerances.TOL_ALG


def test_V2_P7_e_gating(p, P, loops):
    """V2-P7(e): braking: F_RL = F_RR = (1 - beta) Fx_cmd / 2 (LSD inactive); shift in progress: F_RL = F_RR = 0."""
    loops(1)
    err = 0.0
    zero = 0.0
    for r in (-0.6, 0.3, 0.6):
        for Fx in (-3000.0, -1000.0):
            ws = veh.wheel_state(*_state(40.0, p["lr"] * r, r, 0.0, Fx, k=4), P)
            exp = (1.0 - p["beta_brake"]) * Fx / 2.0
            err = max(err, abs(ws["Fdrv_pre"][2] - exp) / abs(Fx), abs(ws["Fdrv_pre"][3] - exp) / abs(Fx),
                      abs(ws["Fx"][2] - exp) / abs(Fx), abs(ws["Fx"][3] - exp) / abs(Fx))
        for tau in (1, 37):
            ws = veh.wheel_state(*_state(40.0, p["lr"] * r, r, 0.0, 3000.0, k=4, ks=5, tau=tau), P)
            zero = max(zero, abs(ws["Fdrv_pre"][2]), abs(ws["Fdrv_pre"][3]), abs(ws["F_r"]))
    assert err < tolerances.TOL_ALG
    assert zero == 0


def test_V2_P7_f_clipping_and_redistribution(p, P, oP, loops):
    """V2-P7(f): (f1) worked examples through vehicle.diff_split; (f2) 2000 random (F_r, dv, l_RL, l_RR, F_pre, k_pwr):
    0 <= F_w <= l_w, sum <= F_r, equals the oracle, LSD total >= open total, |F_RL - F_RR| <= 2 lambda;
    (f3) vehicle level with a lifted inner rear wheel: Fdrv_pre equals diff_split of the wheel_state limits."""
    loops(1)
    # (f1)
    pa, Pa = pc.make_params({"F_pre": 2550.0, "k_pwr": 0.0})
    dv_big = V_EPS_LOCK * pa["v_eps"] + 1.0                   # dv >= 10 v_eps => tanh saturated; RL is the slow wheel (dv >= 0)
    l_slow, l_fast, l_weak = 3000.0, 8000.0, 2000.0
    F_RL, F_RR = veh.diff_split(F_R_EXAMPLE, dv_big, l_slow, l_fast, Pa)
    assert abs(F_RL + F_RR - F_R_EXAMPLE) / F_R_EXAMPLE < tolerances.THR_LOCK_RESID      # total drive force 9000 (nothing lost)
    assert abs(F_RL - l_slow) / F_R_EXAMPLE < tolerances.THR_LOCK_RESID
    assert abs(F_RR - (F_R_EXAMPLE - l_slow)) / F_R_EXAMPLE < tolerances.THR_LOCK_RESID    # fast wheel takes over the clipped 6000
    po, Po = pc.make_params({"F_pre": 0.0, "k_pwr": 0.0})
    assert veh.diff_split(F_R_EXAMPLE, dv_big, l_slow, l_fast, Po) == (l_slow, l_slow)    # open: 6000 in total
    assert veh.diff_split(F_R_EXAMPLE, dv_big, l_slow, l_weak, Po) == (l_weak, l_weak)     # l_s = 3000, l_f = 2000
    # (f2)
    rng = np.random.default_rng(82)
    e_or = e_open = e_bound = 0.0
    e_sum = viol_range = viol_sum = viol_total = 0.0
    Pr = P.copy()
    oD = dict(oP)
    for _ in range(N_RANDOM_DIFF):
        F_r = rng.uniform(0.0, F_R_MAX)
        dv = rng.uniform(-3.0, 3.0)
        lRL, lRR = rng.uniform(0.0, L_MAX, 2)
        F_pre = rng.uniform(0.0, 3000.0)
        k_pwr = rng.uniform(0.0, 0.5)
        Pr[prm.P_FPRE], Pr[prm.P_KPWR] = F_pre, k_pwr
        oD["F_pre"], oD["k_pwr"] = F_pre, k_pwr
        a, b = veh.diff_split(F_r, dv, lRL, lRR, Pr)
        ao, bo = oracle.diff_split(F_r, dv, lRL, lRR, oD)
        e_or = max(e_or, abs(a - ao) / (1.0 + F_r), abs(b - bo) / (1.0 + F_r))
        viol_range = max(viol_range, -a, -b, a - lRL, b - lRR)
        viol_sum = max(viol_sum, a + b - F_r)
        open_total = 2.0 * min(F_r / 2.0, lRL, lRR)
        viol_total = max(viol_total, open_total - (a + b))
        lam = min(F_pre + k_pwr * F_r, F_r / 2.0)
        e_bound = max(e_bound, abs(a - b) - 2.0 * lam)
    assert e_or < tolerances.TOL_ALG
    assert viol_range / L_MAX < tolerances.TOL_ALG                         # 0 <= F_w <= l_w
    assert viol_sum / F_R_MAX < tolerances.TOL_ALG                         # F_RL + F_RR <= F_r
    assert viol_total / F_R_MAX < tolerances.TOL_ALG                       # LSD total >= open-differential total
    assert e_bound / F_R_MAX < tolerances.TOL_ALG                          # |F_RL - F_RR| <= 2 lambda
    # (f3) vehicle level: strong left turn, rear inner (RL) wheel lifted -> l_RL = 0 < F_r / 2
    err = 0.0
    n = 0
    for PP, ppx in ((P, p), (Po, po)):
        for a_y in (30.0, -30.0):
            s = _state(40.0, 0.0, 0.4 * np.sign(a_y), 0.0, 6000.0, (0.0, a_y), k=4)
            ws = veh.wheel_state(*s, PP)
            F_exp = veh.diff_split(ws["F_r"], s[0][5] * ppx["t_r"], ws["lim"][2], ws["lim"][3], PP)
            assert min(ws["lim"][2], ws["lim"][3]) < ws["F_r"] / 2.0       # the premise: an inner wheel is limiting
            err = max(err, abs(ws["Fdrv_pre"][2] - F_exp[0]) / ws["F_r"], abs(ws["Fdrv_pre"][3] - F_exp[1]) / ws["F_r"])
            n += 1
    assert n == 4
    assert err < tolerances.TOL_ALG


def test_V2_P7_g_system_level_steady_circle(p, P, oP, loops):
    """V2-P7(g): V2-T2b working point (v, delta) = (20, 0.02), rho_mid: LSD steady-state yaw rate vs the oracle steady
    solution (TOL-T2B) and r_LSD < r_open (driving makes the car more understeering)."""
    loops(1)
    k = pc.k_T2(p)
    results = {}
    for name, ov in (("lsd", {}), ("open", {"F_pre": 0.0, "k_pwr": 0.0})):
        pp, PP = pc.make_params(ov)
        oo = pc.make_oracle_params(ov)
        hist = pc.pi_circle_run(pp, PP, 0.02, 20.0, 40.0, k)
        last = hist[-250:]
        assert float(np.ptp(last[:, 6])) < tolerances.THR_STEADY_PTP_R and float(np.ptp(last[:, 5])) < tolerances.THR_STEADY_PTP_VY
        ref = pc.steady_vx_oracle(oo, 20.0, 0.02, k)
        assert ref["resid"] < tolerances.THR_ROOT_RESID
        assert np.sign(ref["vy"]) == np.sign(last[-1, 5])                 # same branch as the simulation
        results[name] = (float(last[-1, 6]), ref["r"])
        assert abs(results[name][0] - ref["r"]) / ref["r"] < tolerances.TOL_T2B
    print(f"V2-P7(g) r_LSD sim={results['lsd'][0]:.9f} oracle={results['lsd'][1]:.9f} | "
          f"r_open sim={results['open'][0]:.9f} oracle={results['open'][1]:.9f}")
    assert results["lsd"][0] < results["open"][0]
    assert results["lsd"][1] < results["open"][1]                          # also in the oracle: the ordering is physics


# ---------------------------------------------------------------------------------------------- V2-P8
def _ref_reason(gear, k, ks, tau, vx, p):
    """[OR] T.1.8 rows 6-9 (delta, Fx legal)."""
    N = len(p["gears"])
    if gear < 1 or gear > N:
        return "input_gear_range"
    if tau > 0:
        return None if gear == ks else "input_gear_in_shift"
    if abs(gear - k) >= 2:
        return "input_gear_skip"
    if gear < k and p["gears"][gear - 1] * p["i_f"] * max(vx, 0.0) / p["R_w"] > p["omega_max"]:
        return "input_gear_overrev"
    return None


def _ref_apply(gear, k, ks, tau, n_s):
    """[OR] state after an accepted command: (k, k*, tau)."""
    if tau == 0 and gear != k:
        return (k, gear, n_s)
    return (k, ks, tau)


def _speeds(p, k):
    g, N = p["gears"], len(p["gears"])
    v = lambda gg, x: x * p["omega_max"] * p["R_w"] / (gg * p["i_f"])
    out = [0.0, 0.5 * v(g[k - 1], 0.9), v(g[k - 1], 0.9), v(g[k - 1], 0.99)]
    if k >= 2:
        out += [v(g[k - 2], 1.01), v(g[k - 2], 1.0 - tolerances.THR_OMEGA_EPS), v(g[k - 2], 1.0 + tolerances.THR_OMEGA_EPS)]   # rejected over-rev / boundary
    return out


# T.1.8 row -> a minimal state that violates exactly that row (and as little else as possible)
def _base(p):
    return dict(delta=0.0, Fx=1000.0, gear=3, d_prev=0.0, F_prev=1000.0, k=3, ks=3, tau=0, vx=30.0)


def _violated(st, p):
    """test-local predicates of the 9 rows; returns the set of rows that hold for the state (the numeric rows are
    evaluated also when row 1 holds: +-inf violates both 'not finite' and the range / rate rows in the abstract)."""
    N = len(p["gears"])
    out = set()
    g = st["gear"]
    g_int = isinstance(g, int) and not isinstance(g, bool)
    if not (math.isfinite(st["delta"]) and math.isfinite(st["Fx"]) and g_int):
        out.add(1)
    if abs(st["delta"]) > p["delta_max"] + tolerances.THR_INPUT_TOL:
        out.add(2)
    if st["Fx"] > p["Fd_max"] + tolerances.THR_INPUT_TOL or st["Fx"] < -p["Fb_max"] - tolerances.THR_INPUT_TOL:
        out.add(3)
    if abs(st["delta"] - st["d_prev"]) > p["delta_dot_max"] * pc.DT + tolerances.THR_INPUT_TOL:
        out.add(4)
    if abs(st["Fx"] - st["F_prev"]) > p["Fx_dot_max"] * pc.DT + tolerances.THR_INPUT_TOL:
        out.add(5)
    if g_int:
        if g < 1 or g > N:
            out.add(6)
        if st["tau"] > 0 and g != st["ks"]:
            out.add(7)
        if st["tau"] == 0 and abs(g - st["k"]) >= 2:
            out.add(8)
        if st["tau"] == 0 and 1 <= g < st["k"] and \
                p["gears"][g - 1] * p["i_f"] * max(st["vx"], 0.0) / p["R_w"] > p["omega_max"]:
            out.add(9)
    return out


def _make_violation(rows, p):
    """a state violating every row in `rows` (None when the combination is logically impossible)."""
    st = _base(p)
    rows = set(rows)
    if {7, 8} <= rows or {7, 9} <= rows or {6, 9} <= rows:
        return None
    if 2 in rows or (1 in rows and 2 in rows):
        st["delta"] = 0.5
        st["d_prev"] = 0.5
    if 3 in rows:
        st["Fx"] = 40000.0
        st["F_prev"] = 40000.0
    if 4 in rows:
        st["delta"] = st["delta"] if 2 in rows else 0.1
        st["d_prev"] = 0.0
    if 5 in rows:
        st["Fx"] = st["Fx"] if 3 in rows else 5000.0
        st["F_prev"] = 0.0
    if 6 in rows:
        st["gear"] = 0
    if 7 in rows:
        st["tau"], st["ks"] = 17, 4
        if 6 not in rows:
            st["gear"] = 3
    if 8 in rows:
        if 6 not in rows:
            st["gear"] = 1 if 9 in rows else 5
    if 9 in rows:
        st["gear"] = 1 if 8 in rows else 2
        st["vx"] = 45.0
    if 1 in rows:
        if rows & {2, 4}:
            st["delta"] = float("inf")
        elif rows & {3, 5}:
            st["Fx"] = float("inf")
        else:
            st["delta"] = float("nan")
    return st


def shifts_all(k, N, n_s):
    """(tau_s, k*) in {(0, k), (integer ms, k+1), (integer ms, k-1)} (SDD V2-P8)"""
    return [(0, k)] + [(17, k + 1)] * (k < N) + [(17, k - 1)] * (k > 1) + [(n_s, k + 1)] * (k < N)


def test_V2_P8_gear_command_legality(p, P, loops, repo_root, tmp_path):
    """V2-P8: exhaustive truth table of inputs.check / inputs.apply_gear_cmd vs the [OR] table; boundaries at
    omega_max (1 +- 1e-6); repeated target gear does not restart the timer; multi-violation precedence."""
    N = len(p["gears"])
    n_s = int(round(p["t_shift"] / pc.H))
    n_cases = 0
    mism = []
    for k in range(1, N + 1):
        shifts = shifts_all(k, N, n_s)
        for gear in range(-1, N + 3):
            for tau, ks in shifts:
                for vx in _speeds(p, k):
                    aux = (0.0, 0.0, k, ks, tau)
                    got = inputs.check((0.0, 0.0, gear), (0.0, 0.0, None), aux, P, vx=vx)
                    exp = _ref_reason(gear, k, ks, tau, vx, p)
                    n_cases += 1
                    if got != exp:
                        mism.append((k, gear, tau, ks, vx, got, exp))
                    if exp is None:
                        a2 = inputs.apply_gear_cmd(aux, gear, vx, P)
                        if tuple(a2[2:]) != _ref_apply(gear, k, ks, tau, n_s):
                            mism.append(("apply", k, gear, tau, ks, a2[2:]))
    assert n_cases > 0
    assert mism == []
    # boundaries: omega_new = omega_max (1 -+ 1e-6)
    for k in range(2, N + 1):
        g = p["gears"][k - 2]
        v_lo = p["omega_max"] * (1.0 - tolerances.THR_OMEGA_EPS) * p["R_w"] / (g * p["i_f"])
        v_hi = p["omega_max"] * (1.0 + tolerances.THR_OMEGA_EPS) * p["R_w"] / (g * p["i_f"])
        assert inputs.check((0.0, 0.0, k - 1), (0.0, 0.0, None), (0.0, 0.0, k, k, 0), P, vx=v_lo) is None
        assert inputs.check((0.0, 0.0, k - 1), (0.0, 0.0, None), (0.0, 0.0, k, k, 0), P, vx=v_hi) == "input_gear_overrev"
    # repeating the target gear: accepted, timer NOT restarted; gear == k with tau = 0: nothing happens
    a = inputs.apply_gear_cmd((0.0, 0.0, 2, 3, 17), 3, 30.0, P)
    assert a[2:] == (2, 3, 17)
    assert inputs.apply_gear_cmd((0.0, 0.0, 3, 3, 0), 3, 30.0, P)[2:] == (3, 3, 0)
    # a non-integer gear is malformed
    for bad in (2.0, True, "2", None, float("nan"), [2]):
        assert inputs.check((0.0, 0.0, bad), (0.0, 0.0, None), (0.0, 0.0, 2, 2, 0), P, vx=10.0) == "malformed_output"
    # multi-violation precedence: every pair (a < b) of the 9 rows and 12 triples
    rows = list(range(1, 10))
    pairs = list(itertools.combinations(rows, 2))
    triples = [(1, 2, 3), (1, 4, 5), (2, 3, 4), (2, 4, 5), (3, 4, 5), (1, 6, 8), (4, 5, 6), (2, 6, 8), (3, 5, 6),
               (5, 6, 8), (4, 8, 9), (2, 8, 9)]
    assert len(triples) == 12 and all(set(t) <= set(rows) for t in triples)
    n_feasible = 0
    wrong = []
    names = ["malformed_output", "input_delta_range", "input_fx_range", "input_delta_rate", "input_fx_rate",
             "input_gear_range", "input_gear_in_shift", "input_gear_skip", "input_gear_overrev"]
    excluded = []
    for combo in pairs + triples:
        st = _make_violation(combo, p)
        if st is None:
            excluded.append(combo)
            continue
        got_set = _violated(st, p)
        if not set(combo) <= got_set:
            wrong.append(("construction", combo, st, got_set))
            continue
        n_feasible += 1
        aux = (0.0, 0.0, st["k"], st["ks"], st["tau"])
        got = inputs.check((st["delta"], st["Fx"], st["gear"]), (st["d_prev"], st["F_prev"], None), aux, P, vx=st["vx"])
        exp = names[min(got_set) - 1]
        if got != exp:
            wrong.append((combo, got, exp))
    assert wrong == []
    # r6: the ONLY combinations left out are the three the SDD lists, and they really cannot hold together: no (gear, k, k*, tau, vx)
    # of the enumeration satisfies both rows (row 7 needs tau > 0, rows 8 / 9 need tau == 0; row 9 is undefined for gear < 1)
    assert excluded == [(6, 9), (7, 8), (7, 9)]
    for combo in excluded:
        for k in range(1, N + 1):
            for gear in range(-1, N + 3):
                for tau, ks in shifts_all(k, N, n_s):
                    for vx in _speeds(p, k):
                        st = dict(_base(p), gear=gear, k=k, ks=ks, tau=tau, vx=vx)
                        assert not set(combo) <= _violated(st, p), (combo, st)
    assert n_feasible == 33 + 12                       # 36 pairs minus the 3 logically impossible ones, plus 12 triples (all 45 enumerated)
    # loop level: the controller commits several violated rows at once at control step AT; the reported reason is the earliest row
    # and the violation time is the step that carried it
    track = trk.load_track("suzuka")
    script = repo_root / "ruler_v2" / "tests" / "controllers" / "t5_faulty.py"
    for combo in ((2, 3), (2, 4), (3, 5), (4, 5), (5, 6), (6, 8)):
        res = loop.run_closed_loop(score.policy_cmd(script, "suzuka", ("--mode", "multi", "--rows", ",".join(map(str, combo)), "--at", AT_LOOP)),
                                   track, prm.load_params(), None, stderr_path=os.devnull)
        assert res["valid"] is False
        assert res["reason"] == names[min(combo) - 1]
        assert round(res["t_violation"] * 1000) == AT_LOOP * 20
