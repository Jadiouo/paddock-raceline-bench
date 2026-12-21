"""T1-T3 (SDD §4.8): vehicle model against analytic solutions computed from
params/gt3.yaml inside the tests (nothing hardcoded)."""
import math

import numpy as np
from scipy.optimize import brentq

from ruler import vehicle as veh


# --------------------------------------------------------------------------
# helpers: 1 ms RK4 stepping with Python-level control (uses the ruler model)
# --------------------------------------------------------------------------
def drive(P, x0, ctrl, T, h=1e-3, dt=0.02):
    """ctrl(t, x) -> (delta, Fx) evaluated every dt (ZOH).  Returns x history
    sampled every dt as array (t, X, Y, psi, vx, vy, r, ax)."""
    X, Y, psi, vx, vy, r = x0
    ax = 0.0
    nsub = int(round(dt / h))
    out = []
    t = 0.0
    for k in range(int(round(T / dt))):
        d, F = ctrl(t, (X, Y, psi, vx, vy, r))
        for _ in range(nsub):
            X, Y, psi, vx, vy, r, ax = veh.rk4_step(X, Y, psi, vx, vy, r, d, F, ax, P, h)
        t += dt
        out.append((t, X, Y, psi, vx, vy, r, ax))
    return np.array(out)


def static_axle_loads(p, v):
    """Fz_f, Fz_r at constant speed v (a_x = 0): static + aero (SDD §4.2)."""
    L = p["lf"] + p["lr"]
    Fdown = 0.5 * p["rho"] * p["ClA"] * v * v
    Fzf = p["m"] * p["g"] * p["lr"] / L + p["b_aero"] * Fdown
    Fzr = p["m"] * p["g"] * p["lf"] / L + (1 - p["b_aero"]) * Fdown
    return Fzf, Fzr


def mu_of(p, Fz):
    return p["mu0"] * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])


# --------------------------------------------------------------------------
def test_T1_top_speed(p, P):
    """T1: full throttle on a long straight converges to the root of
    P_max = 1/2 rho CdA v^3 + F_roll v  (error < 0.5 %)."""
    f = lambda v: 0.5 * p["rho"] * p["CdA"] * v ** 3 + p["F_roll"] * v - p["P_max"]
    v_an = brentq(f, 10.0, 200.0, xtol=1e-12)
    x0 = np.array([0.0, 0.0, 0.0, p["v0"], 0.0, 0.0])
    x, ax = veh.rollout_const(x0, 0.0, p["Fd_max"], 400.0, 1e-3, P)
    v_sim = x[3]
    err = abs(v_sim - v_an) / v_an
    print(f"T1 analytic v_top = {v_an:.4f} m/s, simulated = {v_sim:.4f} m/s, rel err = {err:.2e}")
    assert abs(ax) < 1e-3, "not converged"
    assert err < 0.005


def test_T2_low_speed_steady_circle(p, P):
    """T2: steady circle at low speed vs r = v*delta / (L + K_us v^2).

    K_us = (m/L)(lr/Calpha_f - lf/Calpha_r) with the linear cornering stiffness
    of the Magic Formula at alpha -> 0:  Calpha = B*C*mu(Fz)*Fz  (d/dalpha of
    mu Fz sin(C atan(B alpha)) at 0; the E term vanishes at first order).
    Fz are the axle loads at the test speed with a_x = 0 (steady state, so no
    longitudinal transfer) INCLUDING the downforce at that speed, 1/2 rho ClA v^2
    split by b_aero (small but exact at v = 20 m/s).  The speed is held with a
    PI controller; the analytic r uses the measured steady vx.
    """
    L = p["lf"] + p["lr"]
    v_t = 20.0
    delta = 0.01
    Fzf, Fzr = static_axle_loads(p, v_t)
    Caf = p["B_f"] * p["C_f"] * mu_of(p, Fzf) * Fzf
    Car = p["B_r"] * p["C_r"] * mu_of(p, Fzr) * Fzr
    Kus = p["m"] / L * (p["lr"] / Caf - p["lf"] / Car)

    integ = [0.0]

    def ctrl(t, x):
        e = v_t - x[3]
        integ[0] += e * 0.02
        F = 800.0 * e + 400.0 * integ[0] + 0.5 * p["rho"] * p["CdA"] * v_t ** 2 + p["F_roll"]
        return delta, F

    hist = drive(P, [0, 0, 0, v_t, 0, 0], ctrl, 60.0)
    last = hist[-250:]                      # last 5 s
    assert np.ptp(last[:, 6]) < 1e-4 and np.ptp(last[:, 4]) < 1e-3, "not steady"
    vx = last[-1, 4]
    r_sim = last[-1, 6]
    r_an = vx * delta / (L + Kus * vx ** 2)
    err = abs(r_sim - r_an) / r_an
    print(f"T2 K_us = {Kus:.5f} s^2/m (>0 understeer); analytic r = {r_an:.6f} rad/s, "
          f"simulated = {r_sim:.6f} rad/s, rel err = {err:.2e}, a_y = {vx * r_sim / p['g']:.3f} g")
    assert Kus > 0
    assert err < 0.02


