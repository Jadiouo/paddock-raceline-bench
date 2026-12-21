"""Four-wheel planar vehicle model (SDD_v2 s4.2, contract T.1).

State  x = [X, Y, psi, vx, vy, r]  (vx, vy in the body frame),
input  u = (delta, Fx_cmd),  discrete aux = (a_x, a_y, k, k*, tau_s)  (not integrated by RK4).
Wheel order everywhere: FL, FR, RL, RR.  x forward, y left, psi counter-clockwise.

Every equation carries a comment  "SDD §4.2.x <name> / §T.1.x"  so equation and code can be compared
line by line.  Decisions (all inside the contract, see also ruler_v3/sim.py):
  * a_x, a_y used for load transfer are the PREVIOUS step's values (T.1.2 A7, T.1.9), held inside an
    RK4 step, replaced after it by the RK4-weighted mean (k1 + 2 k2 + 2 k3 + k4)/6 of the stage values.
  * k, k*, tau_s are held inside an RK4 step (T.1.6 item 2); they change only at step end.
  * All kernels are numba-compiled WITHOUT fastmath: deterministic.
  * Fz >= 0 and mu_w >= 0 clamps are physical saturations (clip), never an input error.

Public (contract, T.1.10): wheel_state, derivs, rk4_step, diff_split.
"""
import math

import numpy as np
from numba import njit

from .params import (P_USE3D, P_GRAV, P_NCURV, P_BANK, P_DYNBODY, P_GROLL, P_KPHI, P_CPHI, P_IXS, P_HPHI, P_M, P_IZ, P_LF, P_LR, P_H, P_CDA, P_CLA, P_BAERO, P_PMAX, P_FBMAX,
                     P_BETA, P_MU0F, P_MU0R, P_KMU, P_FZ0, P_BF, P_CF, P_EF, P_BR, P_CR, P_ER,
                     P_RHO, P_G, P_FROLL, P_TF, P_TR, P_HRF, P_HRR, P_RHOF, P_WIDLE, P_WMAX, P_IF,
                     P_RW, P_ETA, P_FPRE, P_KPWR, P_VEPS, P_LATON, P_ENGMODEL, P_NGEARS, P_GEARS,
                     P_NTC, P_TCW, P_TCT, V_ROLL, V_SLIP_MIN)

# ---- output layout of wheel_core (also the layout of the WS dict) ----------------------------
O_FZ, O_FX, O_FY, O_FXB, O_FYB, O_ALPHA, O_VXW, O_VYW, O_LIM, O_FDRV = 0, 4, 8, 12, 16, 20, 24, 28, 32, 36
O_FENG, O_FR, O_FDRAG, O_FDOWN, O_AX, O_AY, O_MZ, O_FZF, O_FZR, O_DFF, O_DFR, O_SFX, O_SFY = range(40, 53)
N_OUT = 53
# ---- v3 track-term vector T3 (held constant inside one RK4 step; SDD v3 s3.3-s3.4) ----------------
# [sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z, kappa_h, theta, n]
T_SMU, T_CMU, T_SPHI, T_CPHI, T_KN, T_OZ, T_KH, T_TH, T_N, T_PHIB, T_PHIBD, T_DPHI, T_D2PHI = range(13)
N_T3 = 13   # + body roll state (phi_b, phi_b_dot, set per RK4 stage) and dphi/dl, d2phi/dl2 of the road (from the E table)


@njit(cache=True)
def road_at(E, ds, N, L, s, T3):
    """Fill T3[0:6] and T3[T_KH] from the road table E (7, N) = [sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z, kappa_h]
    at the (unwrapped) planar arc length s, linear interpolation, periodic.  T3[T_TH], T3[T_N] are set by the caller (stage state)."""
    sw = s % L
    i = int(sw / ds) % N
    j = (i + 1) % N
    f = (sw - i * ds) / ds
    T3[T_SMU] = E[0, i] + (E[0, j] - E[0, i]) * f
    T3[T_CMU] = E[1, i] + (E[1, j] - E[1, i]) * f
    T3[T_SPHI] = E[2, i] + (E[2, j] - E[2, i]) * f
    T3[T_CPHI] = E[3, i] + (E[3, j] - E[3, i]) * f
    T3[T_KN] = E[4, i] + (E[4, j] - E[4, i]) * f
    T3[T_OZ] = E[5, i] + (E[5, j] - E[5, i]) * f
    T3[T_KH] = E[6, i] + (E[6, j] - E[6, i]) * f
    T3[T_DPHI] = E[7, i] + (E[7, j] - E[7, i]) * f
    T3[T_D2PHI] = E[8, i] + (E[8, j] - E[8, i]) * f


