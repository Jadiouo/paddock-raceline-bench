"""D13 prototype (SDD v3 s5.1, s3.9): minimum-time periodic OCP with the R6/R7a road terms (elevation, banking, vertical curvature)
on the v2 four-wheel car (model M1 only).  Copy of studies/B_study/ocp_v2.py with these changes (spec s3.9):
  * node data `road` = [kappa_h, sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z] (table values at s, s+ds/2, s+ds; NOT decision variables)
  * N_s = m (g cos mu cos phi + v^2 kappa_n) replaces m g in the axle loads;  gravity m g_x, m g_y in the body equations
  * l_dot = v_t / (1 - n Omega_z), s_dot = l_dot cos mu, xi_dot = r - Omega_z l_dot, n_dot = v_l;  d/ds = (d/dt)/s_dot
  * elevation homotopy lambda in [0, 1]: z -> lambda z (mu = atan(lambda tan mu), phi -> lambda phi, kappa_v scaled consistently); lambda = 0 is the v2 problem.
FZ_MIN, bounds, scaling and IPOPT options are those of ocp_v2.  專精研究，不排名 (specialist study, not ranked).
"""
import time
import numpy as np
import casadi as ca
from studies.B_study.common import *  # noqa: F401,F403
from studies.B_study.ocp_v2 import periodic_interp, _mf, NX, NU, SC, USC, ALSC, FZ_MIN

NROAD = 7


def road_table(T3, lam):
    """Arrays on the track grid for the elevation scale lam: kappa_h, sin/cos mu, sin/cos phi, kappa_n, Omega_z (SDD v3 s3.3)."""
    e = T3.elev
    g = np.tan(e["mu"])
    gl = lam * g
    mu = np.arctan(gl)
    phi = lam * e["phi"]
    kv = lam * e["kappa_v"] * ((1.0 + g * g) / (1.0 + gl * gl)) ** 1.5
    kh = T3.kappa
    cmu, smu, cphi, sphi = np.cos(mu), np.sin(mu), np.cos(phi), np.sin(phi)
    kg = kh * cmu * cmu
    Oz = kg * cphi - kv * sphi
    kn = kv * cphi + kg * sphi
    return np.vstack([kh, smu, cmu, sphi, cphi, kn, Oz])


