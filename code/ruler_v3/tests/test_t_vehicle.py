"""V2-T1, T1b, T2a, T2b, T3, T3b, T3c, T3d (SDD_v2 T.2): vehicle-level analytic / oracle tests.

References: [SD]/[TB] power-force balance (T1), fuel-cut band (T1b), linear-tyre steady circle closed form (T2a),
[OR] exact steady states of the contract (T2b, T3), [SD] r5 closed form (T3c, in oracle.py), closed-loop smoke (T3d).
SDD-quoted thresholds not registered in T.9.1 are named constants (V2-G3 forbids float literals in comparisons).
"""
import math
from functools import lru_cache

import numpy as np
import pytest
from scipy.optimize import brentq

from ruler_v3 import inputs, vehicle as veh
from ruler_v3.tests import oracle, phys_common as pc, tolerances

DIRECTION_FACTOR = 10          # V2-T2b(b): each difference > 10 ptp(r)
RHO_LO, RHO_HI = 0.35, 0.75    # V2-T2b / V2-T3 roll-distribution values (rho_mid = default)
N_BISECT = 14                  # V2-T3d
OPEN = {"F_pre": 0.0, "k_pwr": 0.0}
RADII = (60.0, 100.0, 200.0)
CASES = [(R, key) for R in RADII for key in ("lo", "mid", "hi")]


def _rho(p, key):
    return {"lo": RHO_LO, "mid": p["roll_dist_f"], "hi": RHO_HI}[key]


def _case_id(c):
    return f"R{int(c[0])}-{c[1]}"


# ---------------------------------------------------------------------------------------------- V2-T1
def _power_root(p, k):
    """largest root of f(v) = eta T_e(omega_e(v)) g_k i_f / R_w - 0.5 rho CdA v^2 - F_roll on (v_low, v_lim) (test-local)"""
    tc = np.array(p["torque_curve"])
    ratio = p["gears"][k - 1] * p["i_f"] / p["R_w"]
    v_low, v_lim = p["omega_idle"] / ratio, p["omega_max"] / ratio

    def f(v):
        return (p["eta"] * float(np.interp(max(p["omega_idle"], ratio * v), tc[:, 0], tc[:, 1])) * ratio
                - pc.f_drag(p, v) - p["F_roll"])
    vs = np.linspace(v_low, v_lim, 4000)
    fs = np.array([f(v) for v in vs])
    idx = [i for i in range(len(vs) - 1) if fs[i] > 0 >= fs[i + 1]]
    if not idx:
        return None, v_lim
    i = idx[-1]
    return brentq(f, vs[i], vs[i + 1]), v_lim


def test_V2_T1_top_speed(p, P, loops):
    """V2-T1: top gear, delta = 0, full throttle, start 0.8 v*, 400 s, no shift: v -> v* (root of the force balance)."""
    loops(1)
    N = len(p["gears"])
    v_star, v_lim = _power_root(p, N)
    assert v_star is not None and v_star < v_lim                  # V2-G4 item 6: the power-limited speed is below the fuel cut
    x = np.array([0.0, 0.0, 0.0, 0.8 * v_star, 0.0, 0.0])
    aux = (0.0, 0.0, N, N, 0)
    x, aux = pc.rk4_n(x, (0.0, p["Fd_max"]), aux, P, 400000)
    err = abs(float(x[3]) - v_star) / v_star
    print(f"V2-T1 v*={v_star:.9f} sim={float(x[3]):.9f} rel={err:.2e} |a_x|={abs(aux[0]):.2e}")
    assert err < tolerances.TOL_T1
    assert abs(aux[0]) < tolerances.THR_AX_CONV


