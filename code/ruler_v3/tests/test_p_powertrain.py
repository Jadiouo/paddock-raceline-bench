"""V2-P9, V2-P4, V2-P5, V2-P6 (SDD_v2 T.4): torque curve / gearing, shift interruption, acceleration times, braking.

References: [OR] ruler_v3.tests.oracle (F_eng), [SD] closed forms derived in the SDD (shift speed loss, step-wise
ideal braking), [OR] event-driven DOP853 integrations written in this file (V2-P5, V2-P6(b)), anchors from energy and
traction bounds (V2-P5).  Tolerances: TOL-ALG (A), TOL-P4, TOL-P5, TOL-P6 (B).
"""
import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from ruler_v3 import inputs, params as prm, vehicle as veh
from ruler_v3.tests import oracle, phys_common as pc, tolerances

N_SPEED_POINTS = 40            # V2-P9: 40 speed points per gear (plus v = 0)
SHIFT_FRAC = 0.9               # V2-P4: omega_e = 0.9 omega_max at the shift
EXTRA_STEPS = 5                # V2-P4: five more integration steps after the interruption
V_ROLL = pc.V_ROLL
V_STOP = 10.0                  # V2-P6: stop speed
GEAR_PAIRS = [(k, k + 1) for k in range(1, 6)] + [(k, k - 1) for k in range(2, 7)]


# ---------------------------------------------------------------------------------------------- V2-P9
def _feng(P, vx, k):
    return veh.wheel_state([0.0, 0.0, 0.0, vx, 0.0, 0.0], (0.0, 1.0), (0.0, 0.0, k, k, 0), P)["F_eng"]


def test_V2_P9_torque_curve_gearing_efficiency(p, P, oP, loops):
    """V2-P9: F_eng(v, k) = eta T_e(omega_e) g_k i_f / R_w (np.interp table, omega_idle floor, fuel cut above omega_max)
    on every gear at table nodes, node midpoints, omega_max(1 +- 1e-6) and 40 speeds; power anchor; v = 0 anchor;
    const_power mode."""
    loops(1)
    tc = np.array(p["torque_curve"])
    N = len(p["gears"])
    err = 0.0
    err_power = 0.0
    n_pos = n_cut = 0
    bad_cut = 0
    for k in range(1, N + 1):
        ratio = p["gears"][k - 1] * p["i_f"] / p["R_w"]
        om = list(tc[:, 0]) + list((tc[1:, 0] + tc[:-1, 0]) / 2.0) + [p["omega_idle"],
                                                                     p["omega_max"] * (1 + tolerances.THR_OMEGA_EPS),
                                                                     p["omega_max"] * (1 - tolerances.THR_OMEGA_EPS)]
        v_lim = p["omega_max"] / ratio
        vs = [0.0] + [w / ratio for w in om] + list(np.linspace(0.0, 1.1 * v_lim, N_SPEED_POINTS))
        for v in vs:
            Fe = _feng(P, v, k)
            w_e = max(p["omega_idle"], ratio * max(v, 0.0))
            T = float(np.interp(w_e, tc[:, 0], tc[:, 1]))
            exp = p["eta"] * T * ratio if w_e <= p["omega_max"] else 0.0
            err = max(err, abs(Fe - exp) / (1.0 + abs(exp)))
            err = max(err, abs(Fe - oracle.engine_force(v, k, oP)[0]) / (1.0 + abs(exp)))
            if w_e <= p["omega_max"]:
                n_pos += int(Fe > 0)
            else:
                n_cut += 1
                bad_cut += int(Fe != 0)
            if v > 0 and p["omega_idle"] <= ratio * v <= p["omega_max"]:                 # (ii) power anchor
                w_wheel = ratio * v
                err_power = max(err_power, abs(Fe * v - p["eta"] * float(np.interp(w_wheel, tc[:, 0], tc[:, 1])) * w_wheel)
                                / (1.0 + abs(Fe * v)))
    assert err < tolerances.TOL_ALG
    assert err_power < tolerances.TOL_ALG
    assert n_cut > 0 and bad_cut == 0                       # (iv) omega_e > omega_max -> exactly 0
    assert n_pos > 0
    # (iii) v = 0, k = 1: omega_idle floor
    r1 = p["gears"][0] * p["i_f"] / p["R_w"]
    exp0 = p["eta"] * float(np.interp(p["omega_idle"], tc[:, 0], tc[:, 1])) * r1
    assert abs(_feng(P, 0.0, 1) - exp0) / exp0 < tolerances.TOL_ALG
    # (iv) the two sides of omega_max, gear 3
    r3 = p["gears"][2] * p["i_f"] / p["R_w"]
    assert _feng(P, p["omega_max"] * (1 + tolerances.THR_OMEGA_EPS) / r3, 3) == 0
    assert _feng(P, p["omega_max"] * (1 - tolerances.THR_OMEGA_EPS) / r3, 3) > 0
    # (v) const_power mode
    pc_, Pc = pc.make_params({"engine_model": "const_power"})
    e_cp = 0.0
    for v in (0.0, 0.5, 1.0, 5.0, 50.0, 90.0):
        e_cp = max(e_cp, abs(_feng(Pc, v, 1) - pc_["P_max"] / max(v, 1.0)) / (pc_["P_max"] / max(v, 1.0)))
    assert e_cp < tolerances.TOL_ALG


