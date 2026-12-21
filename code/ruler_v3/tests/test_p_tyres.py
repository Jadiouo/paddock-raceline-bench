"""V2-P10, V2-P12, V2-P13, V2-P14 (SDD_v2 T.4): per-wheel tyres, force/moment balance, sign conventions, low speed.

References: [SD] identities written out in each test, [OR] ruler_v3.tests.oracle.ref_wheel_state, [TB] Gillespie body-frame
equations of motion.  Tolerance: TOL-ALG (class A).  SDD-quoted thresholds that are not registered in T.9.1 are named
constants (V2-G3).
"""
import math

import numpy as np
import pytest

from ruler_v3 import vehicle as veh
from ruler_v3.tests import oracle, phys_common as pc, tolerances

N_PK = 3                       # V2-P10(a): |alpha| >= 3 alpha_pk
V_ROLL = pc.V_ROLL


def _ws(p_, P_, x, u, aux):
    return veh.wheel_state(x, u, aux, P_)


def _st(vx, vy, r, delta, Fx, a=(0.0, 0.0), k=4):
    return np.array([0.0, 0.0, 0.0, vx, vy, r]), (delta, Fx), (a[0], a[1], k, k, 0)


# ---------------------------------------------------------------------------------------------- V2-P10
def test_V2_P10_a_per_wheel_mu(p, P, loops):
    """V2-P10(a): |alpha| >= 3 alpha_pk, Fx = 0: Fy_w / lim_w = shape(alpha_w), lim_w = mu_w(Fz_w) Fz_w with Fz0_w = Fz0/2."""
    loops(1)
    pk_f = pc.alpha_peak(p["B_f"], p["C_f"], p["E_f"])
    pk_r = pc.alpha_peak(p["B_r"], p["C_r"], p["E_r"])
    rng = np.random.default_rng(101)
    err = err_lim = 0.0
    n = 0
    for _ in range(300):
        vx = rng.uniform(12.0, 60.0)
        sgn = rng.choice([-1.0, 1.0])
        vy = sgn * vx * math.tan(rng.uniform(0.6, 1.2))
        r = rng.uniform(-0.1, 0.1)
        s = _st(vx, vy, r, rng.uniform(-0.05, 0.05), 0.0, (rng.uniform(-6.0, 3.0), rng.uniform(-12.0, 12.0)))
        ws = veh.wheel_state(*s, P)
        for i in range(4):
            pk = pk_f if i < 2 else pk_r
            if abs(ws["alpha"][i]) < N_PK * pk:
                continue
            B, C, E = (p["B_f"], p["C_f"], p["E_f"]) if i < 2 else (p["B_r"], p["C_r"], p["E_r"])
            mu0 = p["mu0_f"] if i < 2 else p["mu0_r"]
            lim = float(pc.mu_w(p, mu0, ws["Fz"][i])) * ws["Fz"][i]
            err_lim = max(err_lim, abs(ws["lim"][i] - lim) / (1.0 + lim))
            err = max(err, abs(ws["Fy"][i] / lim - float(pc.mf_shape(ws["alpha"][i], B, C, E))))
            n += 1
    assert n > 0                                   # the large-slip regime is really sampled (no vacuous pass)
    assert err_lim < tolerances.TOL_ALG
    assert err < tolerances.TOL_ALG


