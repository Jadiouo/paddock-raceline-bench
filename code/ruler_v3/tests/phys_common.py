"""Shared, assert-free helpers of the physics tests (V2-T / V2-D / V2-P series).

No `assert` lives here (V2-G6 counts only asserts in test modules and in ruler_v3.tests.helpers); helpers either
return values or raise explicit exceptions.  Nothing here may relax a tolerance: tolerances are only used in the
test modules, through `tolerances.<NAME>` (V2-G3).

Implementation under test:  ruler_v3.vehicle / inputs / params / sim.   Independent oracle:  ruler_v3.tests.oracle.
"""
import math

import numpy as np

from ruler_v3 import inputs, params as prm, vehicle as veh
from ruler_v3.tests import oracle, tolerances

# fixed numerical constants of the contract (T.1.6 A11) that tests need but that are not parameters
V_ROLL = 0.5
H = 1e-3                    # integration step (T.1.9)
DT = 0.02                   # control step (T.1.9)
G_STD = 9.80665

# P11/P12 sampling box (T.4 V2-P11)
BOX = dict(vx=(0.5, 85.0), vy=(-6.0, 6.0), r=(-0.8, 0.8), delta=(-0.3, 0.3), ax=(-14.0, 10.0), ay=(-16.0, 16.0))


def make_params(overrides=None):
    """(p dict, kernel vector P) of the implementation under test with overrides."""
    p = prm.load_params(overrides)
    return p, prm.params_array(p)


def make_oracle_params(overrides=None):
    return oracle.load_params(overrides)


def ws_of(x, u, aux, P):
    return veh.wheel_state(x, u, aux, P)


def f_down(p, vx):
    return 0.5 * p["rho"] * p["ClA"] * vx * vx


def f_drag(p, vx):
    return 0.5 * p["rho"] * p["CdA"] * vx * vx


def f_roll_eff(p, vx):
    return p["F_roll"] * min(1.0, max(vx, 0.0) / V_ROLL)


def wheel_xy(p):
    """(x_i, y_i) of FL, FR, RL, RR  (T.1.1)."""
    return (np.array([p["lf"], p["lf"], -p["lr"], -p["lr"]]),
            np.array([p["t_f"] / 2, -p["t_f"] / 2, p["t_r"] / 2, -p["t_r"] / 2]))


def mu_w(p, mu0, Fz):
    """T.1.4 with Fz0_w = Fz0/2, test-local."""
    Fz0w = 0.5 * p["Fz0"]
    return np.maximum(0.0, mu0 * (1.0 + p["k_mu"] * (Fz - Fz0w) / Fz0w))


def mf_shape(alpha, B, C, E):
    """sin(C atan(B a - E (B a - atan(B a)))), test-local copy of T.1.4 (array-safe)."""
    Ba = B * alpha
    return np.sin(C * np.arctan(Ba - E * (Ba - np.arctan(Ba))))


def alpha_peak(B, C, E):
    """smallest positive alpha where the shape reaches 1: C atan(B a - E (B a - atan B a)) = pi/2."""
    lo, hi = 1e-6, 1.5
    f = lambda a: C * math.atan(B * a - E * (B * a - math.atan(B * a))) - math.pi / 2
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def rand_box_states(n, seed, p, with_shift=True, box=None):
    """n random (x, u, aux) in the V2-P11 sampling box (uniform).  Returns list of tuples
    (x[6], u(delta, Fx_cmd), aux(a_x, a_y, k, k*, tau_s))."""
    b = dict(BOX) if box is None else box
    rng = np.random.default_rng(seed)
    N = len(p["gears"])
    out = []
    for _ in range(n):
        vx = rng.uniform(*b["vx"])
        vy = rng.uniform(*b["vy"])
        r = rng.uniform(*b["r"])
        d = rng.uniform(*b["delta"])
        F = rng.uniform(-p["Fb_max"], p["Fd_max"])
        ax = rng.uniform(*b["ax"])
        ay = rng.uniform(*b["ay"])
        k = int(rng.integers(1, N + 1))
        tau = 37 if (with_shift and rng.uniform() < 0.2) else 0
        ks = min(N, k + 1) if tau else k
        out.append((np.array([0.0, 0.0, rng.uniform(-math.pi, math.pi), vx, vy, r]), (d, F), (ax, ay, k, ks, tau)))
    return out