# ---------------------------------------------------------------------------------------------- V2-P4
@pytest.mark.parametrize("k_from,k_to", GEAR_PAIRS)
def test_V2_P4_shift_interruption(k_from, k_to, p, P, oP):
    """V2-P4: torque interruption of exactly t_shift/h integration steps (F_r = 0 there, F_r > 0 right after), the speed
    loss equals the closed-form drag integral, gear state updated at the end; up- and down-shifts k -> k +- 1."""
    n_s = int(round(p["t_shift"] / pc.H))
    g = p["gears"]
    # shift speed: omega_e = 0.9 omega_max on the pre-shift gear (up) / on the post-shift gear (down)
    g_ref = g[k_from - 1] if k_to > k_from else g[k_to - 1]
    v_s = SHIFT_FRAC * p["omega_max"] * p["R_w"] / (g_ref * p["i_f"])
    Fx = p["Fd_max"]
    x = np.array([0.0, 0.0, 0.0, v_s, 0.0, 0.0])
    aux = (0.0, 0.0, k_from, k_from, 0)
    assert inputs.check((0.0, Fx, k_to), (0.0, Fx, None), aux, P, vx=v_s) is None        # legal command
    aux = inputs.apply_gear_cmd(aux, k_to, v_s, P)
    assert aux[2:] == (k_from, k_to, n_s)
    F_r = []
    taus = []
    for i in range(n_s + EXTRA_STEPS):
        ws = veh.wheel_state(x, (0.0, Fx), aux, P)
        F_r.append(ws["F_r"])
        taus.append(aux[4])
        if i == n_s:
            v_at_resume, k_at_resume = float(x[3]), int(aux[2])
        x, aux = veh.rk4_step(x, (0.0, Fx), aux, P, pc.H)
        if i == n_s - 1:
            v_end, aux_end = float(x[3]), aux
    F_r = np.array(F_r)
    assert int(np.sum(F_r[:n_s] == 0.0)) == n_s                          # F_r = 0 for steps 0 .. n_s - 1 (exact)
    assert int(np.sum(F_r == 0.0)) == n_s                                # and nowhere else
    exp_resume = min(Fx, oracle.engine_force(v_at_resume, k_to, oP)[0])
    assert F_r[n_s] > 0
    assert abs(F_r[n_s] - exp_resume) / exp_resume < tolerances.TOL_ALG   # new gear's F_eng right after the interruption
    assert aux_end[2] == k_to and aux_end[3] == k_to and aux_end[4] == 0   # k = k*, tau_s = 0 after the last step
    assert taus[:n_s] == list(range(n_s, 0, -1))                          # tau counts down one per integration step
    kappa = 0.5 * p["rho"] * p["CdA"]
    b = p["F_roll"]
    th = math.atan(v_s * math.sqrt(kappa / b)) - math.sqrt(kappa * b) * p["t_shift"] / p["m"]
    assert th > 0                                                         # the car does not stop inside the interruption
    v_ref = math.sqrt(b / kappa) * math.tan(th)
    print(f"V2-P4 {k_from}->{k_to}: v_s={v_s:.4f} loss sim={v_s - v_end:.9f} closed={v_s - v_ref:.9f} "
          f"diff={abs(v_end - v_ref):.2e}")
    assert abs(v_end - v_ref) <= tolerances.TOL_P4