def test_V2_P10_b_friction_ellipse(p, P, oP, loops):
    """V2-P10(b): per-wheel q_w = Fx_w / lim_w in {0.3, 0.6, 0.9} (braking, the target wheel hits q exactly, the others differ):
    Fy_w / Fy0_w = sqrt(1 - q_w^2) with q_w from the oracle."""
    loops(1)
    rng = np.random.default_rng(102)
    err = 0.0
    err_target = 0.0
    for q_t in (0.3, 0.6, 0.9):
        for axle in (0, 2):                                    # target the front-left / rear-left wheel
            for _ in range(30):
                vx = rng.uniform(15.0, 60.0)
                a = (rng.uniform(-8.0, -2.0), rng.uniform(-8.0, 8.0))
                vy = rng.uniform(-2.0, 2.0)
                r = rng.uniform(-0.2, 0.2)
                e0 = oracle.ref_wheel_state(*_st(vx, vy, r, 0.02, -1.0, a), oP)
                share = p["beta_brake"] / 2.0 if axle == 0 else (1.0 - p["beta_brake"]) / 2.0
                Fx_cmd = -q_t * e0["lim"][axle] / share
                s = _st(vx, vy, r, 0.02, Fx_cmd, a)
                e = oracle.ref_wheel_state(*s, oP)
                ws = veh.wheel_state(*s, P)
                err_target = max(err_target, abs(abs(e["Fx"][axle] / e["lim"][axle]) - q_t))     # the target wheel really sits at q_t
                for i in range(4):
                    q = e["Fx"][i] / e["lim"][i]
                    B, C, E = (p["B_f"], p["C_f"], p["E_f"]) if i < 2 else (p["B_r"], p["C_r"], p["E_r"])
                    Fy0 = ws["lim"][i] * float(pc.mf_shape(ws["alpha"][i], B, C, E))
                    err = max(err, abs(ws["Fy"][i] - Fy0 * math.sqrt(1.0 - q * q)) / (1.0 + abs(Fy0)))
    assert err_target < tolerances.TOL_ALG                         # q_w in {0.3, 0.6, 0.9} is exercised exactly as the text says
    assert err < tolerances.TOL_ALG


def test_V2_P10_c_saturation(p, P, oP, loops):
    """V2-P10(c): Fx_cmd = -Fb_max (frac = 1): all four wheels Fx_w = -lim_w and Fy_w = 0 (friction ellipse at the edge)."""
    loops(1)
    err_fx = err_fy = err_fix = 0.0
    n = 0
    speeds = (10.0, 20.0, 40.0, 70.0, 85.0)
    for vx in speeds:
        a_x = -5.0
        for _ in range(200):                                                # self-consistent a_x of full braking (A7 one-step lag)
            a_x = veh.wheel_state(*_st(vx, 0.0, 0.0, 0.0, -p["Fb_max"], (a_x, 0.0)), P)["a_x"]
        s = _st(vx, 0.0, 0.0, 0.0, -p["Fb_max"], (a_x, 0.0))                # straight-line braking (v1's test, per wheel)
        ws = veh.wheel_state(*s, P)
        e = oracle.ref_wheel_state(*s, oP)
        err_fix = max(err_fix, abs(ws["a_x"] - a_x))
        err_fx = max(err_fx, float(np.max(np.abs(ws["Fx"] + e["lim"]) / (1.0 + e["lim"]))))
        err_fy = max(err_fy, float(np.max(np.abs(ws["Fy"]) / (1.0 + e["lim"]))))
        n += int(bool(np.all(ws["Fdrv_pre"] < -ws["lim"])))                # every wheel is really asked for more than it can give
    assert err_fix < tolerances.TOL_ALG                                     # the state is the converged one
    assert n == len(speeds)                                                 # premise: saturation happens on all four wheels
    assert err_fx < tolerances.TOL_ALG
    assert err_fy < tolerances.TOL_ALG


def test_V2_P10_d_load_sensitivity_identity(p, P, loops):
    """V2-P10(d): per axle sum_w mu_w Fz_w = mu0 [(1 - k_mu) F + k_mu (F^2/2 + 2 dF^2)/Fz0_w] (both mu_w >= 0) and, for
    dF > 0, strictly below the dF = 0 value (k_mu < 0)."""
    loops(1)
    rng = np.random.default_rng(104)
    err = 0.0
    n_strict = 0
    Fz0w = 0.5 * p["Fz0"]
    for _ in range(500):
        s = _st(rng.uniform(5.0, 80.0), 0.0, 0.0, 0.0, 0.0, (rng.uniform(-10.0, 8.0), rng.uniform(-12.0, 12.0)))
        ws = veh.wheel_state(*s, P)
        for (i0, mu0) in ((0, p["mu0_f"]), (2, p["mu0_r"])):
            Fz = ws["Fz"][i0:i0 + 2]
            F = float(np.sum(Fz))
            dF = float(abs(Fz[1] - Fz[0])) / 2.0
            assert bool(np.all(pc.mu_w(p, mu0, Fz) > 0))                     # premise: no mu >= 0 clamp active
            lim_sum = float(np.sum(ws["lim"][i0:i0 + 2]))
            formula = mu0 * ((1.0 - p["k_mu"]) * F + p["k_mu"] * (F * F / 2.0 + 2.0 * dF * dF) / Fz0w)
            base = mu0 * ((1.0 - p["k_mu"]) * F + p["k_mu"] * (F * F / 2.0) / Fz0w)
            err = max(err, abs(lim_sum - formula) / formula)
            if dF > 1.0:
                n_strict += int(lim_sum < base)
                assert lim_sum < base                                    # strictly smaller capacity with transfer
    assert n_strict > 0                                              # the strict inequality is really exercised
    assert err < tolerances.TOL_ALG