def rk4_n(x, u, aux, P, n, h=H):
    """n implementation RK4 steps at constant (u, aux-update) -> (x, aux)."""
    for _ in range(n):
        x, aux = veh.rk4_step(x, u, aux, P, h)
    return x, aux


def axle_loads_ay_split(ws):
    """Per-axle (in, out) of a wheel_state result for a_y >= 0 convention: (FL, FR, RL, RR) -> arrays."""
    Fz = ws["Fz"]
    return Fz[0], Fz[1], Fz[2], Fz[3]


def vx_before_last_substep(sim, delta, Fx, gear):
    """vx at the start of the LAST 1 ms sub-step of the control step about to be taken (the state in which the
    logged forces of `Simulator(record=True)` were evaluated, sim.py docstring).  Re-runs the first 19 sub-steps
    on copies of the simulator state; `sim` itself is not modified.  Call BEFORE sim.step(delta, Fx, gear)."""
    from ruler_v3 import sim as simmod
    S = sim.S.copy()
    I = sim.I.copy()
    tcx = sim.tcx.copy()
    T = sim.track
    _, _, k, ks, tau = inputs.apply_gear_cmd(sim.aux(), gear, float(S[simmod.S_VX]), sim.P)
    I[simmod.I_KS] = ks
    I[simmod.I_TAU] = tau
    simmod.advance(S, I, float(delta), float(Fx), simmod.NSUB - 1, sim.P, T.x, T.y, T.theta, T.kappa, T.wL, T.wR,
                   T.ds, T.N, T.length, 0.5 * sim.p["width"], simmod.H, sim.tlim, np.zeros(simmod.N_OUT),
                   np.zeros(simmod.N_OUT), False, sim.laps, tcx, sim.E, sim._T3.copy(), sim._RS.copy())      # v3: road table, T3, RS arguments
    return float(S[simmod.S_VX])


def k_T2(p):
    """V2-T2a fixed gear: highest gear with omega_e(20 m/s) inside the torque table and F_eng >= 2 (F_drag + F_roll)."""
    tc = p["torque_curve"]
    v = 20.0
    best = None
    for k in range(1, len(p["gears"]) + 1):
        w = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * v / p["R_w"])
        if not (tc[0][0] <= w <= tc[-1][0]):
            continue
        Fe = p["eta"] * float(np.interp(w, [a for a, _ in tc], [b for _, b in tc])) * p["gears"][k - 1] * p["i_f"] / p["R_w"]
        if Fe >= 2.0 * (f_drag(p, v) + p["F_roll"]):
            best = k
    if best is None:
        raise RuntimeError("no gear satisfies the V2-T2a rule")
    return best


def pi_circle_run(p, P, delta, v_t, T_end, k, x0=None):
    """Constant steering `delta`, v1-style PI speed hold (V2-T2a: F = 800 e + 400 int(e) + F_drag(v_t) + F_roll,
    clipped to [0, Fd_max]), fixed gear k, 1 ms RK4, 20 ms ZOH.  Returns array (n_ctrl, 11):
    t, X, Y, psi, vx, vy, r, a_x, a_y, delta, F   (state AFTER each control step; aux = the held values)."""
    x = np.array([0.0, 0.0, 0.0, v_t, 0.0, 0.0]) if x0 is None else np.array(x0, float)
    aux = (0.0, 0.0, k, k, 0)
    integ = 0.0
    out = np.zeros((int(round(T_end / DT)), 11))
    ff = f_drag(p, v_t) + p["F_roll"]
    nsub = int(round(DT / H))
    for i in range(out.shape[0]):
        e = v_t - x[3]
        integ += e * DT
        F = min(max(800.0 * e + 400.0 * integ + ff, 0.0), p["Fd_max"])
        for _ in range(nsub):
            x, aux = veh.rk4_step(x, (delta, F), aux, P, H)
        out[i] = (round((i + 1) * DT, 9), x[0], x[1], x[2], x[3], x[4], x[5], aux[0], aux[1], delta, F)
    return out


