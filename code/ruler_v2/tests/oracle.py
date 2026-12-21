"""Independent four-wheel oracle for paddock (raceline-bench v2).

本檔依 SDD 文字獨立實作，作者未讀取 ruler_v2 的模型程式碼
(ruler_v2/vehicle.py、sim.py 與 ruler_v2/ 下任何模型程式碼皆未讀取、未 import)。
This file is a from-the-text implementation of docs/SDD_v2.md; its author did not
read any ruler_v2 model code.  Only math / numpy / scipy / yaml are used.

Clauses relied on (docs/SDD_v2.md)
----------------------------------
  s4.2.1-4.2.8  four-wheel planar vehicle model (equations, A11 low-speed rules)
  T.1.1 symbols, T.1.2 assumptions A1-A11, T.1.3 vertical loads + identities I1-I4,
  T.1.4 tyres, T.1.5 equations of motion, T.1.6 powertrain / gear / A11,
  T.1.7 differential (r2 version, steps 1-3), T.1.9 integration (a_x/a_y held),
  T.1.10 interface names (wheel_state / derivs; this file offers ref_wheel_state /
  ref_derivs), T.1.11 degenerate configuration D0,
  T.2 V2-P11 (12 "one-term-missing" variants, `drop=`), V2-T3 steady-state
  procedure (steps 1-4, r2/r3 definition), V2-T3c closed form,
  T.3 D0 comparison against the frozen v1 model,
  params_v2/gt3.yaml (parameter values).

Interface
---------
State   x   = [X, Y, psi, vx, vy, r]                     (body-frame vx, vy)
Input   u   = (delta, Fx_cmd)                            (gear command is NOT here)
Aux     aux = (a_x, a_y, k, k_star, tau_s)               k, k_star are 1-based gears,
                                                         tau_s in integer ms (steps)
Params  P   = dict with the flat keys of params_v2/gt3.yaml.  Build with
              load_params(overrides=None); d0_params() gives T.1.11's D0 config.
Wheel order is FL, FR, RL, RR everywhere.

  ref_wheel_state(x, u, aux, P, drop=()) -> dict WS with keys
      Fz[4] Fx[4] Fy[4] Fxb[4] Fyb[4] alpha[4] vx_w[4] vy_w[4] lim[4]
      Fdrv_pre[4]   drive force per wheel before the tyre clip (rear = diff output)
      F_eng F_r F_drag F_down F_roll_eff a_x a_y Mz
      Fz_f_axle Fz_r_axle dF_f dF_r        (axle loads / transfers before in/out split)
      T_e omega_e                          (engine torque and engine speed used)
      diff = dict(dv, lam, delta_bias, l_RL, l_RR, F_RL, F_RR)
  ref_derivs(x, u, aux, P, drop=()) -> ndarray(7): [Xd, Yd, psid, vxd, vyd, rd, a_x]
  ref_derivs_ws(...)  -> (ndarray(7), WS)
  ref_rk4_step(x, u, aux, P, h=1e-3) -> (x', aux')  one 1 ms RK4 step, T.1.6/T.1.9
      semantics (tau_s countdown, a_x/a_y RK4-weighted update, vx<0 -> 0).
  diff_split(F_r, dv, l_RL, l_RR, P) -> (F_RL, F_RR)
  drop=...  a set of strings enabling the 12 V2-P11 "one term missing" variants:
      'mz_no_yFx' 'mz_no_xFy_FL' 'no_Fy_sind' 'no_dF' 'rho_swap' 'no_lsd'
      'no_shift_interrupt' 'no_fuelcut' 'no_ellipse' 'no_yr_vel' 'beta_swap'
      'baero_swap'

Steady state (V2-T3, T.2):
  steady_residual(z, R, V, P, k) -> [vxd, vyd, rd]
  steady_solve(R, V, P, k, z0)   -> dict(ok, z, resid, feasible, reasons, eig, ...)
  v_max(R, P, k, ...)            -> dict(V_max, a_max, ...)   (bisection to 1e-6 m/s)
  a_max_oracle(R, rho_f, P=None, open_diff=True) -> dict   (V2-T3 config: open differential; adds 'limit')
  closed_form_a(R, P, k)         -> a*   (V2-T3c fixed-point algorithm)

Everything is float64 CPython (no numba), deliberately written term-by-term and
without any attempt to share structure with the other implementation.
"""
import math
import os

import numpy as np

try:  # yaml is only needed to read the parameter files
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
V2_PARAMS_FILE = os.path.join(_ROOT, "params_v2", "gt3.yaml")
V1_PARAMS_FILE = os.path.join(_ROOT, "params", "gt3.yaml")

WHEELS = ("FL", "FR", "RL", "RR")
V_ROLL = 0.5          # m/s, A11
VX_SLIP_MIN = 1.0     # m/s, A11 slip-angle denominator floor
LIM_MIN = 1e-9        # N, T.1.4 degenerate limit
PLATEAU_MARGIN = 1e-6  # V2-T3 r5 feasibility: F <= 2 min(l_RL, l_RR)(1 - 1e-6)