def test_V2_P10_e_slip_angle_kinematics(p, P, oP, loops):
    """V2-P10(e): vy = lr r gives alpha_RL = alpha_RR = 0 and alpha_FL - alpha_FR = atan2(L r, vx + t_f r/2) - atan2(L r, vx - t_f r/2);
    random states match the oracle."""
    loops(1)
    rng = np.random.default_rng(105)
    L = p["lf"] + p["lr"]
    e_rear = e_front = e_or = 0.0
    neg_ok = True
    for _ in range(500):
        vx = rng.uniform(3.0, 80.0)
        r = rng.uniform(-0.8, 0.8)
        d = rng.uniform(-0.3, 0.3)
        ws = veh.wheel_state(*_st(vx, p["lr"] * r, r, d, 0.0, (0.0, rng.uniform(-10.0, 10.0))), P)
        e_rear = max(e_rear, abs(ws["alpha"][2]), abs(ws["alpha"][3]))
        exp = math.atan2(L * r, vx + p["t_f"] / 2.0 * r) - math.atan2(L * r, vx - p["t_f"] / 2.0 * r)
        e_front = max(e_front, abs((ws["alpha"][0] - ws["alpha"][1]) - exp))
        if r > 0:
            neg_ok = neg_ok and (exp < 0 and ws["alpha"][0] - ws["alpha"][1] < 0)
        s = _st(vx, rng.uniform(-6.0, 6.0), r, d, rng.uniform(-3000.0, 3000.0), (rng.uniform(-5, 5), rng.uniform(-9, 9)))
        w2 = veh.wheel_state(*s, P)
        e2 = oracle.ref_wheel_state(*s, oP)
        e_or = max(e_or, float(np.max(np.abs(w2["alpha"] - e2["alpha"]))))
    assert e_rear <= tolerances.THR_ALPHA_ZERO
    assert e_front < tolerances.TOL_ALG
    assert neg_ok                                  # r > 0: alpha_FL - alpha_FR < 0
    assert e_or < tolerances.TOL_ALG


# ---------------------------------------------------------------------------------------------- V2-P12
def test_V2_P12_force_moment_balance(p, P, loops):
    """V2-P12: from the wheel forces in body axes (Fxb, Fyb) summed by the test: (a) m(vx_dot - vy r), (b) m(vy_dot + vx r),
    (c) Iz r_dot, (d) wheel_state a_x, a_y, Mz and derivs a_x, a_y; rest and pure-yaw anchors."""
    loops(1)
    xs, ys = pc.wheel_xy(p)
    err = dict(a=0.0, b=0.0, c=0.0, d_ax=0.0, d_ay=0.0, d_mz=0.0, d_derivs=0.0)
    for x, u, aux in pc.rand_box_states(2000, 121, p):
        ws = veh.wheel_state(x, u, aux, P)
        d, ax_o, ay_o = veh.derivs(x, u, aux, P)
        vx, vy, r = x[3], x[4], x[5]
        Fx_sum = float(np.sum(ws["Fxb"])) - pc.f_drag(p, vx) - pc.f_roll_eff(p, vx)
        Fy_sum = float(np.sum(ws["Fyb"]))
        Mz = float(np.sum(xs * ws["Fyb"] - ys * ws["Fxb"]))
        err["a"] = max(err["a"], abs(p["m"] * (d[3] - vy * r) - Fx_sum) / (1.0 + abs(Fx_sum)))
        err["b"] = max(err["b"], abs(p["m"] * (d[4] + vx * r) - Fy_sum) / (1.0 + abs(Fy_sum)))
        err["c"] = max(err["c"], abs(p["Iz"] * d[5] - Mz) / (1.0 + abs(Mz)))
        err["d_ax"] = max(err["d_ax"], abs(ws["a_x"] - Fx_sum / p["m"]) / (1.0 + abs(ws["a_x"])))
        err["d_ay"] = max(err["d_ay"], abs(ws["a_y"] - Fy_sum / p["m"]) / (1.0 + abs(ws["a_y"])))
        err["d_mz"] = max(err["d_mz"], abs(ws["Mz"] - Mz) / (1.0 + abs(Mz)))
        err["d_derivs"] = max(err["d_derivs"], abs(ax_o - ws["a_x"]) / (1.0 + abs(ws["a_x"])), abs(ay_o - ws["a_y"]) / (1.0 + abs(ws["a_y"])))
    assert all(v < tolerances.TOL_ALG for v in err.values()), err
    # rest anchor: no motion, no command -> all wheel forces and all derivatives vanish
    s0 = _st(0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0), k=1)
    w0 = veh.wheel_state(*s0, P)
    d0, ax0, ay0 = veh.derivs(*s0, P)
    assert float(np.max(np.abs(np.concatenate([w0["Fx"], w0["Fy"], w0["Fxb"], w0["Fyb"], d0, [ax0, ay0]])))) == 0
    # pure-yaw anchor: delta = 0, vy = lr r, symmetric loads, braking: rear Fy = 0, so Mz = lf * sum Fy_front exactly
    worst = 0.0
    for r in (-0.5, -0.2, 0.2, 0.5):
        for vx in (20.0, 50.0):
            ws = veh.wheel_state(*_st(vx, p["lr"] * r, r, 0.0, -4000.0, (0.0, 0.0)), P)
            worst = max(worst, abs(ws["Mz"] - p["lf"] * float(np.sum(ws["Fy"][:2]))) / (1.0 + abs(ws["Mz"])))
            assert abs(ws["Fy"][2]) + abs(ws["Fy"][3]) < tolerances.TOL_ALG
    assert worst < tolerances.TOL_ALG


