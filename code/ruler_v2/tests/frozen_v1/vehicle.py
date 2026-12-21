"""Dynamic single-track vehicle model, rear-wheel drive (SDD §4.2).

State  x = [X, Y, psi, vx, vy, r]  (vx, vy in the body frame),
input  u = [delta, Fx_cmd].  Every equation below carries a comment
"SDD §4.2 <equation name>" so it can be mapped line-by-line to the SDD.

Conventions / decisions (documented, see also ruler/sim.py):
  * a_x used for longitudinal load transfer is the PREVIOUS integration step's
    CG longitudinal acceleration in the body frame, a_x = vx_dot - vy*r
    (= sum of body-x forces / m).  Inside a step it is held constant; after
    each RK4 step the new a_x is the RK4-weighted average of the stage values.
  * Fz is clamped at >= 0 (a wheel pair cannot pull the ground).
  * F_roll is a constant force (always opposing motion, vx > 0), consistent
    with the T1 formula P_max = 1/2 rho CdA v^3 + F_roll v.
  * Division guards (vx < 1 m/s in P_max/vx) only matter in states that are
    already invalid under SDD §4.5 (vx < 5 m/s).
All functions are numba-compiled and purely deterministic (no fastmath).
"""
import math

import numpy as np
from numba import njit

from .params import PARAM_NAMES

# indices into the flat parameter vector (order = PARAM_NAMES)
(P_M, P_IZ, P_LF, P_LR, P_H, P_WIDTH, P_CDA, P_CLA, P_BAERO, P_PMAX,
 P_FDMAX, P_FBMAX, P_BETA, P_MU0, P_KMU, P_FZ0,
 P_BF, P_CF, P_EF, P_BR, P_CR, P_ER,
 P_DMAX, P_DDMAX, P_FXDMAX, P_RHO, P_G, P_FROLL, P_V0) = range(len(PARAM_NAMES))
assert PARAM_NAMES[P_V0] == "v0" and PARAM_NAMES[P_FROLL] == "F_roll"


@njit(cache=True)
def _mf_lateral(alpha, B, C, E, muFz):
    """Pure-slip Magic Formula Fy0 (SDD §4.2 Fy0)."""
    Ba = B * alpha
    return muFz * math.sin(C * math.atan(Ba - E * (Ba - math.atan(Ba))))