def flat_road(kh=0.0, N=1, ds=1.0):
    """Road table for mu = phi = kappa_n = 0 (cos = 1.0 exactly), Omega_z = kappa_h = const."""
    E = np.zeros((9, N))
    E[1, :] = 1.0
    E[3, :] = 1.0
    E[5, :] = kh
    E[6, :] = kh
    return E, float(ds), int(N), float(ds * N)


def t3_flat(kh=0.0, theta=0.0, n=0.0):
    """Zero profile: mu = phi = kappa_n = 0 (cos = 1.0 exactly), Omega_z = kappa_h."""
    t = np.zeros(N_T3)
    t[T_CMU] = 1.0
    t[T_CPHI] = 1.0
    t[T_OZ] = kh
    t[T_KH] = kh
    t[T_TH] = theta
    t[T_N] = n
    return t


@njit(cache=True)
def te_interp(w, P):
    """T_e(w): piecewise-linear on the table; w < first node -> first value (SDD §4.2.5 / T.1.6)."""
    n = int(P[P_NTC])
    if w <= P[P_TCW]:
        return P[P_TCT]
    for i in range(1, n):
        w1 = P[P_TCW + i]
        if w <= w1:
            w0 = P[P_TCW + i - 1]
            t0 = P[P_TCT + i - 1]
            t1 = P[P_TCT + i]
            return t0 + (t1 - t0) * (w - w0) / (w1 - w0)
    return P[P_TCT + n - 1]


@njit(cache=True)
def omega_e(vx, k, P):
    """SDD §4.2.5 engine speed / T.1.6:  w_e = max(w_idle, g_k i_f v+ / R_w)."""
    vp = vx if vx > 0.0 else 0.0
    w = P[P_GEARS + k - 1] * P[P_IF] * vp / P[P_RW]
    return w if w > P[P_WIDLE] else P[P_WIDLE]


@njit(cache=True)
def f_eng(vx, k, P):
    """SDD §4.2.5 F_eng / T.1.6 (fuel cut above w_max; const_power only for D0)."""
    if P[P_ENGMODEL] == 1.0:
        vg = vx if vx > 1.0 else 1.0
        return P[P_PMAX] / vg                                # const_power: F_eng = P_max/max(vx,1)
    w = omega_e(vx, k, P)
    if w > P[P_WMAX]:
        return 0.0                                           # fuel cut (physical saturation = clip)
    return P[P_ETA] * te_interp(w, P) * P[P_GEARS + k - 1] * P[P_IF] / P[P_RW]


@njit(cache=True)
def diff_split(F_r, dv, l_RL, l_RR, P):
    """SDD §4.2.6 limited-slip differential (r2 version) / T.1.7, steps 1-3.  Returns (F_RL, F_RR)."""
    lam = P[P_FPRE] + P[P_KPWR] * F_r                        # lambda = min(F_pre + k_pwr F_r, F_r/2)
    if lam > 0.5 * F_r:
        lam = 0.5 * F_r
    delta = lam * math.tanh(abs(dv) / P[P_VEPS])             # Delta = lambda tanh(|dv|/v_eps)
    if dv >= 0.0:                                            # slow wheel s = RL if dv >= 0
        l_s = l_RL
        l_f = l_RR
    else:
        l_s = l_RR
        l_f = l_RL
    Fs = 0.5 * F_r + delta                                   # F_s* = F_r/2 + Delta
    Fs = min(Fs, l_s)                                        # step 1
    Ff = min(F_r - Fs, l_f, Fs + 2.0 * lam)                  # step 2
    Fs = min(F_r - Ff, l_s, Ff + 2.0 * lam)                  # step 3
    if dv >= 0.0:
        return Fs, Ff
    return Ff, Fs