# ---------------------------------------------------------------------------------------------- V2-T1b
def test_V2_T1b_fuel_cut_speed_band(p, P, loops):
    """V2-T1b: lowest-v_lim gear, full throttle from v_lim - 1 for 30 s: after v first reaches v_lim every integration step has
    |v - v_lim| <= Delta = 2 max(F_eng,max, F_drag + F_roll)/m h; no command is ever rejected (the fuel cut is a clip)."""
    loops(1)
    N = len(p["gears"])
    v_power, _ = _power_root(p, N)
    cands = [(p["omega_max"] * p["R_w"] / (p["gears"][k - 1] * p["i_f"]), k) for k in range(1, N)]
    cands = [(v, k) for v, k in cands if v < v_power]
    v_lim, k0 = min(cands)
    tc = np.array(p["torque_curve"])
    ratio = p["gears"][k0 - 1] * p["i_f"] / p["R_w"]
    F_eng_max = max(p["eta"] * float(np.interp(w, tc[:, 0], tc[:, 1])) * ratio
                    for w in np.linspace(p["omega_idle"], p["omega_max"], 400))
    Delta = 2.0 * max(F_eng_max, pc.f_drag(p, v_lim) + p["F_roll"]) / p["m"] * pc.H
    x = np.array([0.0, 0.0, 0.0, v_lim - 1.0, 0.0, 0.0])
    aux = (0.0, 0.0, k0, k0, 0)
    rejects = 0
    reached = None
    worst = 0.0
    cut_steps = 0
    Fx = p["Fd_max"]
    for i in range(int(round(30.0 / pc.DT))):
        if inputs.check((0.0, Fx, k0), (0.0, Fx, None), aux, P, vx=float(x[3])) is not None:
            rejects += 1
        for j in range(int(round(pc.DT / pc.H))):
            ws = veh.wheel_state(x, (0.0, Fx), aux, P)
            cut_steps += int(ws["F_eng"] == 0.0)
            x, aux = veh.rk4_step(x, (0.0, Fx), aux, P, pc.H)
            if reached is None and x[3] >= v_lim:
                reached = i * 20 + j
            if reached is not None:
                worst = max(worst, abs(float(x[3]) - v_lim))
    print(f"V2-T1b k0={k0} v_lim={v_lim:.6f} Delta={Delta:.3e} worst |v-v_lim|={worst:.3e} fuel-cut steps={cut_steps}")
    assert rejects == 0
    assert reached is not None and cut_steps > 0                  # the limiter was really engaged
    assert worst <= Delta


@pytest.mark.parametrize("case", ["simulator_cutoff"])
def test_V2_T1b_simulator_fuel_cut_not_rejected(case, p, P, suzuka, loops):
    """V2-T1b[simulator_cutoff] (r10, kills MU92): through the full `Simulator.step` path (not only the vector-level
    `inputs.check`), full throttle from just below v_lim in the lowest-v_lim gear drives the car into the fuel cut
    (omega_e > omega_max, Fx > 0): the run stays valid with no `reason` (in particular never `input_fx_range`), and after
    v first reaches v_lim every step has |v - v_lim| <= Delta (same Delta as V2-T1b).  The car is placed on the start
    straight with a synthetic state (the fallback of the SDD: feed `Simulator.step` a fuel-cut-zone state)."""
    from ruler_v3 import params as prm, sim as simmod
    N = len(p["gears"])
    v_power, _ = _power_root(p, N)
    cands = [(p["omega_max"] * p["R_w"] / (p["gears"][k - 1] * p["i_f"]), k) for k in range(1, N)]
    cands = [(v, k) for v, k in cands if v < v_power]
    v_lim, k0 = min(cands)
    tc = np.array(p["torque_curve"])
    ratio = p["gears"][k0 - 1] * p["i_f"] / p["R_w"]
    F_eng_max = max(p["eta"] * float(np.interp(w, tc[:, 0], tc[:, 1])) * ratio
                    for w in np.linspace(p["omega_idle"], p["omega_max"], 400))
    Delta = 2.0 * max(F_eng_max, pc.f_drag(p, v_lim) + p["F_roll"]) / p["m"] * pc.H
    sim = simmod.Simulator(suzuka, p)
    sim.S[simmod.S_VX] = v_lim - 0.5
    sim.I[simmod.I_K] = k0
    sim.I[simmod.I_KS] = k0
    Fx = p["Fd_max"]
    sim.Fx_prev = Fx
    n_steps = int(round(2.0 / pc.DT))
    loops(n_steps)
    in_cut = 0
    reached = False
    worst = 0.0
    for i in range(n_steps):
        sim.step(0.0, Fx, k0)
        assert sim.valid and not sim.finished and sim.reason is None, (i, sim.reason)
        vx = float(sim.S[simmod.S_VX])
        in_cut += int(veh.omega_e(vx, k0, P) > P[prm.P_WMAX])
        reached = reached or vx >= v_lim
        if reached:
            worst = max(worst, abs(vx - v_lim))
    print(f"V2-T1b[{case}] k0={k0} v_lim={v_lim:.6f} Delta={Delta:.3e} worst |v-v_lim|={worst:.3e} steps in cut zone={in_cut}")
    assert reached and in_cut > 0                                  # the limiter was really engaged through Simulator.step
    assert worst <= Delta


