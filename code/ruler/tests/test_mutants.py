"""Tests written to kill specific mutants of the vehicle model and the §4.5 validity checks.
Expected values are derived from params/gt3.yaml with an independent, straightforward numpy/math
re-implementation of SDD §4.2 written from the SDD text (ref_derivs)."""
import math

import numpy as np
import pytest

from ruler import params as prm, sim as simmod, track as trk, vehicle as veh
from ruler.tests.helpers import TeleSim


# --------------------------------------------------------------------------------------------
# independent re-implementation of SDD §4.2 (no clamps needed in the sampled region)
# --------------------------------------------------------------------------------------------
def ref_derivs(p, psi, vx, vy, r, delta, Fx_cmd, ax_prev):
    m, Iz, lf, lr, h = p["m"], p["Iz"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    a_f = delta - math.atan2(vy + lf * r, vx)
    a_r = -math.atan2(vy - lr * r, vx)
    F_drag = 0.5 * p["rho"] * p["CdA"] * vx ** 2
    F_down = 0.5 * p["rho"] * p["ClA"] * vx ** 2
    Fz_f = m * p["g"] * lr / L - m * ax_prev * h / L + p["b_aero"] * F_down
    Fz_r = m * p["g"] * lf / L + m * ax_prev * h / L + (1 - p["b_aero"]) * F_down
    if Fx_cmd >= 0:
        Fx_r, Fx_f = min(Fx_cmd, p["P_max"] / vx), 0.0
    else:
        Fx_f, Fx_r = p["beta_brake"] * Fx_cmd, (1 - p["beta_brake"]) * Fx_cmd
    mu = lambda Fz: p["mu0"] * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])

    def axle(Fz, alpha, B, C, E, Fx):
        lim = mu(Fz) * Fz
        Fx = max(-lim, min(lim, Fx))
        Fy0 = lim * math.sin(C * math.atan(B * alpha - E * (B * alpha - math.atan(B * alpha))))
        return Fx, Fy0 * math.sqrt(1 - (Fx / lim) ** 2)

    Fx_f, Fy_f = axle(Fz_f, a_f, p["B_f"], p["C_f"], p["E_f"], Fx_f)
    Fx_r, Fy_r = axle(Fz_r, a_r, p["B_r"], p["C_r"], p["E_r"], Fx_r)
    sumFx = Fx_f * math.cos(delta) - Fy_f * math.sin(delta) + Fx_r - F_drag - p["F_roll"]
    vxd = sumFx / m + vy * r
    vyd = (Fx_f * math.sin(delta) + Fy_f * math.cos(delta) + Fy_r) / m - vx * r
    rd = (lf * (Fx_f * math.sin(delta) + Fy_f * math.cos(delta)) - lr * Fy_r) / Iz
    return (vx * math.cos(psi) - vy * math.sin(psi), vx * math.sin(psi) + vy * math.cos(psi), r,
            vxd, vyd, rd, sumFx / m)


def test_derivatives_match_independent_sdd_implementation(p, P):
    """One-step derivative comparison at random states/inputs pins every term of §4.2: ellipse
    (front/rear), clip, beta split, b_aero split, Fy_f sin(d) in x, Fx_f sin(d) in y and yaw, ..."""
    rng = np.random.default_rng(2024)
    worst = 0.0
    n_brake_steer = 0
    for _ in range(1500):
        psi = rng.uniform(-3, 3)
        vx = rng.uniform(8, 80)
        vy = rng.uniform(-6, 6)
        r = rng.uniform(-0.7, 0.7)
        delta = rng.uniform(-p["delta_max"], p["delta_max"])
        Fx = rng.uniform(-p["Fb_max"], p["Fd_max"])
        ax_prev = rng.uniform(-14, 10)
        got = veh.derivs(psi, vx, vy, r, delta, Fx, ax_prev, P)
        exp = ref_derivs(p, psi, vx, vy, r, delta, Fx, ax_prev)
        for g, e in zip(got, exp):
            worst = max(worst, abs(g - e) / (1.0 + abs(e)))
        n_brake_steer += (Fx < -5000 and abs(delta) > 0.1)
    assert n_brake_steer > 100
    assert worst < 1e-9, worst