@njit(cache=True)
def _mf(alpha, B, C, E, lim):
    """SDD §4.2.4 Fy0_w = lim_w sin(C atan(B a - E (B a - atan B a)))  / T.1.4."""
    Ba = B * alpha
    return lim * math.sin(C * math.atan(Ba - E * (Ba - math.atan(Ba))))


@njit(cache=True)
def wheel_core(vx, vy, r, delta, Fx_cmd, ax, ay, k, tau, P, T3, out):
    """All per-wheel quantities for one evaluation.  Writes into `out` (layout O_*)."""
    m = P[P_M]
    lf = P[P_LF]
    lr = P[P_LR]
    L = lf + lr
    g = P[P_G]
    # SDD §4.2.7 aero F_drag, F_down / T.1.3
    F_drag = 0.5 * P[P_RHO] * P[P_CDA] * vx * vx
    F_down = 0.5 * P[P_RHO] * P[P_CLA] * vx * vx
    # SDD §4.2.3 axle loads (longitudinal transfer, aero share), clamp >= 0 / T.1.3
    # SDD v3 s3.4 / s3.4a item 1: N_s replaces m*g, same evaluation structure.  N_s = m*(((g cos mu) cos phi) + ((v v) kappa_n)).
    # The v2 path (P_USE3D = 0) keeps the literal m*g; with cos = 1.0, kappa_n = 0.0 both are the same double.
    if P[P_USE3D] != 0.0:
        Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI]) + ((vx * vx + vy * vy) * T3[T_KN]))
    else:
        Ns = m * g
    Fzf = Ns * lr / L - m * ax * P[P_H] / L + P[P_BAERO] * F_down
    Fzr = Ns * lf / L + m * ax * P[P_H] / L + (1.0 - P[P_BAERO]) * F_down
    if Fzf < 0.0:
        Fzf = 0.0
    if Fzr < 0.0:
        Fzr = 0.0
    # SDD §4.2.3 lateral load transfer with roll-centre heights and elastic split / T.1.3
    dFf = 0.0
    dFr = 0.0
    if P[P_LATON] == 1.0:
        h_ra = (lr * P[P_HRF] + lf * P[P_HRR]) / L                     # h_ra
        h_phi = P[P_H] - h_ra                                          # h_phi = h - h_ra
        rho_f = P[P_RHOF]
        rho_r = 1.0 - rho_f
        if P[P_DYNBODY] != 0.0:
            # SDD v3 s3.5: elastic roll moment from the body STATE;  geometric part still from the previous step's a_y (A7)
            Mel = P[P_KPHI] * T3[T_PHIB] + P[P_CPHI] * T3[T_PHIBD]
            dFf = rho_f * Mel / P[P_TF] + (lr / L) * m * ay * P[P_HRF] / P[P_TF]
            dFr = rho_r * Mel / P[P_TR] + (lf / L) * m * ay * P[P_HRR] / P[P_TR]
        else:
            dFf = m * ay * (rho_f * h_phi + (lr / L) * P[P_HRF]) / P[P_TF]   # Delta F_f
            dFr = m * ay * (rho_r * h_phi + (lf / L) * P[P_HRR]) / P[P_TR]   # Delta F_r
    # SDD §4.2.3 per axle: Fz_in = max(0, Fz_axle/2 - |dF|), Fz_out = Fz_axle - Fz_in / T.1.3
    adf = abs(dFf)
    inf_ = 0.5 * Fzf - adf
    if inf_ < 0.0:
        inf_ = 0.0
    outf = Fzf - inf_
    adr = abs(dFr)
    inr = 0.5 * Fzr - adr
    if inr < 0.0:
        inr = 0.0
    outr = Fzr - inr
    # a_y >= 0: FL = in, FR = out ; a_y < 0: FR = in, FL = out.  v3 with the body state: the side is decided by the SIGN OF THE TRANSFER itself
    # (dF_f, dF_r), because M_el = k phi_b + c phi_b' can be opposite to a_y during a transient; in the v2 path dF has the sign of a_y.
    if P[P_DYNBODY] != 0.0:
        pos_f = dFf >= 0.0
        pos_r = dFr >= 0.0
    else:
        pos_f = ay >= 0.0
        pos_r = pos_f
    Fz0_ = inf_ if pos_f else outf
    Fz1_ = outf if pos_f else inf_
    Fz2_ = inr if pos_r else outr
    Fz3_ = outr if pos_r else inr
    out[O_FZ] = Fz0_
    out[O_FZ + 1] = Fz1_
    out[O_FZ + 2] = Fz2_
    out[O_FZ + 3] = Fz3_

    # wheel geometry (SDD §4.2.1 / T.1.1)
    tf2 = 0.5 * P[P_TF]
    tr2 = 0.5 * P[P_TR]
    xs0 = lf
    xs1 = lf
    xs2 = -lr
    xs3 = -lr
    ys0 = tf2
    ys1 = -tf2
    ys2 = tr2
    ys3 = -tr2

    # SDD §4.2.4 mu_w(Fz) = max(0, mu0_a (1 + k_mu (Fz - Fz0_w)/Fz0_w)), Fz0_w = Fz0/2 / T.1.4
    Fz0w = 0.5 * P[P_FZ0]
    lim0 = 0.0
    lim1 = 0.0
    lim2 = 0.0
    lim3 = 0.0
    for i in range(4):
        Fz = out[O_FZ + i]
        mu0 = P[P_MU0F] if i < 2 else P[P_MU0R]
        mu = mu0 * (1.0 + P[P_KMU] * (Fz - Fz0w) / Fz0w)
        if mu < 0.0:
            mu = 0.0
        out[O_LIM + i] = mu * Fz                                       # lim_w = mu_w(Fz_w) Fz_w
    lim0 = out[O_LIM]
    lim1 = out[O_LIM + 1]
    lim2 = out[O_LIM + 2]
    lim3 = out[O_LIM + 3]

    # SDD §4.2.5 engine / drive force and §4.2.6 differential / T.1.6, T.1.7
    Feng = f_eng(vx, k, P)
    F_r = 0.0
    d0 = 0.0
    d1 = 0.0
    d2 = 0.0
    d3 = 0.0
    if Fx_cmd >= 0.0:
        if tau <= 0:
            F_r = Fx_cmd if Fx_cmd < Feng else Feng                    # F_r = min(Fx_cmd, F_eng); 0 while shifting
            dv = r * P[P_TR]                                           # dv = v_x,RR - v_x,RL = r t_r
            d2, d3 = diff_split(F_r, dv, lim2, lim3, P)
    else:
        # brake: front axle beta*Fx_cmd, rear (1-beta)*Fx_cmd, split equally left/right
        d0 = 0.5 * P[P_BETA] * Fx_cmd
        d1 = d0
        d2 = 0.5 * (1.0 - P[P_BETA]) * Fx_cmd
        d3 = d2
    out[O_FDRV] = d0
    out[O_FDRV + 1] = d1
    out[O_FDRV + 2] = d2
    out[O_FDRV + 3] = d3

    sumFxb = 0.0
    sumFyb = 0.0
    Mz = 0.0
    cd = math.cos(delta)
    sd = math.sin(delta)
    for i in range(4):
        if i == 0:
            xi = xs0
            yi = ys0
        elif i == 1:
            xi = xs1
            yi = ys1
        elif i == 2:
            xi = xs2
            yi = ys2
        else:
            xi = xs3
            yi = ys3
        di = delta if i < 2 else 0.0                                   # delta_i: front = delta, rear 0 (A3)
        lim = out[O_LIM + i]
        # SDD §4.2.4 wheel speeds v_x,i = vx - y_i r, v_y,i = vy + x_i r / T.1.4, A10
        vxw = vx - yi * r
        vyw = vy + xi * r
        # SDD §4.2.4 slip angle alpha_i = delta_i - atan2(vy + x_i r, max(vx - y_i r, 1)) / T.1.4, T.1.6 (A11)
        den = vxw if vxw > V_SLIP_MIN else V_SLIP_MIN
        alpha = di - math.atan2(vyw, den)
        # SDD §4.2.4 longitudinal saturation Fx_w <- clip(Fx_w, -lim, +lim) / T.1.4
        fxw = out[O_FDRV + i]
        if fxw > lim:
            fxw = lim
        elif fxw < -lim:
            fxw = -lim
        # SDD §4.2.4 Fy0_w, friction ellipse Fy_w = Fy0_w sqrt(1 - (Fx_w/lim)^2) / T.1.4
        if lim > 1e-9:
            if i < 2:
                fy0 = _mf(alpha, P[P_BF], P[P_CF], P[P_EF], lim)
            else:
                fy0 = _mf(alpha, P[P_BR], P[P_CR], P[P_ER], lim)
            q = fxw / lim
            t = 1.0 - q * q
            if t < 0.0:
                t = 0.0
            fyw = fy0 * math.sqrt(t)
        else:
            fxw = 0.0
            fyw = 0.0
        # SDD §4.2.2 wheel force to body: Fxb = Fx cos(d_i) - Fy sin(d_i), Fyb = Fx sin(d_i) + Fy cos(d_i) / T.1.4
        if i < 2:
            fxb = fxw * cd - fyw * sd
            fyb = fxw * sd + fyw * cd
        else:
            fxb = fxw
            fyb = fyw
        sumFxb += fxb
        sumFyb += fyb
        # SDD §4.2.2 yaw moment Iz r_dot = sum (x_i Fyb_i - y_i Fxb_i) / T.1.5
        Mz += xi * fyb - yi * fxb
        out[O_FX + i] = fxw
        out[O_FY + i] = fyw
        out[O_FXB + i] = fxb
        out[O_FYB + i] = fyb
        out[O_ALPHA + i] = alpha
        out[O_VXW + i] = vxw
        out[O_VYW + i] = vyw
    # SDD §4.2.8 F_roll,eff = F_roll min(1, max(vx,0)/v_roll) / T.1.6 (A11)
    vp = vx if vx > 0.0 else 0.0
    sc = vp / V_ROLL
    if sc > 1.0:
        sc = 1.0
    F_roll = P[P_FROLL] * sc
    # SDD §4.2.2 a_x := (sum Fxb - F_drag - F_roll,eff)/m ; a_y := (sum Fyb)/m / T.1.5
    sumFx = sumFxb - F_drag - F_roll
    out[O_FENG] = Feng
    out[O_FR] = F_r
    out[O_FDRAG] = F_drag
    out[O_FDOWN] = F_down
    out[O_AX] = sumFx / m
    out[O_AY] = sumFyb / m
    out[O_MZ] = Mz
    out[O_FZF] = Fzf
    out[O_FZR] = Fzr
    out[O_DFF] = dFf
    out[O_DFR] = dFr
    out[O_SFX] = sumFx
    out[O_SFY] = sumFyb