# ---------------------------------------------------------------------------------------------- V2-P5
def _f_drive_ref(p, oP, v, k, F_dem):
    """F_drive = min(F_dem, 2 mu_w(Fz_rw) Fz_rw) with Fz_rw from the accelerating-car fixed point (T.4 V2-P5)."""
    L = p["lf"] + p["lr"]
    R = pc.f_drag(p, v) + p["F_roll"] * min(1.0, max(v, 0.0) / V_ROLL)
    Fd = pc.f_down(p, v)

    def lim2(F):
        a = (F - R) / p["m"]
        Fz = (p["m"] * p["g"] * p["lf"] / L + p["m"] * a * p["h"] / L + (1.0 - p["b_aero"]) * Fd) / 2.0
        Fz = max(Fz, 0.0)
        return 2.0 * float(pc.mu_w(p, p["mu0_r"], Fz)) * Fz
    if F_dem <= lim2(F_dem):
        return F_dem
    return brentq(lambda F: F - lim2(F), 0.0, F_dem)


def _f_trac_delayed(p, v, a_prev):
    """rear traction limit with the a_x of the PREVIOUS 1 ms sub-step (T.1.9 one-step delay): 2 mu_w(Fz_rw) Fz_rw."""
    L = p["lf"] + p["lr"]
    Fz = (p["m"] * p["g"] * p["lf"] / L + p["m"] * a_prev * p["h"] / L + (1.0 - p["b_aero"]) * pc.f_down(p, v)) / 2.0
    Fz = max(Fz, 0.0)
    return 2.0 * float(pc.mu_w(p, p["mu0_r"], Fz)) * Fz


def _ref_accel(p, oP, v_targets, up_frac):
    """[OR] V2-P5 reference EXACT FOR THE CONTRACT (r6): controller decisions at control-step boundaries as in the simulation;
    integration sub-step by sub-step (1 ms = contract h), DOP853 inside each sub-step; the traction limit of sub-step j uses the
    mean acceleration of sub-step j-1, (v_j - v_{j-1})/h (initial value 0); the torque interruption ends at an integer ms."""
    N = len(p["gears"])
    n_s = int(round(p["t_shift"] / pc.H))
    kap = 0.5 * p["rho"] * p["CdA"]
    v = 0.0
    a_prev = 0.0
    k, ks, tau = 1, 1, 0
    F_prev = 0.0
    ms = 0
    times = [None] * len(v_targets)
    shifts = []
    open_shift = None
    n_zero = 0
    for i in range(int(round(60.0 / pc.DT))):
        F_k = min(F_prev + p["Fx_dot_max"] * pc.DT, p["Fd_max"])
        w_e = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * max(v, 0.0) / p["R_w"])
        if tau > 0:
            cmd = ks
        elif w_e >= up_frac * p["omega_max"] and k < N:
            cmd = k + 1
        else:
            cmd = k
        if cmd != k and tau == 0:
            ks, tau = cmd, n_s
            open_shift = (ms, k, ks)
        for _ in range(int(round(pc.DT / pc.H))):
            interrupted = tau > 0
            kk, ap = k, a_prev
            n_zero += int(interrupted)

            def rhs(t, y, kk=kk, ap=ap, interrupted=interrupted):
                vv = y[0]
                if interrupted:
                    Fdr = 0.0
                else:
                    Fdr = min(F_k, oracle.engine_force(vv, kk, oP)[0], _f_trac_delayed(p, vv, ap))
                return [(Fdr - kap * vv * vv - p["F_roll"] * min(1.0, max(vv, 0.0) / V_ROLL)) / p["m"]]
            evs = []
            for tv in v_targets:
                ev = (lambda t, y, tv=tv: y[0] - tv)
                ev.direction = 1
                evs.append(ev)
            sol = solve_ivp(rhs, (ms * pc.H, (ms + 1) * pc.H), [v], method="DOP853", events=evs,
                            rtol=tolerances.THR_ODE_RTOL, atol=tolerances.THR_ODE_ATOL)
            for j, te in enumerate(sol.t_events):
                if times[j] is None and len(te) > 0:
                    times[j] = float(te[0])
            v_new = float(sol.y[0, -1])
            a_prev = (v_new - v) / pc.H
            v = v_new
            ms += 1
            if interrupted:
                tau -= 1
                if tau == 0:
                    k = ks
                    shifts.append((open_shift[0], ms, open_shift[1], open_shift[2]))
                    open_shift = None
        F_prev = F_k
        if all(t is not None for t in times):
            break
    return dict(t=times, shifts=shifts, n_zero_ms=n_zero)