# ------------------------------------------------------------------------------------------ acceleration / braking runs
def accel_run(p, P, v_targets, up_frac, t_max=60.0, oracle_params=None, h=H):
    """V2-P5 test controller on the implementation (vector level, straight, start vx = 0, gear 1):
        F_k = min(F_{k-1} + Fxdot dt, Fd_max), F_{-1} = 0;  gear_cmd = k+1 if tau = 0 and omega_e(vx) >= up_frac omega_max
        and k < N, else k  -- while shifting (tau > 0) the command is the target gear k* (T.1.8 row 7; the SDD text says k*
        since r6/r7, p1_issues item 2 is resolved).  Every command goes through inputs.check; rejects are collected, not hidden.
    With `oracle_params` the whole run uses the independent oracle (ref_rk4_step / ref_wheel_state) instead of the
    implementation (contract-exact cross-run, P is then only used for inputs.check / apply_gear_cmd).
    With `h` != H (the Richardson anchor of V2-P5, r6) the run integrates with step h; the torque interruption keeps its duration
    (tau, in steps, is scaled by H/h right after the command is applied).
    Returns dict(t=[first time vx >= target (linear inside the 1 ms step)], shifts=[(start_ms, end_ms, k_from, k_to)],
    n_zero_ms (1 ms steps with F_r == 0), rejects, n_ms)."""
    N = len(p["gears"])
    x = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    aux = (0.0, 0.0, 1, 1, 0)
    F_prev = 0.0
    times = [None] * len(v_targets)
    shifts, rejects = [], []
    n_zero = 0
    ms = 0
    open_shift = None
    for i in range(int(round(t_max / DT))):
        F_k = min(F_prev + p["Fx_dot_max"] * DT, p["Fd_max"])
        vx = float(x[3])
        k, ks, tau = int(aux[2]), int(aux[3]), int(aux[4])
        w_e = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * max(vx, 0.0) / p["R_w"])
        if tau > 0:
            cmd = ks
        elif w_e >= up_frac * p["omega_max"] and k < N:
            cmd = k + 1
        else:
            cmd = k
        reason = inputs.check((0.0, F_k, cmd), (0.0, F_prev, None), aux, P, vx=vx)
        if reason is not None:
            rejects.append((i, reason))
        tau_before = int(aux[4])
        aux = inputs.apply_gear_cmd(aux, cmd, vx, P)
        if tau_before == 0 and aux[4] > 0 and h != H:
            aux = (aux[0], aux[1], aux[2], aux[3], int(round(aux[4] * H / h)))
        if aux[4] > 0 and open_shift is None:
            open_shift = (ms, k, int(aux[3]))
        for _ in range(int(round(DT / h))):
            if oracle_params is None:
                F_r_now = veh.wheel_state(x, (0.0, F_k), aux, P)["F_r"]
            else:
                F_r_now = oracle.ref_wheel_state(x, (0.0, F_k), aux, oracle_params)["F_r"]
            if F_r_now == 0.0:
                n_zero += 1
            v_old = float(x[3])
            if oracle_params is None:
                x, aux = veh.rk4_step(x, (0.0, F_k), aux, P, h)
            else:
                x, aux = oracle.ref_rk4_step(x, (0.0, F_k), aux, oracle_params, h)
            ms += 1
            for j, tv in enumerate(v_targets):
                if times[j] is None and v_old < tv <= x[3]:
                    times[j] = (ms - 1) * h + h * (tv - v_old) / (float(x[3]) - v_old)
            if open_shift is not None and aux[4] == 0:
                shifts.append((open_shift[0], ms, open_shift[1], open_shift[2]))
                open_shift = None
        F_prev = F_k
        if all(t is not None for t in times):
            break
    return dict(t=times, shifts=shifts, n_zero_ms=n_zero, rejects=rejects, n_ms=ms)