@njit(cache=True)
def _derivs(psi, vx, vy, r, delta, Fx_cmd, ax, ay, k, tau, P, T3, out):
    """Returns (Xd, Yd, psid, vxd, vyd, rd, a_x, a_y)."""
    wheel_core(vx, vy, r, delta, Fx_cmd, ax, ay, k, tau, P, T3, out)
    # SDD §4.2.2 kinematics / T.1.5
    Xd = vx * math.cos(psi) - vy * math.sin(psi)
    Yd = vx * math.sin(psi) + vy * math.cos(psi)
    psid = r
    sdot = 0.0
    ndot = 0.0
    thd = 0.0
    phibd_ = 0.0
    phibdd = 0.0
    # SDD §4.2.2 m (vx_dot - vy r) = sum Fxb - F_drag - F_roll,eff / T.1.5
    vxd = out[O_SFX] / P[P_M] + vy * r
    # SDD §4.2.2 m (vy_dot + vx r) = sum Fyb / T.1.5
    vyd = out[O_SFY] / P[P_M] - vx * r
    if P[P_USE3D] != 0.0:
        # ---- SDD v3 s3.4: gravity components and 3D kinematics.  Every additive correction t is applied only if t != 0.0
        # (selection by value, no arithmetic with 0.0; s3.4a item 2), so a flat profile leaves v2's doubles untouched.
        smu = T3[T_SMU]
        cmu = T3[T_CMU]
        sphi = T3[T_SPHI]
        cphi = T3[T_CPHI]
        psirel = psi - T3[T_TH]                 # psi := theta(s) + psi_rel  (s3.4 table)
        cpr = math.cos(psirel)
        spr = math.sin(psirel)
        if P[P_GRAV] != 0.0:
            gx = -P[P_G] * smu                  # g_x = -g sin(mu)
            gy = P[P_G] * cmu * sphi            # g_y = +g cos(mu) sin(phi)
            tx = gx * cpr + gy * spr
            ty = -gx * spr + gy * cpr
            if tx != 0.0:
                vxd = vxd + tx
            if ty != 0.0:
                vyd = vyd + ty
        vt = vx * cpr - vy * spr                # v_t, v_l: velocity along e_x, e_y of the road frame
        vl = vx * spr + vy * cpr
        if smu != 0.0 or sphi != 0.0:           # horizontal projection (A16: e_z term dropped); flat => v2 expression above
            th = T3[T_TH]
            cth = math.cos(th)
            sth = math.sin(th)
            exh0 = cmu * cth
            exh1 = cmu * sth
            eyh0 = smu * sphi * cth - cphi * sth
            eyh1 = smu * sphi * sth + cphi * cth
            Xd = vt * exh0 + vl * eyh0
            Yd = vt * exh1 + vl * eyh1
        oz = T3[T_OZ]
        ldot = vt / (1.0 - T3[T_N] * oz)        # 3D arc-length rate
        sdot = ldot * cmu                       # planar arc-length rate
        ndot = vl                               # n_dot = v_l
        thd = T3[T_KH] * sdot                   # theta_dot = kappa_h s_dot
        corr = sdot * (T3[T_KH] - oz / cmu)     # psi_dot = r + sdot (kappa_h - Omega_z / cos mu)
        if corr != 0.0:
            psid = r + corr
    # SDD §4.2.2 Iz r_dot = sum (x_i Fyb_i - y_i Fxb_i) / T.1.5
    rd = out[O_MZ] / P[P_IZ]
    if P[P_DYNBODY] != 0.0:
        # SDD v3 s3.5:  I_xs phi_b'' + c phi_b' + k phi_b = m h_phi a_y + h_phi N_s phi_b - I_xs phi_road''   (a_y held, A7)
        Ns = P[P_M] * (((P[P_G] * T3[T_CMU]) * T3[T_CPHI]) + ((vx * vx + vy * vy) * T3[T_KN]))
        phr = (vx * vx + vy * vy) * T3[T_D2PHI] + ax * T3[T_DPHI]          # phi_road'' ~ v^2 d2phi/dl2 + v_dot dphi/dl
        rhs = P[P_M] * P[P_HPHI] * ay - P[P_KPHI] * T3[T_PHIB] - P[P_CPHI] * T3[T_PHIBD] - P[P_IXS] * phr
        if P[P_GROLL] != 0.0:
            rhs = rhs + P[P_HPHI] * Ns * T3[T_PHIB]
        phibd_ = T3[T_PHIBD]
        phibdd = rhs / P[P_IXS]
    return Xd, Yd, psid, vxd, vyd, rd, out[O_AX], out[O_AY], sdot, ndot, thd, phibd_, phibdd