def _ref_accel_nodelay(p, oP, v_targets, up_frac):
    """DOP853 reference of the delay-FREE ODE (traction limit from the a_x fixed point of the same instant): used only for the
    Richardson anchor of V2-P5 (r6).  Same controller decisions at control-step boundaries, segments cut at the integer-ms
    end of the torque interruption."""
    N = len(p["gears"])
    n_s = int(round(p["t_shift"] / pc.H))
    kap = 0.5 * p["rho"] * p["CdA"]
    v = 0.0
    k, ks, tau = 1, 1, 0
    F_prev = 0.0
    ms = 0
    times = [None] * len(v_targets)
    shifts = []
    open_shift = None
    t_end = 60.0
    for i in range(int(round(t_end / pc.DT))):
        F_k = min(F_prev + p["Fx_dot_max"] * pc.DT, p["Fd_max"])
        w_e = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * max(v, 0.0) / p["R_w"])
        if tau > 0:
            cmd = ks
        elif w_e >= up_frac * p["omega_max"] and k < N:
            cmd = k + 1
        else:
            cmd = k
        if cmd != k and tau == 0:
            ks, tau = cmd, n_s
            open_shift = (ms, k, ks)
        n_int = min(tau, 20)
        segs = [(0, n_int, True), (n_int, 20, False)]
        for a, b, interrupted in segs:
            if b <= a:
                continue
            kk = k

            def rhs(t, y, kk=kk, interrupted=interrupted):
                vv = y[0]
                if interrupted:
                    Fdr = 0.0
                else:
                    Fdr = _f_drive_ref(p, oP, vv, kk, min(F_k, oracle.engine_force(vv, kk, oP)[0]))
                return [(Fdr - kap * vv * vv - p["F_roll"] * min(1.0, max(vv, 0.0) / V_ROLL)) / p["m"]]
            evs = []
            for tv in v_targets:
                ev = (lambda t, y, tv=tv: y[0] - tv)
                ev.direction = 1
                evs.append(ev)
            t0, t1 = (ms + a) * pc.H, (ms + b) * pc.H
            sol = solve_ivp(rhs, (t0, t1), [v], method="DOP853", events=evs,
                            rtol=tolerances.THR_ODE_RTOL, atol=tolerances.THR_ODE_ATOL)
            for j, te in enumerate(sol.t_events):
                if times[j] is None and len(te) > 0:
                    times[j] = float(te[0])
            v = float(sol.y[0, -1])
            if interrupted:
                tau -= (b - a)
                if tau == 0:
                    k = ks
                    shifts.append((open_shift[0], ms + b, open_shift[1], open_shift[2]))
                    open_shift = None
        ms += 20
        F_prev = F_k
        if all(t is not None for t in times):
            break
    return dict(t=times, shifts=shifts)