def brake_run(p, P, k, frac, v0, v_stop, t_max=60.0):
    """V2-P6 test controller on the implementation: F_k = -min((k+1) Fxdot dt, frac Fb_max) (F_{-1} = 0), gear fixed,
    every command through inputs.check.  Distance by integrating X over the 1 ms steps; the last step is cut at
    v = v_stop by linear interpolation.  Returns dict(s, t, ax_ctrl (a_x after each control step), rejects)."""
    x = np.array([0.0, 0.0, 0.0, v0, 0.0, 0.0])
    aux = (0.0, 0.0, k, k, 0)
    F_prev = 0.0
    rejects, ax_log = [], []
    done = None
    nsub = int(round(DT / H))
    for i in range(int(round(t_max / DT))):
        F_k = -min((i + 1) * p["Fx_dot_max"] * DT, frac * p["Fb_max"])
        reason = inputs.check((0.0, F_k, k), (0.0, F_prev, None), aux, P, vx=float(x[3]))
        if reason is not None:
            rejects.append((i, reason))
        for j in range(nsub):
            x_old = x
            x, aux = veh.rk4_step(x, (0.0, F_k), aux, P, H)
            if x[3] <= v_stop:
                f = (x_old[3] - v_stop) / (x_old[3] - x[3])
                s = float(x_old[0] + f * (x[0] - x_old[0]))
                done = dict(s=s, t=(i * nsub + j) * H + f * H)
                break
        ax_log.append(float(aux[0]))
        F_prev = F_k
        if done is not None:
            break
    if done is None:
        raise RuntimeError("brake_run: vehicle did not reach the stop speed")
    done.update(ax_ctrl=np.array(ax_log), rejects=rejects)
    return done


def steady_vx_oracle(oP, vx, delta, k, z0=None):
    """V2-T2b / V2-P7(g) [OR]: exact steady state at FIXED vx and steering delta of the oracle contract.
    Unknowns (vy, r, F);  vx_dot = vy_dot = r_dot = 0 with a_x = -vy r, a_y = vx r.  scipy fsolve, xtol 1e-13.
    Returns dict(vy, r, F, resid (max |residual|), ier)."""
    from scipy.optimize import fsolve
    L = oP["lf"] + oP["lr"]
    if z0 is None:
        z0 = [0.0, vx * delta / L, 0.5 * oP["rho"] * oP["CdA"] * vx * vx + oP["F_roll"]]

    def res(z):
        vy, r, F = z
        d = oracle.ref_derivs([0.0, 0.0, 0.0, vx, vy, r], (delta, F), (-vy * r, vx * r, k, k, 0), oP)
        return d[3:6]
    z, info, ier, _ = fsolve(res, z0, xtol=tolerances.THR_ROOT_XTOL, full_output=True)
    return dict(vy=float(z[0]), r=float(z[1]), F=float(z[2]), resid=float(np.max(np.abs(res(z)))), ier=int(ier))


# ------------------------------------------------------------------------------------------ V2-T3 steady-state procedure (impl)


def t3_gear(p, R):
    """k_T3 = largest k with omega_e(1.1 v0; k) <= THR-UPFRAC omega_max (= top gear, SDD r5); v0 = 40 sqrt(R/100)."""
    v0 = 40.0 * math.sqrt(R / 100.0)
    best = None
    for k in range(1, len(p["gears"]) + 1):
        w = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * 1.1 * v0 / p["R_w"])
        if w <= tolerances.THR_UPFRAC * p["omega_max"]:
            best = k
    if best is None:
        raise RuntimeError("no gear satisfies the V2-T3 omega_e rule")
    return best