@njit(cache=True)
def axle_forces(vx, vy, r, delta, Fx_cmd, ax_prev, P):
    """Tyre/aero forces.  Returns
    (Fx_f, Fy_f, Fx_r, Fy_r, Fz_f, Fz_r, mu_f_Fz, mu_r_Fz, F_drag, alpha_f, alpha_r)
    with mu_*_Fz = mu(Fz)*Fz (the friction limit of the axle)."""
    m = P[P_M]
    lf = P[P_LF]
    lr = P[P_LR]
    L = lf + lr
    # SDD §4.2 slip angle alpha_f
    alpha_f = delta - math.atan2(vy + lf * r, vx)
    # SDD §4.2 slip angle alpha_r
    alpha_r = -math.atan2(vy - lr * r, vx)
    # SDD §4.2 aero F_drag
    F_drag = 0.5 * P[P_RHO] * P[P_CDA] * vx * vx
    # SDD §4.2 aero F_down
    F_down = 0.5 * P[P_RHO] * P[P_CLA] * vx * vx
    # SDD §4.2 vertical load Fz_f (static + longitudinal transfer + front aero share)
    Fz_f = m * P[P_G] * lr / L - m * ax_prev * P[P_H] / L + P[P_BAERO] * F_down
    # SDD §4.2 vertical load Fz_r
    Fz_r = m * P[P_G] * lf / L + m * ax_prev * P[P_H] / L + (1.0 - P[P_BAERO]) * F_down
    if Fz_f < 0.0:
        Fz_f = 0.0
    if Fz_r < 0.0:
        Fz_r = 0.0
    # SDD §4.2 longitudinal force distribution (drive / brake)
    if Fx_cmd >= 0.0:
        vxg = vx if vx > 1.0 else 1.0
        Fx_r_req = min(Fx_cmd, P[P_PMAX] / vxg)   # Fx_r = min(Fx_cmd, P_max/vx)
        Fx_f_req = 0.0                            # Fx_f = 0
    else:
        Fx_f_req = P[P_BETA] * Fx_cmd             # Fx_f = beta * Fx_cmd
        Fx_r_req = (1.0 - P[P_BETA]) * Fx_cmd     # Fx_r = (1 - beta) * Fx_cmd
    # SDD §4.2 mu(Fz) = mu0 (1 + k_mu (Fz - Fz0)/Fz0)
    mu_f = P[P_MU0] * (1.0 + P[P_KMU] * (Fz_f - P[P_FZ0]) / P[P_FZ0])
    mu_r = P[P_MU0] * (1.0 + P[P_KMU] * (Fz_r - P[P_FZ0]) / P[P_FZ0])
    if mu_f < 0.0:
        mu_f = 0.0
    if mu_r < 0.0:
        mu_r = 0.0
    muFz_f = mu_f * Fz_f
    muFz_r = mu_r * Fz_r
    # SDD §4.2 longitudinal saturation: Fx_axle <- clip(Fx_axle, -mu Fz, +mu Fz)
    Fx_f = min(max(Fx_f_req, -muFz_f), muFz_f)
    Fx_r = min(max(Fx_r_req, -muFz_r), muFz_r)
    # SDD §4.2 Fy0 (Magic Formula, per axle) and friction ellipse
    if muFz_f > 1e-9:
        Fy0_f = _mf_lateral(alpha_f, P[P_BF], P[P_CF], P[P_EF], muFz_f)
        q = Fx_f / muFz_f
        Fy_f = Fy0_f * math.sqrt(max(0.0, 1.0 - q * q))   # SDD §4.2 combined slip
    else:
        Fy_f = 0.0
    if muFz_r > 1e-9:
        Fy0_r = _mf_lateral(alpha_r, P[P_BR], P[P_CR], P[P_ER], muFz_r)
        q = Fx_r / muFz_r
        Fy_r = Fy0_r * math.sqrt(max(0.0, 1.0 - q * q))   # SDD §4.2 combined slip
    else:
        Fy_r = 0.0
    return Fx_f, Fy_f, Fx_r, Fy_r, Fz_f, Fz_r, muFz_f, muFz_r, F_drag, alpha_f, alpha_r


@njit(cache=True)
def derivs(psi, vx, vy, r, delta, Fx_cmd, ax_prev, P):
    """Time derivatives.  Returns (Xd, Yd, psid, vxd, vyd, rd, ax_body)."""
    m = P[P_M]
    lf = P[P_LF]
    lr = P[P_LR]
    Fx_f, Fy_f, Fx_r, Fy_r, _, _, _, _, F_drag, _, _ = axle_forces(
        vx, vy, r, delta, Fx_cmd, ax_prev, P)
    cd = math.cos(delta)
    sd = math.sin(delta)
    # SDD §4.2 kinematics X_dot
    Xd = vx * math.cos(psi) - vy * math.sin(psi)
    # SDD §4.2 kinematics Y_dot
    Yd = vx * math.sin(psi) + vy * math.cos(psi)
    # SDD §4.2 kinematics psi_dot
    psid = r
    # SDD §4.2 force balance x: m (vx_dot - vy r) = Fx_f cos(d) - Fy_f sin(d) + Fx_r - F_drag - F_roll
    sumFx = Fx_f * cd - Fy_f * sd + Fx_r - F_drag - P[P_FROLL]
    vxd = sumFx / m + vy * r
    # SDD §4.2 force balance y: m (vy_dot + vx r) = Fx_f sin(d) + Fy_f cos(d) + Fy_r
    vyd = (Fx_f * sd + Fy_f * cd + Fy_r) / m - vx * r
    # SDD §4.2 moment balance: Iz r_dot = lf (Fx_f sin(d) + Fy_f cos(d)) - lr Fy_r
    rd = (lf * (Fx_f * sd + Fy_f * cd) - lr * Fy_r) / P[P_IZ]
    # CG longitudinal acceleration in body frame, a_x = vx_dot - vy r  (fed back as ax_prev)
    ax_body = sumFx / m
    return Xd, Yd, psid, vxd, vyd, rd, ax_body