def mf_shape(alpha, B, C, E):
    """Normalised Magic Formula sin(C atan(B a - E (B a - atan(B a)))) (SDD §4.2)."""
    Ba = B * alpha
    return math.sin(C * math.atan(Ba - E * (Ba - math.atan(Ba))))


def analytic_max_lateral_acc(p, R):
    """Largest steady lateral acceleration a on a circle of radius R.

    Steady state: v_x_dot = v_y_dot = r_dot = 0, v ~ sqrt(a R), r = v/R.
    The model's longitudinal acceleration a_x = v_x_dot - vy r is NOT zero in a
    steady turn with body slip: a_x = -vy r (> 0 for vy < 0, a centripetal
    component along the body x axis), so the longitudinal load transfer
    (SDD §4.2 Fz with a_x) moves load to the rear: Fz_f -= m a_x h/L, Fz_r += m a_x h/L.
    Lateral force balance m a ~ Fy_f + Fy_r and yaw-moment balance
    Fy_f lf = Fy_r lr give the required axle forces Fy_f = m a lr/L,
    Fy_r = m a lf/L.  Each axle can deliver at most (the MF shape peaks at 1)
        Fy_max = mu(Fz) Fz sqrt(1 - (Fx/(mu(Fz) Fz))^2)
    with Fz = static load + downforce(v) + transfer from a_x = -vy r (load sensitivity per axle
    through mu(Fz)), Fx_f = 0.  The rear axle carries the longitudinal force
    that the x-balance requires in a steady turn,
        Fx_r = F_drag + F_roll + Fy_f sin(delta) - m vy r ,
    where -m vy r > 0 is the 'cornering drag' of the body-slip angle (vy < 0 at
    the limit): vy = lr r - vx tan(alpha_r) from the definition of alpha_r, with
    alpha_r the rear slip angle needed for Fy_r (alpha_pk at the limit, from
    inverting the MF shape); delta ~ L/R.  This friction-ellipse consumption
    reduces the rear capacity.  The weaker axle limits:
        a_f(v) = Fy_max,f L/(m lr),  a_r(v) = Fy_max,r L/(m lf);
    a* solves a = min(a_f, a_r) with v = sqrt(a R).
    Returns (a*, v*, limiting axle, mu_eff) with mu_eff = m a*/(m g + F_down(v*)),
    i.e. a* = mu_eff (m g + F_down)/m (SDD form).
    """
    from scipy.optimize import minimize_scalar
    L = p["lf"] + p["lr"]
    m, g = p["m"], p["g"]
    pk = minimize_scalar(lambda al: -mf_shape(al, p["B_r"], p["C_r"], p["E_r"]),
                         bounds=(1e-4, 0.6), method="bounded", options={"xatol": 1e-12})
    alpha_pk, shape_pk = pk.x, -pk.fun
    assert abs(shape_pk - 1.0) < 1e-9          # peak of sin() reached -> Fy_max = mu Fz

    info = {}

    def caps(a):
        v = math.sqrt(a * R)
        r = v / R
        Fyf_req = m * a * p["lr"] / L
        Fyr_req = m * a * p["lf"] / L
        base = 0.5 * p["rho"] * p["CdA"] * v * v + p["F_roll"] + Fyf_req * math.sin(L / R)
        Fdown = 0.5 * p["rho"] * p["ClA"] * v * v
        ax = 0.0
        Fxr = base
        for _ in range(60):                      # fixed point Fx_r, a_x <-> alpha_r <-> vy
            Fzf = m * g * p["lr"] / L - m * ax * p["h"] / L + p["b_aero"] * Fdown
            Fzr = m * g * p["lf"] / L + m * ax * p["h"] / L + (1 - p["b_aero"]) * Fdown
            muFzf, muFzr = mu_of(p, Fzf) * Fzf, mu_of(p, Fzr) * Fzr
            ell = math.sqrt(max(1e-12, 1 - (Fxr / muFzr) ** 2))
            q = min(1.0, Fyr_req / (muFzr * ell))
            if q >= 1.0:
                alpha_r = alpha_pk
            else:
                alpha_r = brentq(lambda al: mf_shape(al, p["B_r"], p["C_r"], p["E_r"]) - q,
                                 1e-9, alpha_pk, xtol=1e-14)
            vy = p["lr"] * r - v * math.tan(alpha_r)
            ax = -vy * r                         # steady: vx_dot = 0 -> a_x = -vy r
            Fxr = base + m * ax
        ell = math.sqrt(max(0.0, 1 - (Fxr / muFzr) ** 2))
        info.update(muFzf=muFzf, muFzr=muFzr, ell=ell, Fxr=Fxr, ax=ax)
        return muFzf * L / (m * p["lr"]), muFzr * ell * L / (m * p["lf"])

    f = lambda a: min(caps(a)) - a
    a_star = brentq(f, 1.0, 60.0, xtol=1e-12)
    af, ar = caps(a_star)
    v = math.sqrt(a_star * R)
    Fdown = 0.5 * p["rho"] * p["ClA"] * v * v
    return a_star, v, ("front" if af < ar else "rear"), m * a_star / (m * g + Fdown), dict(info, Fdown=Fdown)