ALL_DROPS = ("mz_no_yFx", "mz_no_xFy_FL", "no_Fy_sind", "no_dF", "rho_swap",
             "no_lsd", "no_shift_interrupt", "no_fuelcut", "no_ellipse",
             "no_yr_vel", "beta_swap", "baero_swap")


# --------------------------------------------------------------------------- params
def _read_yaml(path):
    with open(path) as f:
        return yaml.safe_load(f)


def _norm(raw):
    """Plain python values; 'on'/'off' (or YAML booleans) -> bool for lat_transfer."""
    P = {}
    for k, v in raw.items():
        if isinstance(v, dict) and "value" in v:
            v = v["value"]
        P[k] = v
    lt = P.get("lat_transfer", True)
    if isinstance(lt, str):
        lt = lt.strip().lower() in ("on", "true", "yes", "1")
    P["lat_transfer"] = bool(lt)
    for k in ("m", "Iz", "lf", "lr", "h", "CdA", "ClA", "b_aero", "P_max", "Fd_max", "Fb_max",
              "beta_brake", "mu0_f", "mu0_r", "k_mu", "Fz0", "B_f", "C_f", "E_f", "B_r", "C_r",
              "E_r", "delta_max", "delta_dot_max", "Fx_dot_max", "rho", "g", "F_roll", "v0",
              "t_f", "t_r", "h_rf", "h_rr", "roll_dist_f", "omega_idle", "omega_max", "i_f",
              "R_w", "eta", "t_shift", "F_pre", "k_pwr", "v_eps"):
        if k in P:
            P[k] = float(P[k])
    if "gears" in P:
        P["gears"] = [float(x) for x in P["gears"]]
    if "torque_curve" in P:
        P["torque_curve"] = [[float(a), float(b)] for a, b in P["torque_curve"]]
    if "gear0" in P:
        P["gear0"] = int(P["gear0"])
    return P


def load_params(overrides=None):
    """params_v2/gt3.yaml (+ overrides dict) as a plain dict (this file's own loader)."""
    P = _norm(_read_yaml(V2_PARAMS_FILE))
    if overrides:
        P.update(overrides)
        P = _norm(P)
    return P


def v1_params():
    """v1 params/gt3.yaml as a plain dict (key 'mu0' instead of mu0_f/mu0_r)."""
    return {k: (v["value"] if isinstance(v, dict) and "value" in v else v)
            for k, v in _read_yaml(V1_PARAMS_FILE).items()}


def d0_params(extra=None):
    """T.1.11 degenerate configuration D0 (everything else from the v1 file)."""
    v1 = v1_params()
    P = load_params()
    for k in ("m", "Iz", "lf", "lr", "h", "CdA", "ClA", "b_aero", "P_max", "Fd_max", "Fb_max",
              "beta_brake", "k_mu", "Fz0", "B_f", "C_f", "E_f", "B_r", "C_r", "E_r",
              "delta_max", "delta_dot_max", "Fx_dot_max", "rho", "g", "F_roll", "v0"):
        P[k] = float(v1[k])
    P.update(dict(engine_model="const_power", gears=[1.0], i_f=1.0, R_w=1.0, eta=1.0,
                  omega_idle=1.0, omega_max=1e12, lat_transfer=False, t_f=0.0, t_r=0.0,
                  F_pre=0.0, k_pwr=0.0, mu0_f=float(v1["mu0"]), mu0_r=float(v1["mu0"]),
                  gear0=1))
    if extra:
        P.update(extra)
    return _norm(P)


# --------------------------------------------------------------------------- pieces
def _sign_clip(x, lo, hi):
    return lo if x < lo else (hi if x > hi else x)


def mu_w(Fz, mu0, P):
    """T.1.4: mu_w(Fz) = max(0, mu0_a (1 + k_mu (Fz - Fz0_w)/Fz0_w)), Fz0_w = Fz0/2."""
    Fz0w = 0.5 * P["Fz0"]
    return max(0.0, mu0 * (1.0 + P["k_mu"] * (Fz - Fz0w) / Fz0w))


def engine_torque(omega_e, P):
    tc = P["torque_curve"]
    w = [a for a, _ in tc]
    T = [b for _, b in tc]
    return float(np.interp(omega_e, w, T))   # np.interp holds end values outside the table


def engine_force(vx, k, P, ignore_fuelcut=False):
    """T.1.6: F_eng for engaged gear k (1-based).  Returns (F_eng, T_e, omega_e)."""
    if P.get("engine_model", "torque_curve") == "const_power":
        return P["P_max"] / max(vx, 1.0), float("nan"), float("nan")
    g = P["gears"][k - 1]
    vp = max(vx, 0.0)
    omega_e = max(P["omega_idle"], g * P["i_f"] * vp / P["R_w"])
    if omega_e > P["omega_max"] and not ignore_fuelcut:
        return 0.0, engine_torque(omega_e, P), omega_e
    Te = engine_torque(omega_e, P)
    return P["eta"] * Te * g * P["i_f"] / P["R_w"], Te, omega_e