def impl_steady_residual(z, R, V, P, k):
    """[vx_dot, vy_dot, r_dot] of the IMPLEMENTATION at the steady-state candidate z = (vy, delta, F) on radius R, speed V."""
    vy, delta, F = z
    vx = math.sqrt(max(V * V - vy * vy, 0.0))
    r = V / R
    d = veh.derivs(np.array([0.0, 0.0, 0.0, vx, vy, r]), (delta, F), (-vy * r, vx * r, k, k, 0), P)[0]
    return d[3:6]


def impl_steady_solve(R, V, p, P, k, z0, stability=True):
    """V2-T3 procedure steps 1-3 on the implementation: root(hybr, xtol 1e-13), residual < 1e-8, feasibility, local stability.
    stability=False (V2-T3e, r7): step 3 (local stability) is not part of the feasibility test."""
    from scipy.optimize import root
    z0 = np.asarray(z0, float)
    starts = [z0] + [z0 * np.array(sc) for sc in ((1.0, 1.0, 0.7), (1.0, 1.0, 1.3), (0.5, 1.0, 1.0), (1.0, 0.7, 1.0))]
    best = None
    for s in starts:
        try:
            sol = root(lambda z: impl_steady_residual(z, R, V, P, k), s, method="hybr", options={"xtol": tolerances.THR_ROOT_XTOL})
        except (ValueError, ArithmeticError):
            continue                       # a failed start (non-finite trial iterate): try the next start
        res = float(np.max(np.abs(impl_steady_residual(sol.x, R, V, P, k))))
        if best is None or res < best[1]:
            best = (sol.x, res)
        if res < tolerances.THR_ROOT_RESID:
            break
    out = dict(ok=False, feasible=False, reasons=["no_root"], z=z0, resid=float("inf"))
    if best is None:
        return out
    z, res = best
    out.update(z=z, resid=res)
    if not np.all(np.isfinite(z)) or abs(z[0]) >= V or res >= tolerances.THR_ROOT_RESID:
        return out
    vy, delta, F = z
    vx = math.sqrt(V * V - vy * vy)
    r = V / R
    aux = (-vy * r, vx * r, k, k, 0)
    ws = veh.wheel_state(np.array([0.0, 0.0, 0.0, vx, vy, r]), (delta, F), aux, P)
    reasons = []
    two_min_l = 2.0 * min(ws["lim"][2], ws["lim"][3])
    if abs(delta) > p["delta_max"]:
        reasons.append("delta_max")
    if not (0.0 <= F <= min(p["Fd_max"], ws["F_eng"]) and F <= two_min_l * (1.0 - tolerances.THR_T3_PLATEAU)):
        reasons.append("F_range")
    s0 = np.array([vx, vy, r])
    J = np.zeros((3, 3))
    for j in range(3):
        def f(s):
            return veh.derivs(np.array([0.0, 0.0, 0.0, s[0], s[1], s[2]]), (delta, F), aux, P)[0][3:6]
        sp, sm = s0.copy(), s0.copy()
        sp[j] += tolerances.THR_JAC_STEP
        sm[j] -= tolerances.THR_JAC_STEP
        J[:, j] = (f(sp) - f(sm)) / (2 * tolerances.THR_JAC_STEP)
    eig = np.linalg.eigvals(J)
    if stability and not np.all(eig.real < 0.0):
        reasons.append("unstable")
    out.update(ok=True, feasible=not reasons, reasons=reasons, eig=eig, vx=vx, vy=vy, r=r, delta=delta, F=F,
               F_eng=float(ws["F_eng"]), F_over_Feng=F / float(ws["F_eng"]), F_over_2minl=F / two_min_l,
               lim=np.array(ws["lim"]))
    return out