# ---------------------------------------------------------------------------------------------- V2-T2a
def _axle_cornering_stiffness(p, vx, a_y, front):
    """C_alpha of one axle at lateral acceleration a_y (a_x = 0, aero at vx, T.1.3 load transfer): B C sum_w mu_w Fz_w"""
    L = p["lf"] + p["lr"]
    Fd = pc.f_down(p, vx)
    h_ra = (p["lr"] * p["h_rf"] + p["lf"] * p["h_rr"]) / L
    h_phi = p["h"] - h_ra
    if front:
        F = p["m"] * p["g"] * p["lr"] / L + p["b_aero"] * Fd
        dF = p["m"] * a_y * (p["roll_dist_f"] * h_phi + p["lr"] / L * p["h_rf"]) / p["t_f"]
        B, C, mu0 = p["B_f"], p["C_f"], p["mu0_f"]
    else:
        F = p["m"] * p["g"] * p["lf"] / L + (1.0 - p["b_aero"]) * Fd
        dF = p["m"] * a_y * ((1.0 - p["roll_dist_f"]) * h_phi + p["lf"] / L * p["h_rr"]) / p["t_r"]
        B, C, mu0 = p["B_r"], p["C_r"], p["mu0_r"]
    Fin = max(0.0, F / 2.0 - abs(dF))
    Fz = np.array([Fin, F - Fin])
    return B * C * float(np.sum(pc.mu_w(p, mu0, Fz) * Fz))


def _kus(p, vx, a_y):
    L = p["lf"] + p["lr"]
    return p["m"] * (p["lr"] / L / _axle_cornering_stiffness(p, vx, a_y, True)
                     - p["lf"] / L / _axle_cornering_stiffness(p, vx, a_y, False))


def _r_closed_form(p, vx, delta):
    L = p["lf"] + p["lr"]
    r = vx * delta / L
    for _ in range(500):
        r_new = vx * delta / (L + _kus(p, vx, vx * r) * vx * vx)
        if abs(r_new - r) < tolerances.THR_FIXPT_TOL:
            return r_new
        r = r_new
    return r


def test_V2_T2a_low_speed_steady_circle(p, P, loops):
    """V2-T2a: open differential, fixed gear k_T2, delta = 0.01, PI speed hold at 20 m/s, 60 s, last 5 s vs
    r = vx delta / (L + K_us(a_y) vx^2) with four-wheel C_alpha incl. lateral load transfer; K_us(0) > 0."""
    loops(1)
    pp, PP = pc.make_params(OPEN)
    k = pc.k_T2(pp)
    hist = pc.pi_circle_run(pp, PP, 0.01, 20.0, 60.0, k)
    last = hist[-250:]
    assert float(np.ptp(last[:, 6])) < tolerances.THR_STEADY_PTP_R and float(np.ptp(last[:, 5])) < tolerances.THR_STEADY_PTP_VY
    vx, r_sim = float(last[-1, 4]), float(last[-1, 6])
    r_an = _r_closed_form(pp, vx, 0.01)
    err = abs(r_sim - r_an) / r_an
    print(f"V2-T2a k_T2={k} K_us(0)={_kus(pp, vx, 0.0):.5e} r_an={r_an:.8f} r_sim={r_sim:.8f} rel={err:.2e}")
    assert _kus(pp, vx, 0.0) > 0
    assert err < tolerances.TOL_T2A