def diff_split(F_r, dv, l_RL, l_RR, P):
    """T.1.7 steps 1-3 (r2).  Returns (F_RL, F_RR)."""
    lam = min(P["F_pre"] + P["k_pwr"] * F_r, 0.5 * F_r)
    bias = lam * math.tanh(abs(dv) / P["v_eps"])
    if dv >= 0.0:
        s_is_RL = True
        l_s, l_f = l_RL, l_RR
    else:
        s_is_RL = False
        l_s, l_f = l_RR, l_RL
    Fs_star = 0.5 * F_r + bias
    F_s = min(Fs_star, l_s)                                  # step 1
    F_f = min(F_r - F_s, l_f, F_s + 2.0 * lam)               # step 2
    F_s = min(F_r - F_f, l_s, F_f + 2.0 * lam)               # step 3
    return (F_s, F_f) if s_is_RL else (F_f, F_s)


def _mf_unit(alpha, B, C, E):
    """MF shape (peak 1): sin(C atan(B a - E (B a - atan(B a))))."""
    Ba = B * alpha
    return math.sin(C * math.atan(Ba - E * (Ba - math.atan(Ba))))


# --------------------------------------------------------------------------- wheel state
def ref_wheel_state(x, u, aux, P, drop=()):
    """Everything T.1.3-T.1.7 defines for one (x, u, aux).  See module docstring."""
    drop = set(drop)
    X, Y, psi, vx, vy, r = (float(v) for v in x)
    delta, Fx_cmd = float(u[0]), float(u[1])
    a_x_prev, a_y_prev = float(aux[0]), float(aux[1])
    k, k_star, tau_s = int(aux[2]), int(aux[3]), int(aux[4])
    m, g = P["m"], P["g"]
    lf, lr = P["lf"], P["lr"]
    L = lf + lr
    h = P["h"]
    rho_f = P["roll_dist_f"]
    b_aero = P["b_aero"]
    beta = P["beta_brake"]
    if "rho_swap" in drop:
        rho_f = 1.0 - rho_f
    if "baero_swap" in drop:
        b_aero = 1.0 - b_aero
    if "beta_swap" in drop:
        beta = 1.0 - beta
    rho_r = 1.0 - rho_f

    F_down = 0.5 * P["rho"] * P["ClA"] * vx * vx
    F_drag = 0.5 * P["rho"] * P["CdA"] * vx * vx
    F_roll_eff = P["F_roll"] * min(1.0, max(vx, 0.0) / V_ROLL)

    # ---- T.1.3 axle loads (clamped >= 0), lateral transfer, in/out split
    Fzf = max(0.0, m * g * lr / L - m * a_x_prev * h / L + b_aero * F_down)
    Fzr = max(0.0, m * g * lf / L + m * a_x_prev * h / L + (1.0 - b_aero) * F_down)
    if P["lat_transfer"] and "no_dF" not in drop:
        h_ra = (lr * P["h_rf"] + lf * P["h_rr"]) / L
        h_phi = h - h_ra
        dFf = m * a_y_prev * (rho_f * h_phi + (lr / L) * P["h_rf"]) / P["t_f"]
        dFr = m * a_y_prev * (rho_r * h_phi + (lf / L) * P["h_rr"]) / P["t_r"]
    else:
        dFf = dFr = 0.0

    def split(Fax, dF):
        Fin = max(0.0, Fax / 2.0 - abs(dF))
        Fout = Fax - Fin
        return Fin, Fout

    Fin_f, Fout_f = split(Fzf, dFf)
    Fin_r, Fout_r = split(Fzr, dFr)
    if a_y_prev >= 0.0:     # left turn: left wheels inside
        Fz = np.array([Fin_f, Fout_f, Fin_r, Fout_r])
    else:
        Fz = np.array([Fout_f, Fin_f, Fout_r, Fin_r])

    # ---- geometry
    xw = np.array([lf, lf, -lr, -lr])
    yw = np.array([P["t_f"] / 2, -P["t_f"] / 2, P["t_r"] / 2, -P["t_r"] / 2])
    dw = np.array([delta, delta, 0.0, 0.0])
    mu0 = np.array([P["mu0_f"], P["mu0_f"], P["mu0_r"], P["mu0_r"]])
    BCE = [(P["B_f"], P["C_f"], P["E_f"])] * 2 + [(P["B_r"], P["C_r"], P["E_r"])] * 2

    muw = np.array([mu_w(Fz[i], mu0[i], P) for i in range(4)])
    lim = muw * Fz

    # ---- T.1.6 powertrain, T.1.7 differential
    F_eng, Te, omega_e = engine_force(vx, k, P, ignore_fuelcut=("no_fuelcut" in drop))
    Fdrv_pre = np.zeros(4)
    Fx_w = np.zeros(4)
    F_r = 0.0
    diff = dict(dv=r * P["t_r"], lam=0.0, delta_bias=0.0, l_RL=lim[2], l_RR=lim[3],
                F_RL=0.0, F_RR=0.0)
    if Fx_cmd >= 0.0:
        interrupted = (tau_s > 0) and ("no_shift_interrupt" not in drop)
        F_r = 0.0 if interrupted else min(Fx_cmd, F_eng)
        dv = r * P["t_r"]
        if "no_lsd" in drop:
            F_RL = F_RR = min(0.5 * F_r, lim[2], lim[3])
            # (open differential variant: weak wheel limits the axle)
        else:
            F_RL, F_RR = diff_split(F_r, dv, lim[2], lim[3], P)
        lam = min(P["F_pre"] + P["k_pwr"] * F_r, 0.5 * F_r)
        diff = dict(dv=dv, lam=lam, delta_bias=lam * math.tanh(abs(dv) / P["v_eps"]),
                    l_RL=lim[2], l_RR=lim[3], F_RL=F_RL, F_RR=F_RR)
        Fdrv_pre[2], Fdrv_pre[3] = F_RL, F_RR
        Fx_w[2], Fx_w[3] = F_RL, F_RR
    else:
        Fx_w[0] = Fx_w[1] = 0.5 * beta * Fx_cmd
        Fx_w[2] = Fx_w[3] = 0.5 * (1.0 - beta) * Fx_cmd

    # ---- T.1.4 tyres
    Fx = np.zeros(4)
    Fy = np.zeros(4)
    alpha = np.zeros(4)
    vxw = np.zeros(4)
    vyw = np.zeros(4)
    for i in range(4):
        if "no_yr_vel" in drop:
            vxw[i] = vx
        else:
            vxw[i] = vx - yw[i] * r
        vyw[i] = vy + xw[i] * r
        alpha[i] = dw[i] - math.atan2(vyw[i], max(vxw[i], VX_SLIP_MIN))
        if lim[i] <= LIM_MIN:
            Fx[i] = 0.0
            Fy[i] = 0.0
            continue
        Fx[i] = _sign_clip(Fx_w[i], -lim[i], lim[i])
        Fy0 = lim[i] * _mf_unit(alpha[i], *BCE[i])
        if "no_ellipse" in drop:
            Fy[i] = Fy0
        else:
            q = Fx[i] / lim[i]
            Fy[i] = Fy0 * math.sqrt(max(0.0, 1.0 - q * q))
    cd = np.cos(dw)
    sd = np.sin(dw)
    if "no_Fy_sind" in drop:
        Fxb = Fx * cd
    else:
        Fxb = Fx * cd - Fy * sd
    Fyb = Fx * sd + Fy * cd

    # ---- T.1.5
    sumFx = float(np.sum(Fxb)) - F_drag - F_roll_eff
    sumFy = float(np.sum(Fyb))
    xFy = xw * Fyb
    if "mz_no_xFy_FL" in drop:
        xFy = xFy.copy()
        xFy[0] = 0.0
    if "mz_no_yFx" in drop:
        Mz = float(np.sum(xFy))
    else:
        Mz = float(np.sum(xFy - yw * Fxb))
    return dict(Fz=Fz, Fx=Fx, Fy=Fy, Fxb=Fxb, Fyb=Fyb, alpha=alpha, vx_w=vxw, vy_w=vyw,
                lim=lim, Fdrv_pre=Fdrv_pre, F_eng=F_eng, F_r=F_r, F_drag=F_drag,
                F_down=F_down, F_roll_eff=F_roll_eff, a_x=sumFx / m, a_y=sumFy / m, Mz=Mz,
                Fz_f_axle=Fzf, Fz_r_axle=Fzr, dF_f=dFf, dF_r=dFr, T_e=Te, omega_e=omega_e,
                diff=diff, mu_w=muw)