def test_T3_limit_cornering(p, P):
    """T3: max steady lateral acceleration on a constant-radius circle vs the
    analytic per-axle friction limit (see analytic_max_lateral_acc docstring:
    load sensitivity per axle, yaw-moment balance, weaker axle limits, rear
    drive force consumes friction-ellipse capacity).  Equivalent to the SDD form
    a = mu_eff (m g + F_down)/m with mu_eff = m a*/(m g + F_down(v*)).

    Measurement: the car is driven on a circle of radius R by a feedback
    controller (radial + heading PI, speed PI) at a fixed target speed for 45 s;
    a target speed is 'held' if the radial error stays < 0.5 m and the speed
    within 0.3 m/s over the last 10 s.  Bisection on the target speed gives the
    fastest sustainable speed; a_y = V r (centripetal acceleration).
    """
    R = 100.0
    L = p["lf"] + p["lr"]
    a_an, v_an, axle, mu_eff, det = analytic_max_lateral_acc(p, R)

    def holds(v_t):
        cx, cy = 0.0, R                   # CCW circle through the origin, heading +x
        integ_e = [0.0]
        integ_v = [0.0]

        def ctrl(t, x):
            X, Y, psi, vx, vy, r = x
            rad = math.hypot(X - cx, Y - cy)
            e = rad - R                    # >0: outside -> steer left
            theta_t = math.atan2(Y - cy, X - cx) + math.pi / 2
            dpsi = (psi - theta_t + math.pi) % (2 * math.pi) - math.pi
            integ_e[0] += e * 0.02
            integ_e[0] = max(-10.0, min(10.0, integ_e[0]))
            d = math.atan(L / R) + 0.05 * e + 0.02 * integ_e[0] - 1.5 * dpsi
            d = max(-0.5, min(0.5, d))
            ev = v_t - math.hypot(vx, vy)
            integ_v[0] = max(-3000, min(3000, integ_v[0] + ev * 0.02 * 400.0))
            F = 1500.0 * ev + integ_v[0] + 0.5 * p["rho"] * p["CdA"] * v_t ** 2 + p["F_roll"]
            F = max(-p["Fb_max"], min(p["Fd_max"], F))
            return d, F

        hist = drive(P, [0, 0, 0, v_t, 0, 0], ctrl, 45.0)
        tail = hist[-500:]
        rad = np.hypot(tail[:, 1] - cx, tail[:, 2] - cy)
        V = np.hypot(tail[:, 4], tail[:, 5])
        ok = (np.max(np.abs(rad - R)) < 0.5 and np.max(np.abs(V - v_t)) < 0.3
              and np.all(np.isfinite(hist)))
        return ok, float(np.mean(V * tail[:, 6]))

    lo, hi = 0.7 * v_an, 1.3 * v_an
    assert holds(lo)[0], "cannot hold circle even at 0.7 v*"
    a_lo = holds(lo)[1]
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        ok, a = holds(mid)
        if ok:
            lo, a_lo = mid, a
        else:
            hi = mid
    err = abs(a_lo - a_an) / a_an
    print(f"T3 R={R} m; analytic a*={a_an:.4f} m/s^2 ({a_an / p['g']:.3f} g) at v*={v_an:.2f} m/s, "
          f"limiting axle={axle}, mu_eff={mu_eff:.4f}; measured a_y={a_lo:.4f} m/s^2 at v={lo:.2f} m/s; "
          f"rel err={err:.2e}")
    assert err < 0.03

    # Plain SDD closed form  a = mu_eff (m g + F_down)/m  with mu_eff = load-sensitive sum of the
    # axle frictions at the steady loads, mu_eff = (mu_f Fz_f + mu_r Fz_r e_r)/(Fz_f + Fz_r).
    # (i) naive: e_r = 1 (ignores the friction-ellipse use of the rear drive force).  OBSERVATION ONLY,
    #     NOT ASSERTED: it comes out ~3.2 % above the model (see ruler/README.md);
    # (ii) ellipse-aware: e_r = sqrt(1-(Fx_r/(mu_r Fz_r))^2) from the steady rear drive force -> asserted < 3 %.
    v_m = math.sqrt(a_lo * R)
    Fdown = 0.5 * p["rho"] * p["ClA"] * v_m ** 2
    tot = p["m"] * p["g"] + Fdown
    a_naive = (det["muFzf"] + det["muFzr"]) / tot * tot / p["m"]
    a_ell = (det["muFzf"] + det["muFzr"] * det["ell"]) / tot * tot / p["m"]
    print(f"T3 SDD closed form: naive mu_eff={(det['muFzf'] + det['muFzr']) / tot:.4f} -> a={a_naive:.4f} "
          f"({a_naive / a_lo - 1:+.2%}); ellipse-aware mu_eff={(det['muFzf'] + det['muFzr'] * det['ell']) / tot:.4f} "
          f"-> a={a_ell:.4f} ({a_ell / a_lo - 1:+.2%})")
    assert abs(a_ell - a_lo) / a_lo < 0.03