@njit(cache=True)
def rk4_step(X, Y, psi, vx, vy, r, delta, Fx_cmd, ax_prev, P, h):
    """One classical RK4 step of size h with the input held (ZOH) and ax_prev
    held constant during the step.  Returns (X, Y, psi, vx, vy, r, ax_new)
    where ax_new is the RK4-weighted mean of the stage a_x values."""
    a1 = derivs(psi, vx, vy, r, delta, Fx_cmd, ax_prev, P)
    h2 = 0.5 * h
    a2 = derivs(psi + h2 * a1[2], vx + h2 * a1[3], vy + h2 * a1[4], r + h2 * a1[5],
                delta, Fx_cmd, ax_prev, P)
    a3 = derivs(psi + h2 * a2[2], vx + h2 * a2[3], vy + h2 * a2[4], r + h2 * a2[5],
                delta, Fx_cmd, ax_prev, P)
    a4 = derivs(psi + h * a3[2], vx + h * a3[3], vy + h * a3[4], r + h * a3[5],
                delta, Fx_cmd, ax_prev, P)
    c = h / 6.0
    Xn = X + c * (a1[0] + 2.0 * a2[0] + 2.0 * a3[0] + a4[0])
    Yn = Y + c * (a1[1] + 2.0 * a2[1] + 2.0 * a3[1] + a4[1])
    psin = psi + c * (a1[2] + 2.0 * a2[2] + 2.0 * a3[2] + a4[2])
    vxn = vx + c * (a1[3] + 2.0 * a2[3] + 2.0 * a3[3] + a4[3])
    vyn = vy + c * (a1[4] + 2.0 * a2[4] + 2.0 * a3[4] + a4[4])
    rn = r + c * (a1[5] + 2.0 * a2[5] + 2.0 * a3[5] + a4[5])
    axn = (a1[6] + 2.0 * a2[6] + 2.0 * a3[6] + a4[6]) / 6.0
    return Xn, Yn, psin, vxn, vyn, rn, axn
# NOTE: X, Y enter the derivatives only through psi, vx, vy; the stage
# positions are therefore not needed (X, Y are integrated by the same RK4 sums).


@njit(cache=True)
def diagnostics(vx, vy, r, delta, Fx_cmd, ax_prev, P):
    """(a_x, a_y, use_f, use_r, Fz_f, Fz_r) for logging: a_x = sum Fx_body/m,
    a_y = sum Fy_body/m, use = |F_axle| / (mu(Fz) Fz)."""
    m = P[P_M]
    Fx_f, Fy_f, Fx_r, Fy_r, Fz_f, Fz_r, mFz_f, mFz_r, F_drag, _, _ = axle_forces(
        vx, vy, r, delta, Fx_cmd, ax_prev, P)
    cd = math.cos(delta)
    sd = math.sin(delta)
    ax = (Fx_f * cd - Fy_f * sd + Fx_r - F_drag - P[P_FROLL]) / m
    ay = (Fx_f * sd + Fy_f * cd + Fy_r) / m
    uf = math.hypot(Fx_f, Fy_f) / mFz_f if mFz_f > 1e-9 else 0.0
    ur = math.hypot(Fx_r, Fy_r) / mFz_r if mFz_r > 1e-9 else 0.0
    return ax, ay, uf, ur, Fz_f, Fz_r


@njit(cache=True)
def rollout_const(x0, delta, Fx_cmd, T, h, P):
    """Integrate with constant input for T seconds (tests/analysis helper,
    no track).  x0 = [X, Y, psi, vx, vy, r]; returns (x_end[6], ax_end)."""
    X, Y, psi, vx, vy, r = x0[0], x0[1], x0[2], x0[3], x0[4], x0[5]
    ax = 0.0
    n = int(round(T / h))
    for _ in range(n):
        X, Y, psi, vx, vy, r, ax = rk4_step(X, Y, psi, vx, vy, r, delta, Fx_cmd, ax, P, h)
    return np.array([X, Y, psi, vx, vy, r]), ax