def ref_derivs_ws(x, u, aux, P, drop=()):
    ws = ref_wheel_state(x, u, aux, P, drop)
    psi, vx, vy, r = x[2], x[3], x[4], x[5]
    m = P["m"]
    Xd = vx * math.cos(psi) - vy * math.sin(psi)
    Yd = vx * math.sin(psi) + vy * math.cos(psi)
    vxd = ws["a_x"] + vy * r              # m(vxd - vy r) = sumFx
    vyd = ws["a_y"] - vx * r              # m(vyd + vx r) = sumFy
    rd = ws["Mz"] / P["Iz"]
    return np.array([Xd, Yd, r, vxd, vyd, rd, ws["a_x"]]), ws


def ref_derivs(x, u, aux, P, drop=()):
    return ref_derivs_ws(x, u, aux, P, drop)[0]


def ref_rk4_step(x, u, aux, P, h=1e-3):
    """One RK4 step, T.1.6 item 2 / T.1.9.  aux = (a_x, a_y, k, k*, tau_s) -> aux'.
    Gear command handling (T.1.6 item 1) is not part of the step."""
    x = np.asarray(x, float)
    a_x, a_y, k, ks, tau = aux
    ax = (a_x, a_y, k, ks, tau)

    def f(xx):
        d, ws = ref_derivs_ws(xx, u, ax, P)
        return d[:6], ws["a_x"], ws["a_y"]

    d1, ax1, ay1 = f(x)
    d2, ax2, ay2 = f(x + 0.5 * h * d1)
    d3, ax3, ay3 = f(x + 0.5 * h * d2)
    d4, ax4, ay4 = f(x + h * d3)
    xn = x + h / 6.0 * (d1 + 2 * d2 + 2 * d3 + d4)
    a_x_n = (ax1 + 2 * ax2 + 2 * ax3 + ax4) / 6.0
    a_y_n = (ay1 + 2 * ay2 + 2 * ay3 + ay4) / 6.0
    if xn[3] < 0.0:
        xn[3] = 0.0
    tau_n, k_n = int(tau), int(k)
    if tau_n > 0:
        tau_n -= 1
        if tau_n == 0:
            k_n = int(ks)
    return xn, (a_x_n, a_y_n, k_n, int(ks), tau_n)