def make_dynamics(p, mu_scale=1.0, lsd=True, lat=True):
    m, Iz, lf, lr, h = p["m"], p["Iz"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    rho, g = p["rho"], p["g"]
    CdA, ClA, ba, beta = p["CdA"], p["ClA"], p["b_aero"], p["beta_brake"]
    Froll, kmu, Fz0 = p["F_roll"], p["k_mu"], p["Fz0"]
    tf, tr = p["t_f"], p["t_r"]
    msf, msr = (mu_scale if isinstance(mu_scale, (tuple, list)) else (mu_scale, mu_scale))
    x = ca.SX.sym("x", NX)
    u = ca.SX.sym("u", NU)
    al = ca.SX.sym("al", 2)
    rd = ca.SX.sym("rd", NROAD)
    kap, smu, cmu, sphi, cphi, kn, Oz = [rd[i] for i in range(NROAD)]
    n, xi, vx, vy, r, dl, Fx = [x[i] for i in range(NX)]
    ax, ay = al[0], al[1]
    Fdrag = 0.5 * rho * CdA * vx ** 2
    Fdown = 0.5 * rho * ClA * vx ** 2
    Ns = m * (g * cmu * cphi + (vx ** 2 + vy ** 2) * kn)                 # SDD v3 s3.4: replaces m g
    Fzf = Ns * lr / L - m * ax * h / L + ba * Fdown
    Fzr = Ns * lf / L + m * ax * h / L + (1 - ba) * Fdown
    pos = 0.5 * (1.0 + ca.tanh(Fx / 150.0))
    Fb = (1 - pos) * Fx
    Fdrv = pos * Fx
    cd, sd = ca.cos(dl), ca.sin(dl)
    lat_f = float(lat)
    if lat_f > 0:
        h_ra = (lr * p["h_rf"] + lf * p["h_rr"]) / L
        h_phi = h - h_ra
        rf = p["roll_dist_f"]
        dFf = lat_f * m * ay * (rf * h_phi + (lr / L) * p["h_rf"]) / tf
        dFr = lat_f * m * ay * ((1 - rf) * h_phi + (lf / L) * p["h_rr"]) / tr
    else:
        dFf = dFr = 0.0
    Fz = [0.5 * Fzf - dFf, 0.5 * Fzf + dFf, 0.5 * Fzr - dFr, 0.5 * Fzr + dFr]
    Fz0w = 0.5 * Fz0
    mu0 = [p["mu0_f"] * msf, p["mu0_f"] * msf, p["mu0_r"] * msr, p["mu0_r"] * msr]
    lim = [mu0[i] * (1 + kmu * (Fz[i] - Fz0w) / Fz0w) * Fz[i] for i in range(4)]
    lsd_f = float(lsd)
    if lsd_f > 0:
        a_ = p["F_pre"] + p["k_pwr"] * Fdrv
        b_ = 0.5 * Fdrv
        lam = 0.5 * (a_ + b_ - ca.sqrt((a_ - b_) ** 2 + 1.0))
        dv = r * tr
        Dl = lsd_f * lam * ca.tanh(dv / p["v_eps"])
    else:
        Dl = 0.0
    Fxw = [0.5 * beta * Fb, 0.5 * beta * Fb, 0.5 * Fdrv + Dl + 0.5 * (1 - beta) * Fb, 0.5 * Fdrv - Dl + 0.5 * (1 - beta) * Fb]
    xs = [lf, lf, -lr, -lr]
    ys = [0.5 * tf, -0.5 * tf, 0.5 * tr, -0.5 * tr]
    q, alpha, Fxb, Fyb = [], [], [], []
    for i in range(4):
        di = dl if i < 2 else 0.0
        vxw = vx - ys[i] * r
        vyw = vy + xs[i] * r
        a_i = di - ca.atan2(vyw, vxw)
        B, C, E = ((p["B_f"], p["C_f"], p["E_f"]) if i < 2 else (p["B_r"], p["C_r"], p["E_r"]))
        qi = Fxw[i] / lim[i]
        t_ = 1 - qi ** 2
        fy = lim[i] * _mf(a_i, B, C, E) * ca.sqrt(0.5 * (t_ + ca.sqrt(t_ ** 2 + 4e-6)))
        if i < 2:
            Fxb.append(Fxw[i] * cd - fy * sd)
            Fyb.append(Fxw[i] * sd + fy * cd)
        else:
            Fxb.append(Fxw[i])
            Fyb.append(fy)
        q.append(qi)
        alpha.append(a_i)
    sumFxb = sum(Fxb)
    sumFyb = sum(Fyb)
    Mz = sum(xs[i] * Fyb[i] - ys[i] * Fxb[i] for i in range(4))
    resid = ca.vertcat(ax - (sumFxb - Fdrag - Froll) / m, ay - sumFyb / m)
    aux = ca.vertcat(*q, *alpha, *Fz)
    sumFx = sumFxb - Fdrag - Froll
    gx = -g * smu                                   # SDD v3 s3.4 gravity components in the road frame
    gy = g * cmu * sphi
    vxd = sumFx / m + vy * r + gx * ca.cos(xi) + gy * ca.sin(xi)
    vyd = sumFyb / m - vx * r - gx * ca.sin(xi) + gy * ca.cos(xi)
    rdot = Mz / Iz
    vt = vx * ca.cos(xi) - vy * ca.sin(xi)
    vl = vx * ca.sin(xi) + vy * ca.cos(xi)
    ldot = vt / (1 - n * Oz)
    sdot = ldot * cmu
    nd = vl
    xid = r - Oz * ldot
    xdot = ca.vertcat(nd, xid, vxd, vyd, rdot, u[0], u[1])
    return ca.Function("dyn", [x, u, al, rd], [xdot / sdot, 1.0 / sdot, resid, aux])


def make_step(dyn, ds):
    x = ca.SX.sym("x", NX)
    u = ca.SX.sym("u", NU)
    al = ca.SX.sym("al", 2)
    k0, km, k1 = ca.SX.sym("k0", NROAD), ca.SX.sym("km", NROAD), ca.SX.sym("k1", NROAD)
    f1, t1, res, aux = dyn(x, u, al, k0)
    f2, t2, _, _ = dyn(x + 0.5 * ds * f1, u, al, km)
    f3, t3, _, _ = dyn(x + 0.5 * ds * f2, u, al, km)
    f4, t4, _, _ = dyn(x + ds * f3, u, al, k1)
    xn = x + ds / 6 * (f1 + 2 * f2 + 2 * f3 + f4)
    dT = ds / 6 * (t1 + 2 * t2 + 2 * t3 + t4)
    return ca.Function("step", [x, u, al, k0, km, k1], [xn, dT, res, aux])


def _road_nodes(T3, lam, s, ds, L):
    R = road_table(T3, lam)
    f = lambda sh: np.vstack([periodic_interp(s + sh, T3.s, R[i], L) for i in range(NROAD)])
    return f(0.0), f(0.5 * ds), f(ds)


def solve(track, guess, lam=1.0, ds_target=3.0, margin=1.0, mu_scale=1.0, rate_frac=0.9, delta_frac=0.97, vmin=8.0, max_iter=500,
          tol=1e-6, verbose=0, reg_w=1e-2, alpha_max=0.08, alpha_max_r=0.07, q_max=0.85, lsd=True, lat=True, log=None,
          mu_strategy="adaptive", mu_init=1e-3, acc_tol=1e-4, bound_push=1e-6):
    """Periodic min-time OCP with elevation scale `lam`.  `guess`: result dict / npz fields (s, X, U, AL) of a previous solve (mesh may differ)."""
    import ruler_v3.track as trk3
    T3 = trk3.load_track(track)
    T, p = load(track)
    L = T.length
    N = int(round(L / ds_target))
    ds = L / N
    s = np.arange(N) * ds
    dyn = make_dynamics(p, mu_scale, lsd, lat)
    Fmap = make_step(dyn, ds).map(N)
    R0, Rm, R1 = _road_nodes(T3, lam, s, ds, L)
    hw = 0.5 * p["width"]
    wl = periodic_interp(s, T.s, T.wL, L) - hw - margin
    wr = periodic_interp(s, T.s, T.wR, L) - hw - margin
    env = envelope(p)
    Fenv = ca.interpolant("Fenv", "bspline", [env["v"]], env["F_eff"])
    opti = ca.Opti()
    Z = opti.variable(NX, N)
    Uc = opti.variable(NU, N)
    A = opti.variable(2, N)
    SCm = ca.DM(SC).reshape((NX, 1))
    X = Z * SCm
    U = Uc * ca.DM(USC).reshape((NU, 1))
    AL = A * ALSC
    xn, dT, res, aux = Fmap(X, U, AL, ca.DM(R0), ca.DM(Rm), ca.DM(R1))
    Xn = ca.horzcat(X[:, 1:], X[:, 0])
    opti.subject_to(((xn - Xn) / SCm) == 0)
    opti.subject_to(res / ALSC == 0)
    Tlap = ca.sum2(dT)
    reg = ca.sumsqr(U[0, :] / p["delta_dot_max"]) + ca.sumsqr(U[1, :] / p["Fx_dot_max"])
    opti.minimize(Tlap + reg_w * reg * ds)
    opti.subject_to(X[0, :] <= ca.DM(wl).T)
    opti.subject_to(X[0, :] >= -ca.DM(wr).T)
    opti.subject_to(opti.bounded(vmin, X[2, :], 95.0))
    opti.subject_to(opti.bounded(-delta_frac * p["delta_max"], X[5, :], delta_frac * p["delta_max"]))
    opti.subject_to(opti.bounded(-p["Fb_max"] / 1e4, X[6, :] / 1e4, p["Fd_max"] / 1e4))
    opti.subject_to((X[6, :] - Fenv.map(N)(X[2, :])) / 1e4 <= 0)
    opti.subject_to(opti.bounded(-rate_frac, U[0, :] / p["delta_dot_max"], rate_frac))
    opti.subject_to(opti.bounded(-rate_frac, U[1, :] / p["Fx_dot_max"], rate_frac))
    for i in (0, 1, 2, 3):
        opti.subject_to(opti.bounded(-q_max, aux[i, :], q_max))
    for k, i in enumerate((4, 5, 6, 7)):
        am = alpha_max if k < 2 else alpha_max_r
        opti.subject_to(opti.bounded(-am, aux[i, :], am))
    for i in (8, 9, 10, 11):
        opti.subject_to(aux[i, :] >= FZ_MIN)               # FZ_MIN kept: forbids lift-off at crests (s3.4a note: known difference to the ruler)
    opti.subject_to(opti.bounded(-6.0, X[3, :], 6.0))
    opti.subject_to(opti.bounded(-0.6, X[1, :], 0.6))
    sg = guess["s"]
    Xg = np.vstack([periodic_interp(s, sg, guess["X"][i], L) for i in range(NX)])
    Ug = np.vstack([periodic_interp(s, sg, guess["U"][i], L) for i in range(NU)])
    ALg = np.vstack([periodic_interp(s, sg, guess["AL"][i], L) for i in range(2)])
    opti.set_initial(Z, Xg / SC[:, None])
    opti.set_initial(Uc, Ug / USC[:, None])
    opti.set_initial(A, ALg / ALSC)
    opts = {"ipopt.max_iter": max_iter, "ipopt.tol": tol, "ipopt.print_level": verbose, "ipopt.linear_solver": "mumps",
            "ipopt.mu_strategy": mu_strategy, "ipopt.acceptable_tol": acc_tol, "ipopt.acceptable_iter": 10,
            "ipopt.hessian_approximation": "exact", "ipopt.nlp_scaling_method": "gradient-based", "ipopt.bound_push": bound_push,
            "ipopt.bound_frac": bound_push, "ipopt.mu_init": mu_init, "ipopt.warm_start_init_point": "no", "print_time": 0}
    if log:
        opts["ipopt.output_file"] = str(log)
    opti.solver("ipopt", opts)
    t0 = time.process_time()
    w0 = time.time()
    try:
        sol = opti.solve()
        get = sol.value
    except RuntimeError as e:
        print("IPOPT failed:", e, file=sys.stderr)
        get = opti.debug.value
    cpu = time.process_time() - t0
    stats = opti.stats()
    try:
        inf_pr = float(stats["iterations"]["inf_pr"][-1])
    except Exception:
        inf_pr = float("nan")
    return dict(track=track, lam=lam, s=s, ds=ds, N=N, L=L, X=get(X), U=get(U), AL=np.atleast_2d(get(AL)), dT=np.atleast_1d(get(dT)),
                aux=np.atleast_2d(get(aux)), T=float(get(Tlap)), success=bool(stats.get("success", False)), status=stats.get("return_status"),
                iters=int(stats.get("iter_count", -1)), inf_pr=inf_pr, cpu=cpu, wall=time.time() - w0, margin=margin)