# ---------------------------------------------------------------------------------------------- V2-T2b
POINTS = ((20.0, 0.02), (25.0, 0.02))


@lru_cache(maxsize=None)
def _t2b_run(rho_key, point_idx):
    p0, _ = pc.make_params()
    rho = _rho(p0, rho_key)
    v, d = POINTS[point_idx]
    pp, PP = pc.make_params({**OPEN, "roll_dist_f": rho})
    k = pc.k_T2(pp)
    hist = pc.pi_circle_run(pp, PP, d, v, 40.0, k)
    last = hist[-250:]
    oo = oracle.t3_params({"roll_dist_f": rho})
    ref = pc.steady_vx_oracle(oo, v, d, k)
    return dict(r_sim=float(last[-1, 6]), vy_sim=float(last[-1, 5]), ptp_r=float(np.ptp(last[:, 6])),
                ptp_vy=float(np.ptp(last[:, 5])), ref=ref, k=k, rho=rho)


def test_V2_T2b_a_oracle_steady_state(p, loops):
    """V2-T2b(a): for rho_f in {0.35, mid, 0.75} and (v, delta) in {(20, 0.02), (25, 0.02)}: |r_sim - r_oracle| / r_oracle < TOL-T2B
    (oracle: exact steady state of the contract, fsolve xtol 1e-13, residual < 1e-8, same branch as the simulation)."""
    loops(6)
    worst = 0.0
    for key in ("lo", "mid", "hi"):
        for i in range(len(POINTS)):
            res = _t2b_run(key, i)
            ref = res["ref"]
            assert ref["resid"] < tolerances.THR_ROOT_RESID                              # converged oracle root
            assert np.sign(ref["vy"]) == np.sign(res["vy_sim"])             # same branch
            assert res["ptp_r"] < tolerances.THR_STEADY_PTP_R and res["ptp_vy"] < tolerances.THR_STEADY_PTP_VY    # stable steady state in the simulation
            e = abs(res["r_sim"] - ref["r"]) / ref["r"]
            worst = max(worst, e)
            print(f"V2-T2b(a) rho={res['rho']:.2f} point={POINTS[i]}: r_sim={res['r_sim']:.9f} r_oracle={ref['r']:.9f} rel={e:.2e}")
            assert e < tolerances.TOL_T2B