@njit(cache=True)
def step_core(X, Y, psi, vx, vy, r, delta, Fx_cmd, ax, ay, k, ks, tau, P, E, ds, N, L, RS, T3, h, out):
    """One RK4 step (SDD §4.4 / T.1.9) with ZOH input, (ax, ay, k, ks, tau) held inside the step.
    v3: when P_USE3D != 0 the road terms are looked up at the STAGE value of the planar arc length (RS = [s, n, theta] is
    integrated alongside as extra RK4 states and written back in place); otherwise RS/E/T3 are never read (v2 arithmetic).
    Returns (X, Y, psi, vx, vy, r, ax_new, ay_new, k_new, ks_new, tau_new)."""
    use3 = P[P_USE3D] != 0.0
    dyn = P[P_DYNBODY] != 0.0            # body roll states RS[3], RS[4] = phi_b, phi_b_dot (SDD v3 s3.5); only with the 3D path
    s0 = RS[0]
    n0 = RS[1]
    th0 = RS[2]
    pb0 = RS[3]
    pd0 = RS[4]
    if use3:
        T3[T_TH] = th0
        T3[T_N] = n0
        T3[T_PHIB] = pb0
        T3[T_PHIBD] = pd0
        road_at(E, ds, N, L, s0, T3)
    a1 = _derivs(psi, vx, vy, r, delta, Fx_cmd, ax, ay, k, tau, P, T3, out)
    h2 = 0.5 * h
    if use3:
        T3[T_TH] = th0 + h2 * a1[10]
        T3[T_N] = n0 + h2 * a1[9]
        T3[T_PHIB] = pb0 + h2 * a1[11]
        T3[T_PHIBD] = pd0 + h2 * a1[12]
        road_at(E, ds, N, L, s0 + h2 * a1[8], T3)
    a2 = _derivs(psi + h2 * a1[2], vx + h2 * a1[3], vy + h2 * a1[4], r + h2 * a1[5],
                 delta, Fx_cmd, ax, ay, k, tau, P, T3, out)
    if use3:
        T3[T_TH] = th0 + h2 * a2[10]
        T3[T_N] = n0 + h2 * a2[9]
        T3[T_PHIB] = pb0 + h2 * a2[11]
        T3[T_PHIBD] = pd0 + h2 * a2[12]
        road_at(E, ds, N, L, s0 + h2 * a2[8], T3)
    a3 = _derivs(psi + h2 * a2[2], vx + h2 * a2[3], vy + h2 * a2[4], r + h2 * a2[5],
                 delta, Fx_cmd, ax, ay, k, tau, P, T3, out)
    if use3:
        T3[T_TH] = th0 + h * a3[10]
        T3[T_N] = n0 + h * a3[9]
        T3[T_PHIB] = pb0 + h * a3[11]
        T3[T_PHIBD] = pd0 + h * a3[12]
        road_at(E, ds, N, L, s0 + h * a3[8], T3)
    a4 = _derivs(psi + h * a3[2], vx + h * a3[3], vy + h * a3[4], r + h * a3[5],
                 delta, Fx_cmd, ax, ay, k, tau, P, T3, out)
    if use3:
        cc = h / 6.0
        RS[0] = s0 + cc * (a1[8] + 2.0 * a2[8] + 2.0 * a3[8] + a4[8])
        RS[1] = n0 + cc * (a1[9] + 2.0 * a2[9] + 2.0 * a3[9] + a4[9])
        RS[2] = th0 + cc * (a1[10] + 2.0 * a2[10] + 2.0 * a3[10] + a4[10])
        if dyn:
            RS[3] = pb0 + cc * (a1[11] + 2.0 * a2[11] + 2.0 * a3[11] + a4[11])
            RS[4] = pd0 + cc * (a1[12] + 2.0 * a2[12] + 2.0 * a3[12] + a4[12])
    c = h / 6.0
    Xn = X + c * (a1[0] + 2.0 * a2[0] + 2.0 * a3[0] + a4[0])
    Yn = Y + c * (a1[1] + 2.0 * a2[1] + 2.0 * a3[1] + a4[1])
    psin = psi + c * (a1[2] + 2.0 * a2[2] + 2.0 * a3[2] + a4[2])
    vxn = vx + c * (a1[3] + 2.0 * a2[3] + 2.0 * a3[3] + a4[3])
    vyn = vy + c * (a1[4] + 2.0 * a2[4] + 2.0 * a3[4] + a4[4])
    rn = r + c * (a1[5] + 2.0 * a2[5] + 2.0 * a3[5] + a4[5])
    # SDD §4.4 / T.1.9: a_x, a_y := RK4-weighted mean of the four stage values
    axn = (a1[6] + 2.0 * a2[6] + 2.0 * a3[6] + a4[6]) / 6.0
    ayn = (a1[7] + 2.0 * a2[7] + 2.0 * a3[7] + a4[7]) / 6.0
    # SDD §4.2.8 / T.1.6 (A11): vx < 0 -> 0 after every step (no rolling backwards)
    if vxn < 0.0:
        vxn = 0.0
    # SDD §4.2.5 shift state machine (T.1.6 item 2): tau counts integration steps
    kn = k
    kns = ks
    taun = tau
    if tau > 0:
        taun = tau - 1
        if taun == 0:
            kn = ks
    return Xn, Yn, psin, vxn, vyn, rn, axn, ayn, kn, kns, taun