# --------------------------------------------------------------------------- steady state (V2-T3)
def steady_state_vars(z, R, V):
    vy, delta, F = z
    vx = math.sqrt(max(V * V - vy * vy, 0.0))
    r = V / R
    return vx, vy, r, delta, F


def steady_eval(z, R, V, P, k):
    """Returns ([vxd, vyd, rd], ws)."""
    vx, vy, r, delta, F = steady_state_vars(z, R, V)
    aux = (-vy * r, vx * r, k, k, 0)
    d, ws = ref_derivs_ws([0.0, 0.0, 0.0, vx, vy, r], (delta, F), aux, P)
    return d[3:6], ws


def steady_residual(z, R, V, P, k):
    return steady_eval(z, R, V, P, k)[0]


def _stability_eigs(z, R, V, P, k, step=1e-6):
    """3x3 Jacobian (central differences, step 1e-6) of [vxd, vyd, rd] wrt (vx, vy, r)
    at fixed (delta, F) and frozen aux."""
    vx, vy, r, delta, F = steady_state_vars(z, R, V)
    aux = (-vy * r, vx * r, k, k, 0)
    s0 = np.array([vx, vy, r])

    def f(s):
        return ref_derivs([0.0, 0.0, 0.0, s[0], s[1], s[2]], (delta, F), aux, P)[3:6]

    J = np.zeros((3, 3))
    for j in range(3):
        sp, sm = s0.copy(), s0.copy()
        sp[j] += step
        sm[j] -= step
        J[:, j] = (f(sp) - f(sm)) / (2 * step)
    return np.linalg.eigvals(J), J


def steady_solve(R, V, P, k, z0, resid_tol=1e-8, xtol=1e-13, retries=True, jac_step=1e-6):
    """Solve for z = (vy, delta, F) at (R, V); evaluate feasibility (T.2 step 3)."""
    from scipy.optimize import root
    starts = [np.asarray(z0, float)]
    if retries:
        z0 = np.asarray(z0, float)
        for sc in ((1.0, 1.0, 0.7), (1.0, 1.0, 1.3), (0.5, 1.0, 1.0), (1.0, 0.7, 1.0)):
            starts.append(z0 * np.array(sc))
    best = None
    for s in starts:
        try:
            sol = root(lambda z: steady_residual(z, R, V, P, k), s, method="hybr", options={"xtol": xtol})
        except (ValueError, ArithmeticError):
            # Expected retry situation: a scaled starting point can drive hybr's trial iterates to
            # non-finite values (scipy raises ValueError for NaN/inf input) or into overflow / a math
            # domain error inside the contract formulas (OverflowError, ArithmeticError subclasses).
            # That start has simply failed; the next start (or the "no_root" verdict below) decides.
            # Anything else (TypeError, KeyError, AttributeError, ...) is a bug and propagates.
            continue
        res = float(np.max(np.abs(steady_residual(sol.x, R, V, P, k))))
        if best is None or res < best[1]:
            best = (sol.x, res)
        if res < resid_tol:
            break
    if best is None:                              # every start failed: no steady root found
        return dict(z=np.asarray(z0, float), resid=float("inf"), ok=False, feasible=False,
                    reasons=["no_root"], eig=None)
    z, res = best
    out = dict(z=z, resid=res, ok=False, feasible=False, reasons=[], eig=None)
    if not np.all(np.isfinite(z)) or abs(z[0]) >= V:
        out["reasons"].append("no_root")
        return out
    if res >= resid_tol:
        out["reasons"].append("no_root")
        return out
    out["ok"] = True
    vx, vy, r, delta, F = steady_state_vars(z, R, V)
    F_eng = engine_force(vx, k, P)[0]
    ws = steady_eval(z, R, V, P, k)[1]
    two_min_l = 2.0 * min(ws["lim"][2], ws["lim"][3])
    reasons = []
    if abs(delta) > P["delta_max"]:
        reasons.append("delta_max")
    # r5: the open-differential force F_RL = F_RR = min(F/2, l_RL, l_RR) stops growing with F beyond
    # F = 2 min(l); the residual then has zero partial derivative in F, so feasibility stops short of the plateau
    if not (0.0 <= F <= min(P["Fd_max"], F_eng) and F <= two_min_l * (1.0 - PLATEAU_MARGIN)):
        reasons.append("F_range")
    eig, _ = _stability_eigs(z, R, V, P, k, jac_step)
    out["eig"] = eig
    if not np.all(eig.real < 0.0):
        reasons.append("unstable")
    out["reasons"] = reasons
    out["feasible"] = not reasons
    out["vx"], out["vy"], out["r"], out["delta"], out["F"] = vx, vy, r, delta, F
    out["F_eng"] = F_eng
    out["F_over_Feng"] = F / F_eng if F_eng > 0.0 else float("inf")           # THR-T3-FENG premise quantity
    out["F_over_2minl"] = F / two_min_l if two_min_l > 0.0 else float("inf")  # plateau margin (T.13 item 6b)
    out["lim"] = np.array(ws["lim"])
    out["omega_e"] = ws["omega_e"]
    return out