def test_V2_P5_acceleration_times(p, P, oP):
    """V2-P5 (r6): 0-100 and 0-200 km/h times (test controller, 1 ms RK4) vs the CONTRACT-EXACT DOP853 reference (1 ms sub-steps,
    a_x one-step delay, TOL-P5 unchanged); Richardson anchor 2 t(h/2) - t(h) vs the delay-free ODE <= TOL-P5; shift schedule
    exact; anchors (energy bound, traction bound, t200 > t100, shifts x t_shift = zero-force time)."""
    v100, v200 = 100.0 / 3.6, 200.0 / 3.6
    up = tolerances.THR_UPFRAC
    sim = pc.accel_run(p, P, (v100, v200), up)
    # contract-exact cross-run: the same controller on the independent oracle RK4 (a_x one-step delay included)
    orc = pc.accel_run(p, P, (v100, v200), up, oracle_params=oP)
    assert max(abs(sim["t"][0] - orc["t"][0]) / orc["t"][0], abs(sim["t"][1] - orc["t"][1]) / orc["t"][1]) < tolerances.TOL_ALG
    assert sim["shifts"] == orc["shifts"]
    ref = _ref_accel(p, oP, (v100, v200), up)
    assert sim["rejects"] == []                                  # the controller never produced an illegal command
    assert sim["t"][0] is not None and sim["t"][1] is not None
    e100 = abs(sim["t"][0] - ref["t"][0]) / ref["t"][0]
    e200 = abs(sim["t"][1] - ref["t"][1]) / ref["t"][1]
    print(f"V2-P5 t100 sim={sim['t'][0]:.9f} ref={ref['t'][0]:.9f} rel={e100:.2e} | "
          f"t200 sim={sim['t'][1]:.9f} ref={ref['t'][1]:.9f} rel={e200:.2e} | shifts={len(sim['shifts'])}")
    assert e100 <= tolerances.TOL_P5
    assert e200 <= tolerances.TOL_P5
    assert sim["shifts"] == ref["shifts"]                        # k(t) and every shift start / end ms: exact (class D)
    assert sim["n_zero_ms"] == ref["n_zero_ms"]
    # Richardson anchor (r6): h = 1 ms and h = 0.5 ms simulations, 2 t(h/2) - t(h) vs the delay-FREE DOP853 ODE
    half = pc.accel_run(p, P, (v100, v200), up, h=pc.H / 2)
    nod = _ref_accel_nodelay(p, oP, (v100, v200), up)
    for j in range(2):
        extrap = 2.0 * half["t"][j] - sim["t"][j]
        e_rich = abs(extrap - nod["t"][j]) / nod["t"][j]
        print(f"V2-P5 Richardson target {j}: 2t(h/2)-t(h)={extrap:.9f} no-delay ref={nod['t'][j]:.9f} rel={e_rich:.2e}; "
              f"h=1ms vs no-delay rel={abs(sim['t'][j] - nod['t'][j]) / nod['t'][j]:.2e} (printed, not asserted)")
        assert e_rich <= tolerances.TOL_P5
    n_s = int(round(p["t_shift"] / pc.H))
    assert len(sim["shifts"]) >= 1
    assert sim["n_zero_ms"] == len(sim["shifts"]) * n_s          # (iv) total shifts x t_shift = F_r == 0 time, in ms
    # anchors (no simulation): (i) energy bound, (ii) traction bound, (iii) ordering
    tc = np.array(p["torque_curve"])
    ws_ = np.append(tc[tc[:, 0] <= p["omega_max"], 0], p["omega_max"])
    P_peak = float(np.max(np.interp(ws_, tc[:, 0], tc[:, 1]) * ws_))
    mu_max = p["mu0_r"] * (1.0 + abs(p["k_mu"]))
    for t_sim, v in ((sim["t"][0], v100), (sim["t"][1], v200)):
        assert t_sim >= p["m"] * v * v / (2 * p["eta"] * P_peak)
        assert t_sim >= v / (mu_max * (p["g"] + pc.f_down(p, v) / p["m"]))
    assert sim["t"][1] > sim["t"][0]


# ---------------------------------------------------------------------------------------------- V2-P6
def _ref_brake_ode(p, v0, v_stop, frac):
    """[OR] V2-P6(b): per-control-step ODE v' = a(v, F_k), a from the per-axle saturated braking fixed point."""
    L = p["lf"] + p["lr"]
    kap = 0.5 * p["rho"] * p["CdA"]

    def decel(v, F_k):
        Fd = pc.f_down(p, v)
        R = pc.f_drag(p, v) + p["F_roll"]

        def axle(Fz_axle, demand, mu0):
            Fz = max(Fz_axle, 0.0) / 2.0
            return min(demand, 2.0 * float(pc.mu_w(p, mu0, Fz)) * Fz)

        def g(ad):                                   # ad = deceleration magnitude (>= 0), a_x = -ad
            Fzf = p["m"] * p["g"] * p["lr"] / L + p["m"] * ad * p["h"] / L + p["b_aero"] * Fd
            Fzr = p["m"] * p["g"] * p["lf"] / L - p["m"] * ad * p["h"] / L + (1.0 - p["b_aero"]) * Fd
            Ff = axle(Fzf, p["beta_brake"] * abs(F_k), p["mu0_f"])
            Fr = axle(Fzr, (1.0 - p["beta_brake"]) * abs(F_k), p["mu0_r"])
            return ad - (Ff + Fr + R) / p["m"]
        return brentq(g, 0.0, 60.0)
    v = v0
    s = 0.0
    t = 0.0
    for i in range(int(round(60.0 / pc.DT))):
        F_k = -min((i + 1) * p["Fx_dot_max"] * pc.DT, frac * p["Fb_max"])
        ev = (lambda tt, y: y[0] - v_stop)
        ev.terminal = True
        ev.direction = -1
        sol = solve_ivp(lambda tt, y: [-decel(y[0], F_k), y[0]], (0.0, pc.DT), [v, 0.0], method="DOP853",
                        events=[ev], rtol=tolerances.THR_ODE_RTOL, atol=tolerances.THR_ODE_ATOL)
        if sol.status == 1:
            return s + float(sol.y[1, -1])
        s += float(sol.y[1, -1])
        v = float(sol.y[0, -1])
    raise RuntimeError("reference did not reach the stop speed")