def test_V2_T2b_b_direction(p, loops):
    """V2-T2b(b): r_sim(rho_lo) > r_sim(rho_mid) > r_sim(rho_hi) at each working point, each difference > 10 ptp(r); [SD] K_us of the
    closed form increases with rho_f and the closed-form derivatives dC_alpha/drho_f match the finite-difference ones."""
    loops(len(POINTS))
    for i in range(len(POINTS)):
        lo, mid, hi = (_t2b_run(k, i) for k in ("lo", "mid", "hi"))
        assert lo["r_sim"] > mid["r_sim"] > hi["r_sim"]
        ptp_max = max(lo["ptp_r"], mid["ptp_r"], hi["ptp_r"])
        assert lo["r_sim"] - mid["r_sim"] > DIRECTION_FACTOR * ptp_max
        assert mid["r_sim"] - hi["r_sim"] > DIRECTION_FACTOR * ptp_max
    # [SD] first-order closed form: dC_alpha_f/drho_f = (4 B C mu0 k_mu / Fz0_w) dF_f (m a_y h_phi / t_f) < 0 (front) and > 0 (rear)
    ks = []
    h = 0.01
    for a_y in (3.0, 4.5):
        vx = 22.0
        ks.append([_kus({**p, "roll_dist_f": r}, vx, a_y) for r in (RHO_LO, p["roll_dist_f"], RHO_HI)])
        L = p["lf"] + p["lr"]
        h_phi = p["h"] - (p["lr"] * p["h_rf"] + p["lf"] * p["h_rr"]) / L
        Fz0w = p["Fz0"] / 2.0
        dFf = p["m"] * a_y * (p["roll_dist_f"] * h_phi + p["lr"] / L * p["h_rf"]) / p["t_f"]
        dFr = p["m"] * a_y * ((1.0 - p["roll_dist_f"]) * h_phi + p["lf"] / L * p["h_rr"]) / p["t_r"]
        cf = lambda r: _axle_cornering_stiffness({**p, "roll_dist_f": r}, vx, a_y, True)
        cr = lambda r: _axle_cornering_stiffness({**p, "roll_dist_f": r}, vx, a_y, False)
        dcf = (cf(p["roll_dist_f"] + h) - cf(p["roll_dist_f"] - h)) / (2 * h)
        dcr = (cr(p["roll_dist_f"] + h) - cr(p["roll_dist_f"] - h)) / (2 * h)
        dcf_cf = 4.0 * p["B_f"] * p["C_f"] * p["mu0_f"] * p["k_mu"] / Fz0w * dFf * (p["m"] * a_y * h_phi / p["t_f"])
        dcr_cf = -4.0 * p["B_r"] * p["C_r"] * p["mu0_r"] * p["k_mu"] / Fz0w * dFr * (p["m"] * a_y * h_phi / p["t_r"])
        assert dcf_cf < 0 < dcr_cf
        assert abs(dcf - dcf_cf) / abs(dcf_cf) < tolerances.TOL_ALG
        assert abs(dcr - dcr_cf) / abs(dcr_cf) < tolerances.TOL_ALG
    assert all(k[0] < k[1] < k[2] for k in ks)


# ---------------------------------------------------------------------------------------------- V2-T3 family
@lru_cache(maxsize=None)
def _oracle_case(R, key):
    p0, _ = pc.make_params()
    return oracle.a_max_oracle(R, _rho(p0, key))


@lru_cache(maxsize=None)
def _impl_case(R, key):
    p0, _ = pc.make_params()
    rho = _rho(p0, key)
    pp, PP = pc.make_params({**OPEN, "roll_dist_f": rho})
    k = pc.t3_gear(pp, R)
    return pc.impl_v_max(R, pp, PP, k)


@pytest.mark.parametrize("R,key", CASES, ids=[_case_id(c) for c in CASES])
def test_V2_T3_steady_limit_cornering(R, key, p, oP_open):
    """V2-T3(a): a_meas (implementation derivs) vs a_oracle (oracle derivs), same procedure: relative difference < TOL-T3; the limit
    is a tyre / stability limit (not delta_max, not the force range); F <= THR-T3-FENG F_eng at V_max; gear = top gear."""
    pp, _ = pc.make_params({**OPEN, "roll_dist_f": _rho(p, key)})
    assert pc.t3_gear(pp, R) == len(p["gears"])                      # k_T3 = N (V2-G4 item 7)
    imp = _impl_case(R, key)
    orc = _oracle_case(R, key)
    err = abs(imp["a_max"] - orc["a_max"]) / orc["a_max"]
    s_i, s_o = imp["sol"], orc["sol"]
    print(f"V2-T3 R={R:.0f} rho={_rho(p, key):.2f}: a_oracle={orc['a_max']:.9f} a_meas={imp['a_max']:.9f} rel={err:.2e} "
          f"limit={orc['limit']}/{imp['limit']} F/Feng={s_o['F_over_Feng']:.3f}/{s_i['F_over_Feng']:.3f} "
          f"F/2minl={s_o['F_over_2minl']:.3f} delta={s_i['delta']:.4f}")
    assert err < tolerances.TOL_T3
    assert orc["limit"] in ("no_root", "unstable") and imp["limit"] in ("no_root", "unstable")   # not delta_max / F_range
    assert imp["limit"] == orc["limit"]
    assert abs(s_i["delta"]) < p["delta_max"] and abs(s_o["delta"]) < p["delta_max"]
    assert s_i["F_over_Feng"] <= tolerances.THR_T3_FENG and s_o["F_over_Feng"] <= tolerances.THR_T3_FENG
    assert orc["k"] == len(p["gears"]) and imp["k"] == len(p["gears"])
    assert orc["width"] < tolerances.THR_T3_WIDTH and imp["width"] < tolerances.THR_T3_WIDTH


