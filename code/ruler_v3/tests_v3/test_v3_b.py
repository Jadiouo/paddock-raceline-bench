"""V3-B1 ... V3-B7, V3-D5a/b (SDD v3 s6.3, s6.1).  Roll subsystem of the body model (R7b):  I_xs phi'' + c phi' + k phi = m h_phi a_y + h_phi N_s phi - I_xs phi_road''
Tolerances: docs/v3_thresholds.json T-13.  The roll subsystem is isolated by a tyre-free body (mu0 = 0) whose held a_y is imposed."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

import ruler_v2.params as p2
import ruler_v3.params as p3
import ruler_v3.vehicle as v3
from ruler_v3.tests_v3.helpers3 import G, const_road, lossless_params, run_ay, wheel

ROOT = Path(__file__).resolve().parents[2]
T13 = json.load(open(ROOT / "docs" / "v3_thresholds.json"))["T-13"]


def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)


def body_params(**over):
    o = dict(flat=False, dyn_body=True, mu0_f=0.0, mu0_r=0.0)
    o.update(over)
    p = lossless_params(**o)
    P = p3.params_array(p)
    d = dict(m=p["m"], k=P[p3.P_KPHI], c=P[p3.P_CPHI], I=P[p3.P_IXS], hphi=P[p3.P_HPHI], p=p, P=P)
    return d


def second_order(d, ay, Ns):
    ke = d["k"] - d["hphi"] * Ns
    wn = math.sqrt(ke / d["I"])
    zeta = d["c"] / (2.0 * math.sqrt(ke * d["I"]))
    phi_ss = d["m"] * d["hphi"] * ay / ke
    return ke, wn, zeta, phi_ss


# ------------------------------------------------------------------------------------------------------------------ B1
def test_V3_B1_step_response_closed_form():
    d = body_params()
    ay = 6.0
    Ns = d["m"] * G
    ke, wn, zeta, phi_ss = second_order(d, ay, Ns)
    assert 0.0 < zeta < 1.0
    wd = wn * math.sqrt(1.0 - zeta ** 2)
    sig = zeta * wn
    E = const_road()
    (_, RS, hist) = (None, None, None)
    st, RS, hist = run_ay(d["P"], (0.0, 0.0, 0.0, 40.0, 0.0, 0.0), E, 2000, ay, record=True)
    for t, pb, pd in hist[99::100]:
        ref = phi_ss * (1.0 - math.exp(-sig * t) * (math.cos(wd * t) + sig / wd * math.sin(wd * t)))
        refd = phi_ss * math.exp(-sig * t) * (wn ** 2 / wd) * math.sin(wd * t)
        assert abs(pb - ref) <= T13["B1"] * abs(phi_ss)
        assert abs(pd - refd) <= T13["B1"] * abs(phi_ss) * wn
    # steady state, natural frequency (damped period from successive peaks), overshoot at the analytic peak time
    assert abs(hist[-1][1] - phi_ss) <= T13["B1"] * abs(phi_ss)
    tp = math.pi / wd
    n_full = int(tp / 1e-3)
    st1, RS1, _ = run_ay(d["P"], (0.0, 0.0, 0.0, 40.0, 0.0, 0.0), E, n_full, ay)
    rest = tp - n_full * 1e-3
    st2, RS2, _ = run_ay(d["P"], st1, E, 1, ay, rs0=tuple(RS1), h=rest)
    assert abs(RS2[3] - phi_ss * (1.0 + math.exp(-math.pi * zeta / math.sqrt(1.0 - zeta ** 2)))) <= T13["B1"] * abs(phi_ss)
    assert abs(RS2[4]) <= T13["B1"] * abs(phi_ss) * wn                           # peak: velocity zero
    # the settled value of the phi_b'' equation: k_e phi_ss = m h_phi a_y
    assert rel(ke * phi_ss, d["m"] * d["hphi"] * ay) <= T13["B1"]


# ------------------------------------------------------------------------------------------------------------------ B2
def test_V3_B2_longitudinal_transfer_with_Ns():
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    m, lf, lr, h, ba = p["m"], p["lf"], p["lr"], p["h"], p["b_aero"]
    L = lf + lr
    # N_s = m g: same bytes as the v2 expression
    out = wheel(P, 30.0, 0.0, 0.0, -3.0, 0.0, const_road())
    v2 = m * G * lr / L - m * (-3.0) * h / L + ba * 0.0
    assert np.array([out[v3.O_FZF]]).tobytes() == np.array([v2]).tobytes()
    # N_s != m g: m g -> N_s, everything else unchanged
    for kv in (1.0 / 300.0, -1.0 / 2000.0):
        out = wheel(P, 35.0, 0.0, 0.0, 2.0, 0.0, const_road(kv=kv))
        Ns = m * (G + 35.0 ** 2 * kv)
        assert rel(out[v3.O_FZF], Ns * lr / L - m * 2.0 * h / L) <= 1e-12
        assert rel(out[v3.O_FZR], Ns * lf / L + m * 2.0 * h / L) <= 1e-12


# ------------------------------------------------------------------------------------------------------------------ B3
def test_V3_B3_load_conservation_with_body_state():
    d = body_params()
    p = lossless_params(flat=False, dyn_body=True)
    P = p3.params_array(p)
    rng = np.random.default_rng(3)
    used = 0
    for _ in range(500):
        kv = rng.uniform(-2e-4, 2e-3)
        vx = rng.uniform(15, 60)
        out = wheel(P, vx, rng.uniform(-2, 2), 0.1, rng.uniform(-6, 6), rng.uniform(-8, 8), const_road(kv=kv, phi=rng.uniform(-.1, .1)),
                    phib=rng.uniform(-0.04, 0.04), phibd=rng.uniform(-0.5, 0.5))
        Fz = out[v3.O_FZ:v3.O_FZ + 4]
        if Fz.min() <= 0.0 or out[v3.O_FZF] <= 0 or out[v3.O_FZR] <= 0:
            continue
        used += 1
        Ns = p["m"] * (G * 1.0 * 1.0 + 0.0)
        # recompute N_s from the same road
        E = const_road(kv=kv)
        assert abs(Fz.sum() - (out[v3.O_FZF] + out[v3.O_FZR])) <= T13["B3"] * Fz.sum()
    assert used > 300
    # explicit: sum Fz = N_s + F_down
    vx = 40.0
    out = wheel(P, vx, 0.0, 0.0, 1.0, 3.0, const_road(kv=1.0 / 500.0, phi=0.05), phib=0.03, phibd=0.2)
    cphi = math.cos(0.05)
    kn = (1.0 / 500.0) * cphi
    Ns = p["m"] * (G * cphi + vx * vx * kn)
    Fd = 0.5 * p["rho"] * p["ClA"] * vx * vx
    assert abs(out[v3.O_FZ:v3.O_FZ + 4].sum() - (Ns + Fd)) <= T13["B3"] * (Ns + Fd)


# ------------------------------------------------------------------------------------------------------------------ B4
def test_V3_B4_roll_moment_identity():
    d = body_params()
    p, P = d["p"], d["P"]
    m, lf, lr, h = p["m"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    h_ra = (lr * p["h_rf"] + lf * p["h_rr"]) / L
    assert abs(d["hphi"] + h_ra - h) <= 1e-15
    E = const_road(kv=1.0 / 800.0, phi=0.02)
    rng = np.random.default_rng(4)
    for _ in range(200):
        vx, ay, ax = rng.uniform(15, 60), rng.uniform(-8, 8), rng.uniform(-5, 5)
        pb, pd = rng.uniform(-0.04, 0.04), rng.uniform(-0.4, 0.4)
        T3 = np.zeros(v3.N_T3)
        T3[v3.T_PHIB], T3[v3.T_PHIBD] = pb, pd
        v3.road_at(E[0], E[1], E[2], E[3], 0.0, T3)
        T3[v3.T_D2PHI] = rng.uniform(-1e-5, 1e-5)
        T3[v3.T_DPHI] = rng.uniform(-1e-3, 1e-3)
        out = np.zeros(v3.N_OUT)
        dd = v3._derivs(0.0, vx, 0.0, 0.0, 0.0, 0.0, ax, ay, 1, 0, P, T3, out)
        phidd = dd[12]
        phr = vx * vx * T3[v3.T_D2PHI] + ax * T3[v3.T_DPHI]
        Ns = m * (G * T3[v3.T_CMU] * T3[v3.T_CPHI] + vx * vx * T3[v3.T_KN])
        lhs = out[v3.O_DFF] * p["t_f"] + out[v3.O_DFR] * p["t_r"]
        rhs = m * ay * h + d["hphi"] * Ns * pb - d["I"] * (phidd + phr)
        assert abs(lhs - rhs) <= T13["B4"] * max(abs(rhs), 1.0)
        assert lhs != 0.0
    # rigid limit: phi_b = 0, phi_b' = 0 -> m a_y h_ra + rho-weighted m a_y h_phi (= v2 I2)
    T3 = np.zeros(v3.N_T3)
    T3[v3.T_CMU] = T3[v3.T_CPHI] = 1.0
    out = np.zeros(v3.N_OUT)
    v3._derivs(0.0, 30.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4.0, 1, 0, P, T3, out)
    lhs = out[v3.O_DFF] * p["t_f"] + out[v3.O_DFR] * p["t_r"]
    assert abs(lhs - (m * 4.0 * h_ra)) <= T13["B4"] * (m * 4.0 * h_ra)       # M_el = 0: only the geometric part


# ------------------------------------------------------------------------------------------------------------------ B5
def test_V3_B5_energy():
    for zeta in (0.0, 0.7):
        d = body_params(roll_damping_ratio=zeta)
        ke, wn, z_, _ = second_order(d, 0.0, d["m"] * G)
        pb0 = 0.03
        T = 2.0 * math.pi / wn * 10.0 if zeta == 0.0 else 1.0
        n = int(T / 1e-3)
        st, RS, hist = run_ay(d["P"], (0.0, 0.0, 0.0, 30.0, 0.0, 0.0), const_road(), n, 0.0, rs0=(0.0, 0.0, 0.0, pb0, 0.0), record=True)
        t = np.concatenate([[0.0], hist[:, 0]])
        pb = np.concatenate([[pb0], hist[:, 1]])
        pd = np.concatenate([[0.0], hist[:, 2]])
        En = 0.5 * d["I"] * pd ** 2 + 0.5 * ke * pb ** 2
        if zeta == 0.0:
            assert (En.max() - En.min()) / En[0] <= T13["B5_drift"]
        else:
            diss = np.sum(0.5 * (d["c"] * pd[1:] ** 2 + d["c"] * pd[:-1] ** 2) * np.diff(t))
            assert (En[0] - En[-1]) >= T13["B5_dissipation_min"]
            assert abs((En[0] - En[-1]) - diss) <= 1e-4 * En[0]                 # trapezoid dissipation integral (O(h^2) quadrature error)
            assert np.all(np.diff(En) <= 1e-9 * En[0])                          # monotone decay


# ------------------------------------------------------------------------------------------------------------------ B6
@pytest.mark.parametrize("kv", [1.0 / 300.0, 0.0, -1.0 / 3000.0])
def test_V3_B6_steady_transfer_factor(kv):
    d = body_params()
    p, P = d["p"], d["P"]
    m, lf, lr, h = p["m"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    ay, vx = 5.0, 40.0
    E = const_road(kv=kv)
    st, RS, _ = run_ay(P, (0.0, 0.0, 0.0, vx, 0.0, 0.0), E, 3000, ay)
    out = wheel(P, vx, 0.0, 0.0, 0.0, ay, E, phib=RS[3], phibd=RS[4])
    Ns = m * (G + vx * vx * kv)
    fac = 1.0 / (1.0 - d["hphi"] * Ns / d["k"])
    Mel = d["m"] * d["hphi"] * ay * fac
    rf = p["roll_dist_f"]
    dFf = rf * Mel / p["t_f"] + (lr / L) * m * ay * p["h_rf"] / p["t_f"]
    dFr = (1 - rf) * Mel / p["t_r"] + (lf / L) * m * ay * p["h_rr"] / p["t_r"]
    assert rel(out[v3.O_DFF], dFf) <= T13["B6"] and rel(out[v3.O_DFR], dFr) <= T13["B6"]
    v2_dFf = m * ay * (rf * d["hphi"] + (lr / L) * p["h_rf"]) / p["t_f"]
    assert (out[v3.O_DFF] - v2_dFf) * (fac - 1.0) >= 0.0           # compression (fac > 1) raises the transfer, crest lowers it


# ------------------------------------------------------------------------------------------------------------------ B7
def test_V3_B7_road_forcing_matches_independent_ode():
    d = body_params(gravity=False)           # gravity components off: the banked road would otherwise also push the tyre-free body sideways (v changes)
    m, k, c, I, hphi = d["m"], d["k"], d["c"], d["I"], d["hphi"]
    N, ds = 10000, 0.1                      # fine table: the road forcing phi'' is a 3-point difference, linearly interpolated
    L = N * ds
    s = np.arange(N) * ds
    A, lam = 0.12, 100.0
    kw = 2.0 * math.pi / lam
    from ruler_v3.road import road_table
    phi = A * np.sin(kw * s)
    E = (road_table(np.zeros(N), np.zeros(N), phi, np.zeros(N), ds), ds, N, L)
    v = 30.0
    T = 3.0
    n = int(T / 1e-3)
    st, RS, hist = run_ay(d["P"], (0.0, 0.0, 0.0, v, 0.0, 0.0), E, n, 0.0, record=True)

    def f(t, y):                                  # y = [phi_b, phi_b'];  road phi(s) = A sin(kw s), s = v t cos(mu=0)
        sp = v * t
        phr = v * v * (-A * kw * kw * math.sin(kw * sp))
        Ns = m * G * math.cos(A * math.sin(kw * sp))
        return np.array([y[1], (-k * y[0] - c * y[1] + hphi * Ns * y[0] - I * phr) / I])
    y = np.zeros(2)
    h = 1e-4
    t = 0.0
    ref = {}
    for i in range(int(T / h)):
        k1 = f(t, y); k2 = f(t + h / 2, y + h / 2 * k1); k3 = f(t + h / 2, y + h / 2 * k2); k4 = f(t + h, y + h * k3)
        y = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += h
        if (i + 1) % 10 == 0:
            ref[round(t, 6)] = y.copy()
    scale = max(abs(r_[0]) for r_ in ref.values())
    assert scale > 1e-4                                        # the forcing really excites the body
    for tt, pb, pd in hist[99::100]:
        r_ = ref[round(tt, 6)]
        assert abs(pb - r_[0]) <= T13["B7"] * scale


# ------------------------------------------------------------------------------------------------------------------ D5
def _k_to_gradient(d, k_target):
    Gr = d["m"] * d["hphi"] / (k_target - d["m"] * G * d["hphi"])           # rad per (m/s^2)
    return Gr * G * 180.0 / math.pi


@pytest.mark.parametrize("gravity_roll", [False, True])
def test_V3_D5_stiff_limit_vs_v2(gravity_roll):
    """k_phi = 2e5 I_xs (omega_n h = 0.447, inside RK4 stability), zeta = 0.7, a_y step, 0.1 s.
    D5a (gravity_roll off): load transfer equals the v2 quasi-static formula (rel <= 1e-6).
    D5b (gravity_roll on): equals the s3.5 closed form with the factor 1/(1 - h_phi N_s / k_phi)."""
    d0 = body_params()
    I = d0["I"]
    ktarget = 2.0e5 * I
    d = body_params(roll_gradient_deg_per_g=_k_to_gradient(d0, ktarget), gravity_roll=gravity_roll)
    assert rel(d["k"], ktarget) <= 1e-12
    p, P = d["p"], d["P"]
    m, lf, lr, h = p["m"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    ay, vx = 7.0, 40.0
    E = const_road()
    st, RS, _ = run_ay(P, (0.0, 0.0, 0.0, vx, 0.0, 0.0), E, 100, ay)
    out = wheel(P, vx, 0.0, 0.0, 0.0, ay, E, phib=RS[3], phibd=RS[4])
    rf = p["roll_dist_f"]
    v2_dFf = m * ay * (rf * d["hphi"] + (lr / L) * p["h_rf"]) / p["t_f"]
    v2_dFr = m * ay * ((1 - rf) * d["hphi"] + (lf / L) * p["h_rr"]) / p["t_r"]
    if not gravity_roll:
        assert rel(out[v3.O_DFF], v2_dFf) <= T13["D5a"] and rel(out[v3.O_DFR], v2_dFr) <= T13["D5a"]
    else:
        Ns = m * G
        fac = 1.0 / (1.0 - d["hphi"] * Ns / d["k"])
        Mel = m * d["hphi"] * ay * fac
        dFf = rf * Mel / p["t_f"] + (lr / L) * m * ay * p["h_rf"] / p["t_f"]
        assert rel(out[v3.O_DFF], dFf) <= T13["D5b"]
        assert abs(out[v3.O_DFF] - v2_dFf) / v2_dFf < 1e-3        # printed (not asserted tight) in the spec: ~ h_phi N_s / k_phi = 5e-5


# ------------------------------------------------------------------------------------------------------------------ parameters
def test_V3_B_derived_parameters_match_spec_formulas():
    """k_phi = m h_phi / G + m g h_phi, c = 2 zeta sqrt(k I), I_xs = m r_gx^2, h_phi = h - h_ra  (SDD v3 s3.5, s3.6), computed independently."""
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    m, g = p["m"], p["g"]
    L = p["lf"] + p["lr"]
    hphi = p["h"] - (p["lr"] * p["h_rf"] + p["lf"] * p["h_rr"]) / L
    Gr = 1.2 * math.pi / 180.0 / g
    k = m * hphi / Gr + m * g * hphi
    I = m * 0.5913 ** 2
    assert rel(P[p3.P_HPHI], hphi) <= 1e-12 and rel(P[p3.P_KPHI], k) <= 1e-12 and rel(P[p3.P_IXS], I) <= 1e-12
    assert rel(P[p3.P_CPHI], 2.0 * 0.7 * math.sqrt(k * I)) <= 1e-12
    assert abs(P[p3.P_IXS] - 500.0) < 0.05                    # the SDD value I_xs = 500 kg m^2
    # steady roll gradient implied by k: phi / a_y = 1.2 deg/g  (before the gravity term)
    assert rel(p["m"] * hphi / (P[p3.P_KPHI] - m * g * hphi) * g, 1.2 * math.pi / 180.0) <= 1e-12


# ------------------------------------------------------------------------------------------------------------------ B7 on a slope, with v_dot
def test_V3_B7_road_forcing_on_slope_with_longitudinal_term():
    d = body_params(gravity=False)
    m, k, c, I, hphi = d["m"], d["k"], d["c"], d["I"], d["hphi"]
    mu = 0.1
    N, ds = 10000, 0.1
    L = N * ds
    s = np.arange(N) * ds
    A, lam = 0.1, 100.0
    kw = 2.0 * math.pi / lam
    from ruler_v3.road import road_table
    phi = A * np.sin(kw * s)
    E = (road_table(np.zeros(N), mu * np.ones(N), phi, np.zeros(N), ds), ds, N, L)
    v, axh = 30.0, 3.0                                     # held a_x (the kernel uses it as v_dot in the road forcing)
    T = 3.0
    n = int(T / 1e-3)
    st, RS, hist = run_ay(d["P"], (0.0, 0.0, 0.0, v, 0.0, 0.0), E, n, 0.0, ax=axh, record=True)
    cm = math.cos(mu)

    def f(t, y):                                           # s_planar = v cos(mu) t;  d/dl = cos(mu) d/ds
        sp = v * cm * t
        phi_l = cm * A * kw * math.cos(kw * sp)
        phi_ll = cm * cm * (-A * kw * kw * math.sin(kw * sp))
        phr = v * v * phi_ll + axh * phi_l
        Ns = m * G * cm * math.cos(A * math.sin(kw * sp))
        return np.array([y[1], (-k * y[0] - c * y[1] + hphi * Ns * y[0] - I * phr) / I])
    y = np.zeros(2)
    h = 1e-4
    t = 0.0
    ref = {}
    for i in range(int(T / h)):
        k1 = f(t, y); k2 = f(t + h / 2, y + h / 2 * k1); k3 = f(t + h / 2, y + h / 2 * k2); k4 = f(t + h, y + h * k3)
        y = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += h
        if (i + 1) % 10 == 0:
            ref[round(t, 6)] = y.copy()
    scale = max(abs(r_[0]) for r_ in ref.values())
    assert scale > 1e-4
    for tt, pb, pd in hist[99::100]:
        assert abs(pb - ref[round(tt, 6)][0]) <= T13["B7"] * scale


# ------------------------------------------------------------------------------------------------------------------ simulator persistence
def test_V3_B_simulator_carries_roll_state_between_steps():
    import ruler_v3.sim as s3
    import ruler_v3.track as t3
    from ruler_v2.controllers.reference import ReferenceController
    tr = t3.load_track("silverstone")
    ctrl = ReferenceController("silverstone")
    for over, expect_nonzero in (({"dyn_body": True}, True), ({"dyn_body": False}, False), ({"dyn_body": True, "flat": True}, False)):
        sim = s3.Simulator(tr, p3.load_params(over))
        peak = 0.0
        for _ in range(900):                                 # 18 s: through the first corners
            d, F, gear = ctrl.act(sim.obs())
            sim.step(d, F, gear)
            peak = max(peak, abs(float(sim.S[s3.S_PHIB])))
            if sim.finished:
                break
        if expect_nonzero:
            assert 1e-3 < peak < 0.2                         # a few degrees at most
        else:
            assert peak == 0.0


def test_V3_B_inner_outer_side_follows_the_transfer_sign():
    """During a transient M_el (state) may be opposite to a_y: the loaded side is the one the TRANSFER pushes load onto, not the sign of a_y."""
    d = body_params()
    P = d["P"]
    for ay, pb in ((2.0, -0.02), (-2.0, 0.02), (4.0, 0.015), (-4.0, -0.015)):
        out = wheel(P, 40.0, 0.0, 0.0, 0.0, ay, const_road(), phib=pb, phibd=0.0)
        Fz = out[v3.O_FZ:v3.O_FZ + 4]
        dFf, dFr = out[v3.O_DFF], out[v3.O_DFR]
        assert abs(dFf) > 100.0 and abs(dFr) > 100.0
        # FL = Fz_axle/2 - dF, FR = Fz_axle/2 + dF  (dF >= 0 lifts the left wheel: inner for a left turn) as long as nothing is clamped
        assert Fz[0] - Fz[1] == pytest.approx(-2.0 * dFf, rel=1e-12) and Fz[2] - Fz[3] == pytest.approx(-2.0 * dFr, rel=1e-12)
        assert np.sign(Fz[1] - Fz[0]) == np.sign(dFf)
    # opposite signs on the two axles (front dominated by the elastic moment, rear by the geometric part): each axle uses its own sign
    out = wheel(P, 40.0, 0.0, 0.0, 0.0, 10.0, const_road(), phib=-1000.0 / d["k"], phibd=0.0)
    Fz = out[v3.O_FZ:v3.O_FZ + 4]
    assert out[v3.O_DFF] < 0.0 < out[v3.O_DFR]
    assert Fz[0] > Fz[1] and Fz[2] < Fz[3]
    # v2 path unchanged: the side follows a_y
    pv = p3.params_array(lossless_params(flat=False, dyn_body=False))
    out = wheel(pv, 40.0, 0.0, 0.0, 0.0, 3.0, const_road())
    assert out[v3.O_FZ] < out[v3.O_FZ + 1] and out[v3.O_FZ + 2] < out[v3.O_FZ + 3]