def impl_v_max(R, p, P, k, stability=True):
    """V2-T3 step 4 on the implementation: continuation from 0.6 V0 in 0.2 m/s steps, bisection to width < 1e-6 m/s.
    Returns dict(V_max, a_max, limit (first infeasible reason at the upper end of the bracket), sol (feasible at V_max), ...)."""
    V0 = 40.0 * math.sqrt(R / 100.0)
    V = 0.6 * V0
    z = np.array([0.0, (p["lf"] + p["lr"]) / R, f_drag(p, V) + p["F_roll"]])
    sol = impl_steady_solve(R, V, p, P, k, z, stability)
    if not sol["feasible"]:
        raise RuntimeError(f"V2-T3: the start point V = {V} is not feasible: {sol['reasons']}")
    lo, sol_lo = V, sol
    hi, sol_hi = None, None
    while hi is None:
        V_try = lo + tolerances.THR_T3_DV
        s = impl_steady_solve(R, V_try, p, P, k, sol_lo["z"], stability)
        if s["feasible"]:
            lo, sol_lo = V_try, s
            if V_try > 3.0 * V0:
                raise RuntimeError("V2-T3: no infeasible V found")
        else:
            hi, sol_hi = V_try, s
    while hi - lo >= tolerances.THR_T3_WIDTH:
        mid = 0.5 * (lo + hi)
        s = impl_steady_solve(R, mid, p, P, k, sol_lo["z"], stability)
        if s["feasible"]:
            lo, sol_lo = mid, s
        else:
            hi, sol_hi = mid, s
    limit = "unknown"
    for name in ("no_root", "unstable", "delta_max", "F_range"):
        if name in sol_hi["reasons"]:
            limit = name
            break
    return dict(V_max=lo, a_max=lo * lo / R, width=hi - lo, limit=limit, sol=sol_lo, reasons_at_hi=sol_hi["reasons"], k=k)


def circle_hold_run(p, P, R, v_t, k, T_end=45.0):
    """V2-T3d closed-loop smoke controller (v1 style): radial + heading PI steering on a CCW circle of radius R through the
    origin (centre (0, R)), speed PI; gear k fixed; steering clipped to +-delta_max (a legal command).  Returns the last
    10 s as arrays (radial error, speed error, a_y = V r)."""
    L = p["lf"] + p["lr"]
    cx, cy = 0.0, R
    x = np.array([0.0, 0.0, 0.0, v_t, 0.0, 0.0])
    aux = (0.0, 0.0, k, k, 0)
    integ_e = 0.0
    integ_v = 0.0
    n = int(round(T_end / DT))
    rad = np.zeros(n)
    verr = np.zeros(n)
    ay = np.zeros(n)
    nsub = int(round(DT / H))
    for i in range(n):
        X, Y, psi, vx, vy, r = x
        rho = math.hypot(X - cx, Y - cy)
        e = rho - R
        theta_t = math.atan2(Y - cy, X - cx) + math.pi / 2.0
        dpsi = (psi - theta_t + math.pi) % (2.0 * math.pi) - math.pi
        integ_e = max(-10.0, min(10.0, integ_e + e * DT))
        d = math.atan(L / R) + 0.05 * e + 0.02 * integ_e - 1.5 * dpsi
        d = max(-p["delta_max"], min(p["delta_max"], d))
        ev = v_t - math.hypot(vx, vy)
        integ_v = max(-3000.0, min(3000.0, integ_v + ev * DT * 400.0))
        F = 1500.0 * ev + integ_v + f_drag(p, v_t) + p["F_roll"]
        F = max(-p["Fb_max"], min(p["Fd_max"], F))
        for _ in range(nsub):
            x, aux = veh.rk4_step(x, (d, F), aux, P, H)
        rad[i] = math.hypot(x[0] - cx, x[1] - cy) - R
        verr[i] = math.hypot(x[3], x[4]) - v_t
        ay[i] = math.hypot(x[3], x[4]) * x[5]
    tail = slice(n - 500, n)
    ok_finite = bool(np.all(np.isfinite(rad)) and np.all(np.isfinite(verr)))
    return dict(rad=rad[tail], verr=verr[tail], ay=ay[tail], finite=ok_finite)