def test_V2_T3b_rho_ordering(p, loops):
    """V2-T3b: R = 100 m, three rho_f: each |a_meas - a_oracle|/a_oracle < TOL-T3; for every pair whose oracle values differ by more
    than 4 TOL-T3 the measured values are ordered the same way (no monotonicity assumed)."""
    loops(3)
    keys = ("lo", "mid", "hi")
    a_m = {k: _impl_case(100.0, k)["a_max"] for k in keys}
    a_o = {k: _oracle_case(100.0, k)["a_max"] for k in keys}
    for k in keys:
        assert abs(a_m[k] - a_o[k]) / a_o[k] < tolerances.TOL_T3
    n_pairs = 0
    for i in range(3):
        for j in range(i + 1, 3):
            ki, kj = keys[i], keys[j]
            if abs(a_o[ki] - a_o[kj]) / a_o[ki] > 4 * tolerances.TOL_T3:
                n_pairs += 1
                assert np.sign(a_m[ki] - a_m[kj]) == np.sign(a_o[ki] - a_o[kj])
    assert n_pairs == 3                                              # all three pairs are resolvable, so all three ordering checks ran
    print("V2-T3b a_oracle(rho lo/mid/hi) =", [round(a_o[k], 5) for k in keys], "(non-monotone: mid is the best balance)")


@lru_cache(maxsize=None)
def _impl_fold_case(R, key):
    """V2-T3e: implementation derivs, continuation in V WITHOUT the stability test -> V_fold_impl."""
    p0, _ = pc.make_params()
    pp, PP = pc.make_params({**OPEN, "roll_dist_f": _rho(p0, key)})
    return pc.impl_v_max(R, pp, PP, pc.t3_gear(pp, R), stability=False)


@pytest.mark.parametrize("R,key", CASES, ids=[_case_id(c) for c in CASES])
def test_V2_T3e_impl_fold_vs_closed_form(R, key, p):
    """V2-T3e (r7): the implementation's fold limit a_fold_impl = V_fold_impl^2 / R (same continuation / bisection as V2-T3 but feasibility
    without the stability test; implementation derivs) vs the V2-T3c closed form a*: two-sided |a_fold_impl - a*| / a* < TOL-T3C, 9 cells."""
    imp = _impl_fold_case(R, key)
    pp = oracle.t3_params({"roll_dist_f": _rho(p, key)})
    a_star = oracle.closed_form_a(R, pp)["a_star"]
    a_fold = imp["a_max"]
    rel = (a_fold - a_star) / a_star
    print(f"V2-T3e R={R:.0f} rho={_rho(p, key):.2f}: a_fold_impl={a_fold:.6f} a*={a_star:.6f} rel={rel:+.3e} "
          f"limit={imp['limit']} width={imp['width']:.1e}")
    assert imp["width"] < tolerances.THR_T3_WIDTH
    assert imp["limit"] in ("no_root", "delta_max", "F_range")        # never 'unstable': stability is not tested here
    assert abs(rel) < tolerances.TOL_T3C