def test_V2_P6_a_ideal_split_closed_form(p, loops):
    """V2-P6(a): ideal brake split beta = (lr + mu h)/L, no aero / rolling, k_mu = 0, mu0 = v1 mu0, 60 -> 10 m/s,
    vs the closed-form distance of the zero-order-hold ramp; saturated a_x = mu g."""
    loops(1)
    mu = float(oracle.v1_params()["mu0"])
    L = p["lf"] + p["lr"]
    ov = {"ClA": 0.0, "CdA": 0.0, "F_roll": 0.0, "k_mu": 0.0, "mu0_f": mu, "mu0_r": mu,
          "beta_brake": (p["lr"] + mu * p["h"]) / L}
    pp, PP = pc.make_params(ov)
    assert pp["Fb_max"] >= mu * pp["m"] * pp["g"]                         # V2-G4 item 2 premise
    k_br = len(pp["gears"])
    run = pc.brake_run(pp, PP, k_br, 1.0, 60.0, V_STOP)
    assert run["rejects"] == []
    # closed form: step k decelerates at a_k = min(min((k+1) Fxdot dt, Fb_max), mu m g)/m for one control step
    v, s = 60.0, 0.0
    for k in range(10000):
        a = min(min((k + 1) * pp["Fx_dot_max"] * pc.DT, pp["Fb_max"]), mu * pp["m"] * pp["g"]) / pp["m"]
        if v - a * pc.DT <= V_STOP:
            tt = (v - V_STOP) / a
            s += v * tt - 0.5 * a * tt * tt
            break
        s += v * pc.DT - 0.5 * a * pc.DT * pc.DT
        v -= a * pc.DT
    err = abs(run["s"] - s) / s
    print(f"V2-P6(a) s_sim={run['s']:.6f} s_ref={s:.6f} rel={err:.2e}")
    assert err <= tolerances.TOL_P6
    # saturated section: a_x = -mu g
    i_sat = int(math.ceil(mu * pp["m"] * pp["g"] / (pp["Fx_dot_max"] * pc.DT)))
    ax = run["ax_ctrl"][i_sat + 1:-1]
    assert len(ax) > 0
    assert float(np.max(np.abs(np.abs(ax) - mu * pp["g"]))) <= tolerances.THR_AX_SAT_REL * mu * pp["g"]
    # the continuous-ramp reference would be wrong by ~0.5 %: the staircase must be what matters
    assert int(i_sat) > 1


@pytest.mark.parametrize("frac,v0", [(1.0, 70.0), (0.75, 70.0), (0.6, 70.0), (1.0, 40.0)])
def test_V2_P6_b_full_model(frac, v0, p, P):
    """V2-P6(b): full model, braking command fraction frac of Fb_max from v0 to 10 m/s vs the per-control-step ODE."""
    run = pc.brake_run(p, P, len(p["gears"]), frac, v0, V_STOP)
    ref = _ref_brake_ode(p, v0, V_STOP, frac)
    err = abs(run["s"] - ref) / ref
    print(f"V2-P6(b) frac={frac} v0={v0}: s_sim={run['s']:.6f} s_ref={ref:.6f} rel={err:.2e}")
    assert run["rejects"] == []
    assert err <= tolerances.TOL_P6