# ---------------------------------------------------------------------------------------------- V2-P13
def test_V2_P13_a_turning_signs(p, P, loops):
    """V2-P13(a): straight at vx = 20, then delta = +0.02 for 1 s: r > 0, vy < 0, a_y > 0, Y increases, psi increases;
    delta = -0.02 mirrors."""
    loops(1)
    Fx = pc.f_drag(p, 20.0) + p["F_roll"]
    res = {}
    for sgn in (1.0, -1.0):
        x = np.array([0.0, 0.0, 0.0, 20.0, 0.0, 0.0])
        aux = (0.0, 0.0, 4, 4, 0)
        x, aux = pc.rk4_n(x, (0.0, Fx), aux, P, 1000)                       # 1 s straight
        assert abs(float(x[1])) == 0 and abs(float(x[5])) == 0                # a straight line stays a straight line
        Y0, psi0 = float(x[1]), float(x[2])
        x, aux = pc.rk4_n(x, (sgn * 0.02, Fx), aux, P, 1000)                 # 1 s of steering
        res[sgn] = (float(x[5]), float(x[4]), float(aux[1]), float(x[1]) - Y0, float(x[2]) - psi0)
    r, vy, ay, dY, dpsi = res[1.0]
    assert r > 0 and vy < 0 and ay > 0 and dY > 0 and dpsi > 0
    r_m, vy_m, ay_m, dY_m, dpsi_m = res[-1.0]
    assert r_m < 0 and vy_m > 0 and ay_m < 0 and dY_m < 0 and dpsi_m < 0
    assert abs(r + r_m) / abs(r) < tolerances.TOL_ALG and abs(ay + ay_m) / abs(ay) < tolerances.TOL_ALG


def test_V2_P13_b_slip_angle_signs(p, P, loops):
    """V2-P13(b): vy > 0 (car sliding left): rear alpha < 0, Fy_r < 0 (restoring); delta > 0, vy = r = 0: alpha_f > 0, Fy_f > 0, Mz > 0."""
    loops(1)
    ws = veh.wheel_state(*_st(25.0, 1.0, 0.0, 0.0, 0.0), P)
    assert ws["alpha"][2] < 0 and ws["alpha"][3] < 0 and ws["Fy"][2] < 0 and ws["Fy"][3] < 0
    ws = veh.wheel_state(*_st(25.0, 0.0, 0.0, 0.05, 0.0), P)
    assert ws["alpha"][0] > 0 and ws["alpha"][1] > 0 and ws["Fy"][0] > 0 and ws["Fy"][1] > 0
    assert ws["Mz"] > 0