def gear_for_T3(R, P, rule="max"):
    """k_T3 = max{k : omega_e(1.1 v0; k) <= 0.97 omega_max}, v0 = 40 sqrt(R/100).
    NOTE: gears are strictly decreasing, so omega_e falls as k rises and the literal 'max'
    rule is the top gear whenever it is satisfiable.  rule='min' gives the lowest gear
    (highest ratio) that satisfies the limit, for sensitivity checks only."""
    v0 = 40.0 * math.sqrt(R / 100.0)
    best = None
    for k in range(1, len(P["gears"]) + 1):
        w = max(P["omega_idle"], P["gears"][k - 1] * P["i_f"] * 1.1 * v0 / P["R_w"])
        if w <= 0.97 * P["omega_max"]:
            if rule == "max" or best is None:
                best = k
    if best is None:
        raise ValueError("no gear satisfies the T3 omega_e rule")
    return best


def v_max(R, P, k=None, dV=0.2, tol=1e-6, resid_tol=1e-8, xtol=1e-13, V_start=None, jac_step=1e-6):
    """T.2 V2-T3 step 4.  Continuation from 0.6 V0 in steps of dV, then bisection of the
    first infeasible interval to width < tol.  Returns a dict."""
    if k is None:
        k = gear_for_T3(R, P)
    V0 = 40.0 * math.sqrt(R / 100.0)
    V = 0.6 * V0 if V_start is None else V_start
    Fd0 = 0.5 * P["rho"] * P["CdA"] * V * V + P["F_roll"]
    z = np.array([0.0, (P["lf"] + P["lr"]) / R, Fd0])
    sol = steady_solve(R, V, P, k, z, resid_tol, xtol, True, jac_step)
    if not sol["feasible"]:
        raise RuntimeError(f"start point V={V} not feasible: {sol['reasons']}")
    lo, sol_lo = V, sol
    hi, sol_hi = None, None
    nsolves = 1
    while True:
        V_try = lo + dV
        s = steady_solve(R, V_try, P, k, sol_lo["z"], resid_tol, xtol, True, jac_step)
        nsolves += 1
        if s["feasible"]:
            lo, sol_lo = V_try, s
            if V_try > 3.0 * V0:
                raise RuntimeError("no infeasible V found")
        else:
            hi, sol_hi = V_try, s
            break
    while hi - lo >= tol:
        mid = 0.5 * (lo + hi)
        s = steady_solve(R, mid, P, k, sol_lo["z"], resid_tol, xtol, True, jac_step)
        nsolves += 1
        if s["feasible"]:
            lo, sol_lo = mid, s
        else:
            hi, sol_hi = mid, s
    V_max = lo   # last verified-feasible speed (interval width < tol)
    return dict(V_max=V_max, V_hi=hi, width=hi - lo, a_max=V_max * V_max / R, k=k, R=R,
                sol=sol_lo, sol_hi=sol_hi, nsolves=nsolves, reasons_at_hi=sol_hi["reasons"])


T3_OVERRIDES = {"F_pre": 0.0, "k_pwr": 0.0}      # V2-T3 setting: "開放差速" (open differential)