# ------------------------------------------------------------------------------------------------
# Python-level contract wrappers (T.1.10)
# ------------------------------------------------------------------------------------------------
def _t3(T3):
    return t3_flat() if T3 is None else np.ascontiguousarray(T3, dtype=np.float64)


def _road(road):
    """road = (E, ds, N, L, RS) or None (flat, kappa_h = 0)."""
    if road is None:
        E, ds, N, L = flat_road()
        return E, ds, N, L, np.zeros(5)
    E, ds, N, L, RS = road
    return E, ds, N, L, RS


_NAMES_4 = ("Fz", "Fx", "Fy", "Fxb", "Fyb", "alpha", "vx_w", "vy_w", "lim", "Fdrv_pre")
_OFFS_4 = (O_FZ, O_FX, O_FY, O_FXB, O_FYB, O_ALPHA, O_VXW, O_VYW, O_LIM, O_FDRV)


def wheel_state(x, u, aux, P, T3=None):
    """Pure function.  x = [X, Y, psi, vx, vy, r]; u = (delta, Fx_cmd); aux = (a_x, a_y, k, k*, tau_s).
    Returns dict WS with per-wheel arrays (order FL, FR, RL, RR) and scalars (see T.1.10)."""
    out = np.zeros(N_OUT)
    wheel_core(float(x[3]), float(x[4]), float(x[5]), float(u[0]), float(u[1]),
               float(aux[0]), float(aux[1]), int(aux[2]), int(aux[4]), P, _t3(T3), out)
    ws = {n: out[o:o + 4].copy() for n, o in zip(_NAMES_4, _OFFS_4)}
    ws.update(F_eng=out[O_FENG], F_r=out[O_FR], F_drag=out[O_FDRAG], F_down=out[O_FDOWN],
              a_x=out[O_AX], a_y=out[O_AY], Mz=out[O_MZ],
              F_zf=out[O_FZF], F_zr=out[O_FZR], dF_f=out[O_DFF], dF_r=out[O_DFR])
    return ws


def derivs(x, u, aux, P, T3=None):
    """(xdot[6], a_x, a_y) for state x, input u, aux (one evaluation, no stepping)."""
    out = np.zeros(N_OUT)
    d = _derivs(float(x[2]), float(x[3]), float(x[4]), float(x[5]), float(u[0]), float(u[1]),
                float(aux[0]), float(aux[1]), int(aux[2]), int(aux[4]), P, _t3(T3), out)
    return np.array(d[:6]), d[6], d[7]


def rk4_step(x, u, aux, P, h, road=None):
    """One RK4 step -> (x', aux').  aux = (a_x, a_y, k, k*, tau_s)."""
    out = np.zeros(N_OUT)
    E, ds, N, L, RS = _road(road)
    r = step_core(float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]),
                  float(u[0]), float(u[1]), float(aux[0]), float(aux[1]), int(aux[2]), int(aux[3]),
                  int(aux[4]), P, E, ds, N, L, RS, np.zeros(N_T3), float(h), out)
    return np.array(r[:6]), (r[6], r[7], r[8], r[9], r[10])