def test_V2_P13_c_wheel_velocities(p, P, loops):
    """V2-P13(c): vx_w, vy_w equal the rigid-body velocity at (x_i, y_i) (cross product with z) to TOL-ALG; r > 0: vx_w[RR] > vx_w[RL]."""
    loops(1)
    xs, ys = pc.wheel_xy(p)
    err = 0.0
    ordering = True
    for x, u, aux in pc.rand_box_states(500, 131, p):
        ws = veh.wheel_state(x, u, aux, P)
        v = np.array([x[3], x[4], 0.0])
        for i in range(4):
            vel = v + np.cross(np.array([0.0, 0.0, x[5]]), np.array([xs[i], ys[i], 0.0]))       # v + omega x rho
            err = max(err, abs(ws["vx_w"][i] - vel[0]) / (1.0 + abs(vel[0])), abs(ws["vy_w"][i] - vel[1]) / (1.0 + abs(vel[1])))
        if x[5] > 0:
            ordering = ordering and bool(ws["vx_w"][3] > ws["vx_w"][2]) and bool(ws["vx_w"][1] > ws["vx_w"][0])
    assert err < tolerances.TOL_ALG
    assert ordering


def test_V2_P13_d_kinematic_equations(p, P, loops):
    """V2-P13(d): Xdot = vx cos psi - vy sin psi, Ydot = vx sin psi + vy cos psi, psidot = r; psi = pi/2, vx > 0: Ydot > 0, Xdot = 0."""
    loops(1)
    err = 0.0
    for x, u, aux in pc.rand_box_states(500, 141, p):
        d = veh.derivs(x, u, aux, P)[0]
        psi, vx, vy, r = x[2], x[3], x[4], x[5]
        err = max(err, abs(d[0] - (vx * math.cos(psi) - vy * math.sin(psi))) / (1.0 + abs(vx)),
                  abs(d[1] - (vx * math.sin(psi) + vy * math.cos(psi))) / (1.0 + abs(vx)), abs(d[2] - r))
    assert err < tolerances.TOL_ALG
    vx_up = 30.0
    x = np.array([0.0, 0.0, math.pi / 2.0, vx_up, 0.0, 0.0])
    d = veh.derivs(x, (0.0, 0.0), (0.0, 0.0, 4, 4, 0), P)[0]
    assert d[1] > 0
    assert abs(d[0]) / vx_up < tolerances.TOL_ALG


def test_V2_P13_e_no_wheel_speed_state(p, P, loops):
    """V2-P13(e) (A4): no wheel-speed / slip-ratio states: names `slip_ratio`, `omega_w` appear nowhere in the vehicle interface
    (wheel_state keys, module attributes, parameter names, simulator log columns, observation keys); wheel speeds appear only
    as the kinematic vx_w / vy_w."""
    loops(1)
    from ruler_v3 import params as prm, sim as simmod, track as trk
    banned = ("slip_ratio", "omega_w")
    ws = veh.wheel_state(*_st(30.0, 0.0, 0.0, 0.0, 0.0), P)
    names = list(ws.keys()) + [n for n in dir(veh)] + list(prm.PARAM_NAMES) + list(simmod.Simulator.LOG_COLS)
    sim = simmod.Simulator(trk.load_track("suzuka"), p)
    names += list(sim.obs().keys())
    assert not any(b in n.lower() for n in names for b in banned)
    assert "vx_w" in ws and "vy_w" in ws
    assert len(ws["vx_w"]) == 4 and len(ws["vy_w"]) == 4


# ---------------------------------------------------------------------------------------------- V2-P14
def test_V2_P14_a_standstill_and_rolling_resistance(p, P, loops):
    """V2-P14(a): x = 0, all inputs 0: derivs all 0 and 10 s of integration leaves the state unchanged (no creeping);
    vx = 0.25, Fx = 0: F_roll,eff = F_roll / 2."""
    loops(1)
    s0 = _st(0.0, 0.0, 0.0, 0.0, 0.0, (0.0, 0.0), k=1)
    d, ax, ay = veh.derivs(*s0, P)
    assert float(np.max(np.abs(np.append(d, [ax, ay])))) == 0
    x, aux = pc.rk4_n(s0[0], (0.0, 0.0), s0[2], P, 10000)
    assert float(np.max(np.abs(x))) == 0 and float(np.max(np.abs(aux[:2]))) == 0
    vx = 0.25
    ws = veh.wheel_state(*_st(vx, 0.0, 0.0, 0.0, 0.0, k=1), P)
    F_roll_eff = -p["m"] * ws["a_x"] - pc.f_drag(p, vx)                       # a_x m = -F_drag - F_roll,eff (no tyre force, vy = r = 0)
    assert abs(F_roll_eff - p["F_roll"] / 2.0) / p["F_roll"] < tolerances.TOL_ALG