@pytest.mark.parametrize("R,key", CASES, ids=[_case_id(c) for c in CASES])
def test_V2_T3c_closed_form_cross_check(R, key, p):
    """V2-T3c (r5): closed form a* (front yaw moment, true delta, cos delta, a_y = vx r) vs the oracle limit: tyre-limit cases (limit =
    no_root) two-sided < TOL-T3C; stability-loss cases (limit = unstable) one-sided a_oracle <= a*(1 + TOL-T3C); premises asserted first."""
    orc = _oracle_case(R, key)
    pp = oracle.t3_params({"roll_dist_f": _rho(p, key)})
    cf = oracle.closed_form_a(R, pp)
    a_star, a_or = cf["a_star"], orc["a_max"]
    print(f"V2-T3c R={R:.0f} rho={_rho(p, key):.2f} limit={orc['limit']}: a_oracle={a_or:.6f} a*={a_star:.6f} "
          f"a_oracle/a*-1={a_or / a_star - 1:+.3e} F_r/2/min(lim)={cf['inner']['Fr_half_over_minlim']:.3f} "
          f"Phi(10)={cf['Phi_lo']:.4f} Phi(19)={cf['Phi_hi']:.4f}")
    assert cf["Phi_lo"] < 1 < cf["Phi_hi"]                           # the root is bracketed
    assert cf["grid_increasing"]                                     # Phi strictly increasing on the 0.1 grid of [10, 19]
    assert cf["converged_grid"]                                      # inner fixed point converged on every grid point
    assert cf["premise_ok"]                                          # F_r/2 <= min(lim_RL, lim_RR) and F_r <= F_eng
    assert orc["limit"] in ("no_root", "unstable")                   # (iii): delta_max / F_range are not asserted here
    if orc["limit"] == "no_root":
        assert abs(a_star - a_or) / a_or < tolerances.TOL_T3C
    else:
        assert a_or / a_star - 1 <= tolerances.TOL_T3C


@pytest.mark.parametrize("R,key", CASES, ids=[_case_id(c) for c in CASES])
def test_V2_T3d_closed_loop_smoke(R, key, p):
    """V2-T3d (r6): v1-style closed-loop controller (radial + heading PI steering, speed PI) on a circle of radius R, 14 bisections on the
    target speed: (i) a_hold >= THR-T3S-LO a_oracle (9 cells); (ii) limit = no_root (5 cells): a_hold <= a_oracle (1 + THR-T3S-HI);
    (iii) limit = unstable (4 cells): a_hold <= a* (1 + THR-T3D-UNST), a* = the V2-T3c closed form.  A smoke check, not a precision test."""
    orc = _oracle_case(R, key)
    pp, PP = pc.make_params({**OPEN, "roll_dist_f": _rho(p, key)})
    k = pc.t3_gear(pp, R)
    v_an = math.sqrt(orc["a_max"] * R)

    def holds(v_t):
        run = pc.circle_hold_run(pp, PP, R, v_t, k)
        ok = run["finite"] and float(np.max(np.abs(run["rad"]))) < tolerances.THR_T3D_HOLD_RAD and float(np.max(np.abs(run["verr"]))) < tolerances.THR_T3D_HOLD_V
        return bool(ok), float(np.mean(run["ay"]))
    lo, hi = 0.7 * v_an, 1.3 * v_an
    ok_lo, a_lo = holds(lo)
    assert ok_lo                                                       # the controller holds the circle at 0.7 v*
    for _ in range(N_BISECT):
        mid = 0.5 * (lo + hi)
        ok, a = holds(mid)
        if ok:
            lo, a_lo = mid, a
        else:
            hi = mid
    ratio = a_lo / orc["a_max"]
    print(f"V2-T3d R={R:.0f} rho={_rho(p, key):.2f}: a_hold={a_lo:.5f} a_oracle={orc['a_max']:.5f} ratio={ratio:.5f}")
    assert orc["limit"] in ("no_root", "unstable")
    assert a_lo / orc["a_max"] >= tolerances.THR_T3S_LO                          # (i) all nine cells
    if orc["limit"] == "no_root":                                                # (ii) tyre-limit cells: original upper bound
        assert a_lo / orc["a_max"] - 1 <= tolerances.THR_T3S_HI
    else:                                                                        # (iii) stability-loss cells: bound on a* (r6)
        a_star = oracle.closed_form_a(R, oracle.t3_params({"roll_dist_f": _rho(p, key)}))["a_star"]
        print(f"V2-T3d (stability-loss cell) a_hold/a* - 1 = {a_lo / a_star - 1:+.4f}")
        assert a_lo / a_star - 1 <= tolerances.THR_T3D_UNST