def t3_params(overrides=None):
    """Parameter set of the V2-T3 setting (T.2): defaults + open differential (F_pre = k_pwr = 0).
    The gear k_T3 is chosen by gear_for_T3 (fixed gear, no shifting); rho_f is set per case."""
    ov = dict(T3_OVERRIDES)
    if overrides:
        ov.update(overrides)
    return load_params(ov)


def _limit_type(reasons):
    """Limit type at the first infeasible V (SDD T.2 V2-T3, r5 naming):
    'no_root'  : no steady-state root (residual rejected) -- fold point, the tyre / force-balance limit
    'unstable' : a root exists but the 3x3 Jacobian has an eigenvalue with Re >= 0 -- loss of stability
    'delta_max', 'F_range' : steering or drive-force bound hit (V2-T3(a) forbids delta_max)."""
    for name in ("no_root", "unstable", "delta_max", "F_range"):
        if name in reasons:
            return name
    return "unknown"


LIMIT_KIND = {"no_root": "tyre", "unstable": "stability", "delta_max": "steering", "F_range": "drive_force"}


def a_max_oracle(R, rho_f, P=None, open_diff=True, **kw):
    """V2-T3 main reference [OR].  Default configuration is the one the clause prescribes: open
    differential (F_pre = k_pwr = 0), fixed gear k_T3, roll_dist_f = rho_f.  With open_diff=True
    (default) F_pre and k_pwr are forced to 0 even when a P dict is supplied; open_diff=False keeps P as
    given (only for sensitivity studies, never for the V2-T3 reference).
    Returns v_max()'s dict plus  limit  in {'no_root' (tyre limit), 'unstable' (loss of stability),
    'delta_max', 'F_range'},  limit_kind  (tyre / stability / steering / drive_force)  and  limit_reasons."""
    P = t3_params() if P is None else dict(P)
    if open_diff:
        P.update(T3_OVERRIDES)
    P["roll_dist_f"] = float(rho_f)
    out = v_max(R, P, **kw)
    out["limit_reasons"] = list(out["reasons_at_hi"])
    out["limit"] = _limit_type(out["reasons_at_hi"])
    out["limit_kind"] = LIMIT_KIND.get(out["limit"], "unknown")
    return out


# --------------------------------------------------------------------------- closed form (V2-T3c)
def _mf_inverse(q, B, C, E, alpha_pk):
    """S^{-1}(q): inverse of the MF shape on [0, alpha_pk] (S^{-1}(1) = alpha_pk)."""
    from scipy.optimize import brentq
    if q >= 1.0:
        return alpha_pk
    if q <= 0.0:
        return 0.0
    return brentq(lambda al: _mf_unit(al, B, C, E) - q, 0.0, alpha_pk, xtol=1e-15, rtol=1e-15)