def test_V2_P14_b_launch(p, P, oP, loops):
    """V2-P14(b): vx = 0, Fx_cmd > 0, gear 1: vx_dot > 0 and F_eng = eta T_e(omega_idle) g_1 i_f / R_w."""
    loops(1)
    s = _st(0.0, 0.0, 0.0, 0.0, 5000.0, (0.0, 0.0), k=1)
    ws = veh.wheel_state(*s, P)
    d = veh.derivs(*s, P)[0]
    assert d[3] > 0
    tc = np.array(p["torque_curve"])
    exp = p["eta"] * float(np.interp(p["omega_idle"], tc[:, 0], tc[:, 1])) * p["gears"][0] * p["i_f"] / p["R_w"]
    assert abs(ws["F_eng"] - exp) / exp < tolerances.TOL_ALG
    assert ws["F_r"] > 0


def test_V2_P14_c_no_reverse_creep(p, P, loops):
    """V2-P14(c): vx = -0.5 (artificially set), one integration step: vx >= 0."""
    loops(1)
    x, aux = veh.rk4_step(np.array([0.0, 0.0, 0.0, -0.5, 0.0, 0.0]), (0.0, 0.0), (0.0, 0.0, 1, 1, 0), P, pc.H)
    assert x[3] >= 0
    x2, _ = veh.rk4_step(np.array([0.0, 0.0, 0.0, -0.5, 0.0, 0.0]), (0.0, 3000.0), (0.0, 0.0, 1, 1, 0), P, pc.H)
    assert x2[3] >= 0


def test_V2_P14_d_low_speed_slip(p, P, oP, loops):
    """V2-P14(d): vx in {0, 0.1, 0.5, 1, 4.9}, r != 0, delta != 0: all wheel forces finite, alpha uses max(vx_i, 1.0) and equals the oracle."""
    loops(1)
    err = 0.0
    finite = True
    for vx in (0.0, 0.1, 0.5, 1.0, 4.9):
        for r in (-0.6, 0.4):
            for d in (-0.2, 0.15):
                s = _st(vx, 0.3, r, d, 1500.0, (0.0, 0.0), k=1)
                ws = veh.wheel_state(*s, P)
                e = oracle.ref_wheel_state(*s, oP)
                for key in ("Fz", "Fx", "Fy", "Fxb", "Fyb", "alpha", "lim"):
                    finite = finite and bool(np.all(np.isfinite(ws[key])))
                err = max(err, float(np.max(np.abs(ws["alpha"] - e["alpha"]))))
                # the denominator floor is explicit in the SDD: reproduce alpha with max(vx_i, 1.0) from the wheel velocities
                xs, ys = pc.wheel_xy(p)
                alpha = np.array([(d if i < 2 else 0.0) - math.atan2(s[0][4] + xs[i] * r, max(vx - ys[i] * r, 1.0)) for i in range(4)])
                err = max(err, float(np.max(np.abs(ws["alpha"] - alpha))))
    assert finite
    assert err < tolerances.TOL_ALG


def test_V2_P14_e_stop_from_3_mps(p, P, loops):
    """V2-P14(e): maximum braking from 3 m/s: vx non-increasing, stops at 0 and stays there, never negative, no NaN."""
    loops(1)
    x = np.array([0.0, 0.0, 0.0, 3.0, 0.0, 0.0])
    aux = (0.0, 0.0, 1, 1, 0)
    vs = [3.0]
    for _ in range(3000):
        x, aux = veh.rk4_step(x, (0.0, -p["Fb_max"]), aux, P, pc.H)
        vs.append(float(x[3]))
    vs = np.array(vs)
    assert bool(np.all(np.isfinite(vs))) and bool(np.all(np.isfinite(x)))
    assert bool(np.all(np.diff(vs) <= 0))
    assert float(np.min(vs)) >= 0
    assert vs[-1] == 0