# ------------------------------------------------------------------------------------------ frozen v1 / degenerate configuration D0
D0_V1_KEYS = ("m", "Iz", "lf", "lr", "h", "width", "CdA", "ClA", "b_aero", "P_max", "Fd_max", "Fb_max", "beta_brake", "k_mu",
              "Fz0", "B_f", "C_f", "E_f", "B_r", "C_r", "E_r", "delta_max", "delta_dot_max", "Fx_dot_max", "rho", "g",
              "F_roll", "v0")


def load_frozen_v1():
    """The frozen v1 copy (ruler_v3/tests/frozen_v1) imported with importlib as the package `ruler_v1_frozen`;
    returns a namespace (vehicle, sim, track, params)."""
    import importlib
    import importlib.util
    import sys
    import types
    from pathlib import Path
    name = "ruler_v1_frozen"
    if name not in sys.modules:
        d = Path(__file__).resolve().parent / "frozen_v1"
        spec = importlib.util.spec_from_file_location(name, d / "__init__.py", submodule_search_locations=[str(d)])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return types.SimpleNamespace(vehicle=importlib.import_module(name + ".vehicle"), sim=importlib.import_module(name + ".sim"),
                                 track=importlib.import_module(name + ".track"), params=importlib.import_module(name + ".params"))


def d0_overrides(v1p, extra=None):
    """T.1.11: overrides of the v2 parameters that give the degenerate configuration D0, from the v1 parameter dict `v1p`."""
    ov = {k: float(v1p[k]) for k in D0_V1_KEYS}
    ov.update(engine_model="const_power", gears=[1.0], i_f=1.0, R_w=1.0, eta=1.0, omega_idle=1.0, omega_max=1e12,
              lat_transfer="off", t_f=0.0, t_r=0.0, F_pre=0.0, k_pwr=0.0, mu0_f=float(v1p["mu0"]), mu0_r=float(v1p["mu0"]),
              gear0=1.0)
    if extra:
        ov.update(extra)
    return ov


def v1_advance(v1, x, ax, d, F, P1, n=20):
    """n frozen-v1 RK4 steps (1 ms) with the control (d, F) held; x = [X, Y, psi, vx, vy, r]; returns (x, ax)."""
    X, Y, ps, vx, vy, r = (float(v) for v in x)
    for _ in range(n):
        X, Y, ps, vx, vy, r, ax = v1.vehicle.rk4_step(X, Y, ps, vx, vy, r, d, F, ax, P1, H)
    return np.array([X, Y, ps, vx, vy, r]), ax


def v2_advance(x, aux, d, F, P2, n=20):
    for _ in range(n):
        x, aux = veh.rk4_step(x, (d, F), aux, P2, H)
    return x, aux


SA_AC, SA_KR, SA_FB_S, SA_V_LOW = 12.0, 0.2, 16000.0, 15.0     # SDD V2-D1 S-A': a_c, K_r, F_b,S, speed below which F ramps up
SA_X0S = ([0.0, 0.0, 0.0, 30.0, 0.0, 0.0], [0.0, 0.0, 0.3, 60.0, 0.5, 0.05], [0.0, 0.0, 0.0, 15.0, -0.3, 0.1])
SA_SEEDS = (20261006, 1, 2)