def closed_form_inner(a, R, P, k, max_iter=300):
    """Inner fixed point of the V2-T3c closed form (SDD T.2 V2-T3, r5 text) at lateral acceleration `a`.
    Returns dict(Phi, s_f, q, vy, delta, F_r, a_x, converged, iters, lim, premise_Fr_half_le_minlim, premise_Fr_le_Feng)."""
    m = P["m"]
    lf, lr = P["lf"], P["lr"]
    L = lf + lr
    v = math.sqrt(a * R)
    r = v / R
    pk_f = _alpha_peak(P["B_f"], P["C_f"], P["E_f"])
    pk_r = _alpha_peak(P["B_r"], P["C_r"], P["E_r"])
    vy, delta, a_x, F_r, s_f = 0.0, L / R, 0.0, 0.0, 1.0
    q = 1.0
    converged = False
    lim = np.zeros(4)
    n_it = 0
    err = float("inf")
    for n_it in range(1, max_iter + 1):
        vx = math.sqrt(v * v - vy * vy)                                     # (1)
        a_y = vx * r
        # (2) four-wheel loads by T.1.3 for (a_x, a_y, v); left turn: a_y > 0, FL is the inner wheel
        F_down = 0.5 * P["rho"] * P["ClA"] * v * v
        Fzf = max(0.0, m * P["g"] * lr / L - m * a_x * P["h"] / L + P["b_aero"] * F_down)
        Fzr = max(0.0, m * P["g"] * lf / L + m * a_x * P["h"] / L + (1.0 - P["b_aero"]) * F_down)
        h_ra = (lr * P["h_rf"] + lf * P["h_rr"]) / L
        h_phi = P["h"] - h_ra
        rho_f = P["roll_dist_f"]
        dFf = m * a_y * (rho_f * h_phi + (lr / L) * P["h_rf"]) / P["t_f"]
        dFr = m * a_y * ((1.0 - rho_f) * h_phi + (lf / L) * P["h_rr"]) / P["t_r"]
        Fin_f = max(0.0, Fzf / 2.0 - abs(dFf))
        Fin_r = max(0.0, Fzr / 2.0 - abs(dFr))
        Fz = np.array([Fin_f, Fzf - Fin_f, Fin_r, Fzr - Fin_r])
        mu0 = (P["mu0_f"], P["mu0_f"], P["mu0_r"], P["mu0_r"])
        lim = np.array([mu_w(Fz[i], mu0[i], P) * Fz[i] for i in range(4)])
        cap_f = lim[0] + lim[1]
        cap_r = sum(lim[i] * math.sqrt(max(0.0, 1.0 - (F_r / 2.0 / lim[i]) ** 2)) for i in (2, 3) if lim[i] > 0.0)
        sd, cd = math.sin(delta), math.cos(delta)
        M_f = 0.5 * P["t_f"] * sd * min(s_f, 1.0) * (lim[0] - lim[1])        # (3)
        Fyb_f = (m * a_y * lr - M_f) / L                                     # (4)
        Fyb_r = (m * a_y * lf + M_f) / L
        s_f_new = Fyb_f / (cd * cap_f)                                       # (5)
        q = Fyb_r / cap_r if cap_r > 0.0 else float("inf")
        alpha_r = _mf_inverse(min(q, 1.0), P["B_r"], P["C_r"], P["E_r"], pk_r)       # (6)
        alpha_f = _mf_inverse(min(s_f_new, 1.0), P["B_f"], P["C_f"], P["E_f"], pk_f)
        vy_new = lr * r - vx * math.tan(alpha_r)                             # (7)
        delta_new = alpha_f + math.atan((vy_new + lf * r) / vx)
        a_x_new = -vy_new * r
        F_r_new = (0.5 * P["rho"] * P["CdA"] * v * v + P["F_roll"] + min(s_f_new, 1.0) * cap_f * math.sin(delta_new)
                   + m * a_x_new)
        err = abs(vy_new - vy) + abs(delta_new - delta) + 1e-3 * abs(F_r_new - F_r) + abs(s_f_new - s_f)
        vy, delta, a_x, F_r, s_f = vy_new, delta_new, a_x_new, F_r_new, s_f_new
        if err < 1e-9:
            converged = True
            break
    # premises are judged at the converged point (loads / limits of the last pass; F_r of the converged iterate)
    vx = math.sqrt(v * v - vy * vy)
    F_eng = engine_force(vx, k, P)[0]
    return dict(Phi=max(s_f, q), s_f=s_f, q=q, vy=vy, delta=delta, F_r=F_r, a_x=a_x, converged=converged,
                last_err=err, iters=n_it, lim=lim, premise_Fr_half_le_minlim=bool(F_r / 2.0 <= min(lim[2], lim[3])),
                premise_Fr_le_Feng=bool(F_r <= F_eng), Fr_half_over_minlim=F_r / 2.0 / min(lim[2], lim[3]),
                F_eng=F_eng)


def closed_form_a(R, P, k=None, lo=10.0, hi=19.0, width=1e-10, max_iter=300):
    """V2-T3c r5 closed form: a* = root of Phi(a) = 1 on [lo, hi] (bisection to width < 1e-10).
    Returns dict(a_star, Phi_lo, Phi_hi, grid_increasing, premise_ok, converged_all, inner (at a*), ...);
    the assertions (Phi(10) < 1 < Phi(19), strictly increasing on the 0.1 grid, premise) are made by the test."""
    if k is None:
        k = gear_for_T3(R, P)
    phi_lo = closed_form_inner(lo, R, P, k, max_iter)
    phi_hi = closed_form_inner(hi, R, P, k, max_iter)
    grid = [lo + 0.1 * i for i in range(int(round((hi - lo) / 0.1)) + 1)]
    phis = [closed_form_inner(a, R, P, k, max_iter) for a in grid]
    inc = all(phis[i + 1]["Phi"] > phis[i]["Phi"] for i in range(len(phis) - 1))
    all_conv = all(x["converged"] for x in phis)
    a_lo, a_hi = lo, hi
    while a_hi - a_lo >= width:
        mid = 0.5 * (a_lo + a_hi)
        if closed_form_inner(mid, R, P, k, max_iter)["Phi"] < 1.0:
            a_lo = mid
        else:
            a_hi = mid
    a_star = 0.5 * (a_lo + a_hi)
    inner = closed_form_inner(a_star, R, P, k, max_iter)
    return dict(a_star=a_star, Phi_lo=phi_lo["Phi"], Phi_hi=phi_hi["Phi"], grid_increasing=inc,
                converged_grid=all_conv, converged_at_root=inner["converged"], inner=inner,
                premise_ok=inner["premise_Fr_half_le_minlim"] and inner["premise_Fr_le_Feng"], k=k, R=R)


def _alpha_peak(B, C, E):
    """alpha at which the MF shape first reaches 1 (rising branch)."""
    from scipy.optimize import brentq
    f = lambda al: C * math.atan(B * al - E * (B * al - math.atan(B * al))) - math.pi / 2
    return brentq(f, 1e-6, 1.5)