def test_each_term_matters_at_the_sampled_points(p, P):
    """Sanity of the test itself: a model with any one term dropped differs from the reference by >1e-3
    at some sampled point (so the comparison above is able to see each term)."""
    rng = np.random.default_rng(7)
    seen = dict(sinx=0.0, sinyaw=0.0, beta=0.0, baero=0.0)
    for _ in range(400):
        psi, vx, vy, r = 0.3, rng.uniform(15, 70), rng.uniform(-4, 4), rng.uniform(-0.5, 0.5)
        delta, Fx, ax = rng.uniform(-0.3, 0.3), rng.uniform(-30000, -2000), rng.uniform(-12, 0)
        e = ref_derivs(p, psi, vx, vy, r, delta, Fx, ax)
        # drop Fy_f sin(d) in x: change = Fy_f sin(d)/m  (use axle forces of the model)
        Fxf, Fyf, Fxr, Fyr, *_ = veh.axle_forces(vx, vy, r, delta, Fx, ax, P)
        seen["sinx"] = max(seen["sinx"], abs(Fyf * math.sin(delta)) / p["m"])
        seen["sinyaw"] = max(seen["sinyaw"], abs(p["lf"] * Fxf * math.sin(delta)) / p["Iz"])
        p2 = dict(p, beta_brake=1 - p["beta_brake"])
        seen["beta"] = max(seen["beta"], abs(ref_derivs(p2, psi, vx, vy, r, delta, Fx, ax)[3] - e[3]))
        p3 = dict(p, b_aero=1 - p["b_aero"])
        seen["baero"] = max(seen["baero"], abs(ref_derivs(p3, psi, vx, vy, r, delta, Fx, ax)[4] - e[4]))
    assert all(v > 1e-3 for v in seen.values()), seen


def test_friction_ellipse_zeroes_lateral_force_when_axle_saturated_longitudinally(p, P):
    """Hard braking demand beyond mu*Fz on an axle -> Fx clipped to +-mu Fz and Fy = 0 on that axle."""
    vx, ax = 60.0, -12.0
    Fxf, Fyf, Fxr, Fyr, Fzf, Fzr, mFzf, mFzr, *_ = veh.axle_forces(vx, 0.5, 0.05, 0.2, -p["Fb_max"], ax, P)
    assert Fxf == pytest.approx(-mFzf, rel=1e-12) and Fyf == pytest.approx(0.0, abs=1e-6)
    assert Fxr == pytest.approx(-mFzr, rel=1e-12) and Fyr == pytest.approx(0.0, abs=1e-6)
    # half-saturated: Fy reduced by exactly sqrt(1-q^2)
    Fxf, Fyf, *_ = veh.axle_forces(vx, 0.5, 0.05, 0.2, -0.5 * mFzf / p["beta_brake"], ax, P)
    Fxf0, Fyf0, *_ = veh.axle_forces(vx, 0.5, 0.05, 0.2, 0.0, ax, P)
    assert Fyf / Fyf0 == pytest.approx(math.sqrt(1 - 0.25), rel=1e-9)


# --------------------------------------------------------------------------------------------
# straight-line hard braking: decel bound and beta split
# --------------------------------------------------------------------------------------------
def _brake_steady_ax(p, vx, Fcmd):
    """Fixed point of a_x for straight braking with command Fcmd < 0 at speed vx (analytic, from
    params): axle demand = beta*F / (1-beta)*F, capacity mu(Fz) Fz, Fz with the transfer of a_x."""
    L = p["lf"] + p["lr"]
    m = p["m"]
    drag = 0.5 * p["rho"] * p["CdA"] * vx ** 2
    down = 0.5 * p["rho"] * p["ClA"] * vx ** 2
    mu = lambda Fz: p["mu0"] * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])
    ax = 0.0
    for _ in range(200):
        Fzf = m * p["g"] * p["lr"] / L - m * ax * p["h"] / L + p["b_aero"] * down
        Fzr = m * p["g"] * p["lf"] / L + m * ax * p["h"] / L + (1 - p["b_aero"]) * down
        Ff = min(p["beta_brake"] * -Fcmd, mu(Fzf) * Fzf)
        Fr = min((1 - p["beta_brake"]) * -Fcmd, mu(Fzr) * Fzr)
        ax = (-(Ff + Fr) - drag - p["F_roll"]) / m
    return ax, Ff, Fr, mu(Fzf) * Fzf, mu(Fzr) * Fzr


@pytest.mark.parametrize("frac", [1.0, 0.9, 0.75, 0.7, 0.6])
def test_straight_braking_decel_bound_and_beta_split(p, P, frac):
    """Straight-line braking at 60 m/s with command -frac*Fb_max.  Expected a_x from the SDD text:
    each axle delivers min(beta-share of the command, mu(Fz) Fz) with Fz including the load transfer
    of a_x itself (fixed point); at full command both axles saturate and
    decel = (mu_f Fz_f + mu_r Fz_r + F_drag + F_roll)/m.  The swapped split (beta <-> 1-beta) gives a
    clearly different value (rear overloaded first)."""
    vx = 60.0
    Fcmd = -frac * p["Fb_max"]
    ax_an, Ff, Fr, capf, capr = _brake_steady_ax(p, vx, Fcmd)
    if frac >= 0.9:
        assert Ff == pytest.approx(capf, rel=2e-3) and Fr == pytest.approx(capr, rel=2e-3)
    if frac == 1.0:
        bound = (capf + capr + 0.5 * p["rho"] * p["CdA"] * vx ** 2 + p["F_roll"]) / p["m"]
        assert -ax_an == pytest.approx(bound, rel=1e-12)
    x, ax = veh.rollout_const(np.array([0, 0, 0, vx, 0, 0.0]), 0.0, Fcmd, 0.02, 1e-3, P)
    ax_ref = _brake_steady_ax(p, x[3], Fcmd)[0]          # analytic at the speed actually reached
    assert ax == pytest.approx(ax_ref, rel=2e-3)
    ax_sw = _brake_steady_ax(dict(p, beta_brake=1 - p["beta_brake"]), x[3], Fcmd)[0]
    assert abs(ax - ax_sw) > 0.2