def run_sa_prime(v1, p1, P1, P2, seed, x0, n=3000, v2_variant=None):
    """V2-D1 sequence S-A' driven by the v1 state; the same controls are applied to v1 and to the v2 model (D0 parameter
    vector P2).  Returns dict(maxdiff[7] (X, Y, psi, vx, vy, r, a_x), min_vx, util_frac, controls (n, 2))."""
    rng = np.random.default_rng(seed)
    L = p1["lf"] + p1["lr"]
    dm, ddot, Fd, Fdot = p1["delta_max"], p1["delta_dot_max"], p1["Fd_max"], p1["Fx_dot_max"]
    x1 = np.array(x0, float)
    ax1 = 0.0
    x2 = x1.copy()
    aux2 = (0.0, 0.0, 1, 1, 0)
    w = d_prev = F_prev = 0.0
    md = np.zeros(7)
    min_vx = np.inf
    util = 0
    ctrls = np.zeros((n, 2))
    for k in range(n):
        u_d = float(rng.uniform(-1.0, 1.0))
        u_F = float(rng.uniform(-1.0, 1.0))
        vx_k, r_k = x1[3], x1[5]
        c_d = min(dm, L * SA_AC / max(vx_k, 5.0) ** 2)
        w = float(np.clip(w + u_d * ddot * DT, -c_d, c_d))
        d = float(np.clip(np.clip(w - SA_KR * r_k, -dm, dm), d_prev - ddot * DT, d_prev + ddot * DT))
        if vx_k < SA_V_LOW:
            F = float(np.clip(F_prev + Fdot * DT, -SA_FB_S, Fd))
        else:
            F = float(np.clip(F_prev + u_F * Fdot * DT, -SA_FB_S, Fd))
        d_prev, F_prev = d, F
        ctrls[k] = (d, F)
        x1, ax1 = v1_advance(v1, x1, ax1, d, F, P1)
        x2, aux2 = v2_advance(x2, aux2, d, F, P2)
        md = np.maximum(md, np.abs(np.append(x2, aux2[0]) - np.append(x1, ax1)))
        min_vx = min(min_vx, float(x1[3]))
        _, _, uf, ur, _, _ = v1.vehicle.diagnostics(x1[3], x1[4], x1[5], d, F, ax1, P1)
        util += int(max(uf, ur) >= tolerances.THR_D1_UTIL)
    return dict(maxdiff=md, min_vx=min_vx, util_count=util, n=n, controls=ctrls)


def sb_controls(p, F3=3000.0, T=9.0):
    """V2-D1 sequence S-B (open loop): full throttle 2 s; ramp to -Fb_max at the maximum rate and brake until 5 s; then 4 s
    of steering swept at the maximum rate between +-delta_max with Fx = F3 = 3000 N (SDD V2-D1 S-B, r6; ramped up from -Fb_max at the maximum
    rate, then held; V2-D4 uses the same sequence).  Returns (n, 2) array (delta, Fx)."""
    n = int(round(T / DT))
    out = np.zeros((n, 2))
    d = F = 0.0
    sweep = 1.0
    for k in range(n):
        t = k * DT
        if t < 2.0:
            F_t = p["Fd_max"]
        elif t < 5.0:
            F_t = -p["Fb_max"]
        else:
            F_t = F3
        F = float(np.clip(F_t, F - p["Fx_dot_max"] * DT, F + p["Fx_dot_max"] * DT))
        if t >= 5.0:
            d += sweep * p["delta_dot_max"] * DT
            if d >= p["delta_max"]:
                d, sweep = p["delta_max"], -1.0
            elif d <= -p["delta_max"]:
                d, sweep = -p["delta_max"], 1.0
        out[k] = (d, F)
    return out


def run_controls_both(v1, P1, P2, x0, controls):
    """apply a fixed (delta, Fx) sequence to v1 and to v2-D0; returns dict(maxdiff[7], min_vx (v1), traj_v1)."""
    x1 = np.array(x0, float)
    ax1 = 0.0
    x2 = x1.copy()
    aux2 = (0.0, 0.0, 1, 1, 0)
    md = np.zeros(7)
    min_vx = np.inf
    for d, F in controls:
        x1, ax1 = v1_advance(v1, x1, ax1, float(d), float(F), P1)
        x2, aux2 = v2_advance(x2, aux2, float(d), float(F), P2)
        md = np.maximum(md, np.abs(np.append(x2, aux2[0]) - np.append(x1, ax1)))
        min_vx = min(min_vx, float(x1[3]))
    return dict(maxdiff=md, min_vx=min_vx)