# --------------------------------------------------------------------------------------------
# validity rules of §4.5
# --------------------------------------------------------------------------------------------
def test_right_hand_off_track(suzuka, p):
    sim = TeleSim(suzuka, p)
    while not sim.finished:
        o = sim.obs()
        sim.step(max(-0.25, o["delta_prev"] - 0.01), 0.0)
    res = sim.result()
    assert res["reason"] == "off_track" and sim.S[simmod.S_N] < 0.0 and res["min_margin"] < 0.0


def _circle_track(wL, wR, R=300.0):
    N = int(math.ceil(2 * math.pi * R))
    ds = 2 * math.pi * R / N
    ang = np.arange(N) * ds / R
    arrays = dict(s=np.arange(N) * ds, x=R * np.sin(ang), y=R * (1 - np.cos(ang)), theta=ang.copy(),
                  kappa=np.full(N, 1.0 / R), wL=np.full(N, wL), wR=np.full(N, wR))
    return trk.Track("circle", arrays, {"length_m": 2 * math.pi * R})


def test_asymmetric_widths_left_vs_right(p):
    T = _circle_track(wL=10.0, wR=3.0)
    hw = 0.5 * p["width"]
    # right of the line by 2.5 m: allowed |n| <= 3 - hw = 1.975 -> off track
    s = simmod.Simulator(T, p, {"n_start": -2.5})
    s.step(0.0, 0.0)
    assert s.result()["reason"] == "off_track"
    assert s.result()["min_margin"] == pytest.approx(3.0 - hw - 2.5, abs=0.05)
    # left of the line by 2.5 m: allowed 10 - hw -> fine
    s = simmod.Simulator(T, p, {"n_start": 2.5})
    s.step(0.0, 0.0)
    assert s.finished is False and s.result()["min_margin"] == pytest.approx(10.0 - hw - 2.5, abs=0.05)
    # exactly at the boundary on each side (n=+-(w-hw)+-0.05)
    for n0, ok in ((-(3.0 - hw) + 0.05, True), (-(3.0 - hw) - 0.05, False),
                   ((10.0 - hw) - 0.05, True), ((10.0 - hw) + 0.05, False)):
        s = simmod.Simulator(T, p, {"n_start": n0})
        s.step(0.0, 0.0)
        assert (not s.finished) is ok, n0


def test_backward_progress_rule(suzuka, p):
    sim = TeleSim(suzuka, p)
    sim.set_pose(sim.S[simmod.S_X], sim.S[simmod.S_Y], sim.S[simmod.S_PSI] + math.pi)   # drive backwards
    while not sim.finished:
        sim.step(0.0, 0.0)
    res = sim.result()
    assert res["reason"] == "progress_backward_gt_5m", res["reason"]
    assert 4.5 < sim.S[simmod.S_SMAX] - sim.S[simmod.S_SUNW] < 5.5


@pytest.mark.parametrize("s_target", [150.0, -80.0])
def test_window_edge_rule_alone(suzuka, p, s_target):
    """A teleport along the centerline (n ~ 0, so the off-track rule cannot fire) outside the
    [-5, +50] m window is rejected by the window rule alone."""
    sim = TeleSim(suzuka, p)
    sim.step(0.0, 0.0)
    x, y, th = suzuka.pose(s_target)
    sim.set_pose(x, y, th)
    sim.step(0.0, 0.0)
    assert sim.result()["reason"] == "progress_outside_window"


@pytest.mark.parametrize("idx", [simmod.S_X, simmod.S_Y, simmod.S_PSI, simmod.S_VX, simmod.S_VY, simmod.S_R])
def test_non_finite_state_rejected(suzuka, p, idx):
    sim = TeleSim(suzuka, p)
    sim.poke(idx, np.nan)
    sim.step(0.0, 0.0)
    assert sim.result()["reason"] == "non_finite_state"
    sim = TeleSim(suzuka, p)
    sim.poke(idx, np.inf)
    sim.step(0.0, 0.0)
    assert sim.result()["reason"] == "non_finite_state"


@pytest.mark.parametrize("bad", [True, False, "0.1", None, [0.0], 10 ** 400, float("nan"), float("inf")])
def test_in_process_input_check_rejects_non_numbers(suzuka, p, bad):
    for pos in (0, 1):
        sim = simmod.Simulator(suzuka, p)
        args = [0.0, 0.0]
        args[pos] = bad
        sim.step(*args)
        assert sim.result()["reason"] == "malformed_output"
