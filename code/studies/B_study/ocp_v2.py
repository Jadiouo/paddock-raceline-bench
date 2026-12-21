"""B_study R-B1: minimum-time periodic OCP on the v2 four-wheel car.  專精研究，不排名.

Arc-length domain, multiple shooting, one RK4 step per mesh interval, controls (d delta/dt, d Fx/dt) piecewise
constant, CasADi SX + IPOPT (MUMPS).  Structure follows v1 method B (read-only reference); the vehicle equations
follow ruler_v2/vehicle.py and SDD_v2 4.2 (comments carry the section number).

Models (SDD_v2_RB 2.3 / D-4):
  M3  smoke test: single-track (axle) model, longitudinal load transfer only, constant mu scale, envelope drive.
  M1  four wheels: per-wheel Fz (long. + lateral transfer, roll-centre heights, elastic split), per-wheel mu(Fz),
      per-wheel slip angle, friction ellipse, simplified LSD (smooth), brake split.  a_x, a_y are algebraic
      variables per node (held inside the RK4 step, as the ruler holds the previous step's values).
Drive: gear is NOT in the NLP.  The command Fx is bounded by the pre-computed best-gear envelope F_eff(vx)
(common.envelope, D-5) with shift-loss dips.  Non-smooth ruler pieces: inner-wheel lift clamp -> replaced by the
path constraint Fz_w >= FZ_MIN (never active in the ruler's sense); LSD min() -> softmin; per-wheel traction
limit inside the LSD -> the constraint |Fx_w| <= q_max lim_w.
"""
import time
from .common import *  # noqa: F401,F403
import casadi as ca

NX, NU = 7, 2
SC = np.array([1.0, 0.1, 50.0, 2.0, 0.5, 0.1, 1.0e4])
USC = np.array([0.5, 1.0e5])
ALSC = 10.0
FZ_MIN = 150.0       # N, lower bound on every wheel load (physical clamp never active)


def periodic_interp(s_new, s_grid, arr, L):
    s_new = np.mod(s_new, L)
    return np.interp(s_new, np.concatenate([s_grid, [L]]), np.concatenate([arr, [arr[0]]]))


def _mf(a, B, C, E):
    Ba = B * a
    return ca.sin(C * ca.atan(Ba - E * (Ba - ca.atan(Ba))))


def make_dynamics(p, model="M1", mu_scale=1.0, lsd=True, lat=True):
    m, Iz, lf, lr, h = p["m"], p["Iz"], p["lf"], p["lr"], p["h"]
    L = lf + lr
    rho, g = p["rho"], p["g"]
    CdA, ClA, ba, beta = p["CdA"], p["ClA"], p["b_aero"], p["beta_brake"]
    Froll, kmu, Fz0 = p["F_roll"], p["k_mu"], p["Fz0"]
    tf, tr = p["t_f"], p["t_r"]
    nal = 2 if model == "M1" else 1
    # R-B3: mu_scale may be a (front, rear) pair -> per-axle mu0 scaling (grip-estimator plan library)
    msf, msr = (mu_scale if isinstance(mu_scale, (tuple, list)) else (mu_scale, mu_scale))
    x = ca.SX.sym("x", NX)
    u = ca.SX.sym("u", NU)
    al = ca.SX.sym("al", nal)
    kap = ca.SX.sym("kap")
    n, xi, vx, vy, r, dl, Fx = [x[i] for i in range(NX)]
    ax = al[0]
    Fdrag = 0.5 * rho * CdA * vx ** 2                       # SDD 4.2.7
    Fdown = 0.5 * rho * ClA * vx ** 2
    Fzf = m * g * lr / L - m * ax * h / L + ba * Fdown      # SDD 4.2.3 axle loads
    Fzr = m * g * lf / L + m * ax * h / L + (1 - ba) * Fdown
    pos = 0.5 * (1.0 + ca.tanh(Fx / 150.0))                 # smooth drive/brake switch
    Fb = (1 - pos) * Fx
    Fdrv = pos * Fx
    cd, sd = ca.cos(dl), ca.sin(dl)
    eps = 1e-6

    if model == "M3":
        # ---- single-track, no lateral transfer; mu0 reduced by mu_scale (stand-in for the lateral-transfer loss)
        af = dl - ca.atan((vy + lf * r) / vx)
        ar = -ca.atan((vy - lr * r) / vx)
        muf = p["mu0_f"] * msf * (1 + kmu * (Fzf - Fz0) / Fz0)
        mur = p["mu0_r"] * msr * (1 + kmu * (Fzr - Fz0) / Fz0)
        mFf, mFr = muf * Fzf, mur * Fzr
        Fxf = beta * Fb
        Fxr = Fdrv + (1 - beta) * Fb
        qf, qr = Fxf / mFf, Fxr / mFr
        Fyf = mFf * _mf(af, p["B_f"], p["C_f"], p["E_f"]) * ca.sqrt(ca.fmax(1 - qf ** 2, 0) + eps)
        Fyr = mFr * _mf(ar, p["B_r"], p["C_r"], p["E_r"]) * ca.sqrt(ca.fmax(1 - qr ** 2, 0) + eps)
        sumFxb = Fxf * cd - Fyf * sd + Fxr
        sumFyb = Fxf * sd + Fyf * cd + Fyr
        Mz = lf * (Fxf * sd + Fyf * cd) - lr * Fyr
        resid = ca.vertcat(ax - (sumFxb - Fdrag - Froll) / m)
        aux = ca.vertcat(qf, qr, qf, qr, af, ar, af, ar, Fzf, Fzf, Fzr, Fzr)   # (q x4, alpha x4, Fz x4)
        ay_ = sumFyb / m
    else:
        ay = al[1]
        lat_f = float(lat)      # 1 = ruler; 0 < lat < 1 only as a homotopy stage (never reported as a result)
        if lat_f > 0:   # SDD 4.2.3 lateral transfer (signed): FL = Fz/2 - dF, FR = Fz/2 + dF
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
        lim = [mu0[i] * (1 + kmu * (Fz[i] - Fz0w) / Fz0w) * Fz[i] for i in range(4)]   # SDD 4.2.4
        # drive split SDD 4.2.6 (smooth): lam = softmin(F_pre + k_pwr F_r, F_r/2); Delta = lam tanh(dv/v_eps)
        lsd_f = float(lsd)      # 1 = ruler; 0 < lsd < 1 only as a homotopy stage
        if lsd_f > 0:
            a_ = p["F_pre"] + p["k_pwr"] * Fdrv
            b_ = 0.5 * Fdrv
            lam = 0.5 * (a_ + b_ - ca.sqrt((a_ - b_) ** 2 + 1.0))
            dv = r * tr
            Dl = lsd_f * lam * ca.tanh(dv / p["v_eps"])
        else:
            Dl = 0.0
        Fxw = [0.5 * beta * Fb, 0.5 * beta * Fb,
               0.5 * Fdrv + Dl + 0.5 * (1 - beta) * Fb,
               0.5 * Fdrv - Dl + 0.5 * (1 - beta) * Fb]
        xs = [lf, lf, -lr, -lr]
        ys = [0.5 * tf, -0.5 * tf, 0.5 * tr, -0.5 * tr]
        q, alpha, Fyw, Fxb, Fyb = [], [], [], [], []
        for i in range(4):
            di = dl if i < 2 else 0.0
            vxw = vx - ys[i] * r                                # SDD 4.2.4 wheel speeds
            vyw = vy + xs[i] * r
            a_i = di - ca.atan2(vyw, vxw)
            B, C, E = ((p["B_f"], p["C_f"], p["E_f"]) if i < 2 else (p["B_r"], p["C_r"], p["E_r"]))
            qi = Fxw[i] / lim[i]
            t_ = 1 - qi ** 2
            fy = lim[i] * _mf(a_i, B, C, E) * ca.sqrt(0.5 * (t_ + ca.sqrt(t_ ** 2 + 4e-6)))   # ellipse (smooth max(.,0))
            if i < 2:
                Fxb.append(Fxw[i] * cd - fy * sd)
                Fyb.append(Fxw[i] * sd + fy * cd)
            else:
                Fxb.append(Fxw[i])
                Fyb.append(fy)
            q.append(qi)
            alpha.append(a_i)
            Fyw.append(fy)
        sumFxb = sum(Fxb)
        sumFyb = sum(Fyb)
        Mz = sum(xs[i] * Fyb[i] - ys[i] * Fxb[i] for i in range(4))   # SDD 4.2.2
        resid = ca.vertcat(ax - (sumFxb - Fdrag - Froll) / m, ay - sumFyb / m)
        aux = ca.vertcat(*q, *alpha, *Fz)
        ay_ = sumFyb / m
    sumFx = sumFxb - Fdrag - Froll
    vxd = sumFx / m + vy * r
    vyd = sumFyb / m - vx * r
    rd = Mz / Iz
    sdot = (vx * ca.cos(xi) - vy * ca.sin(xi)) / (1 - kap * n)
    nd = vx * ca.sin(xi) + vy * ca.cos(xi)
    xid = r - kap * sdot
    xdot = ca.vertcat(nd, xid, vxd, vyd, rd, u[0], u[1])
    return ca.Function("dyn", [x, u, al, kap], [xdot / sdot, 1.0 / sdot, resid, aux])


def make_step(dyn, ds, nal):
    x = ca.SX.sym("x", NX)
    u = ca.SX.sym("u", NU)
    al = ca.SX.sym("al", nal)
    k0, km, k1 = ca.SX.sym("k0"), ca.SX.sym("km"), ca.SX.sym("k1")
    f1, t1, res, aux = dyn(x, u, al, k0)
    f2, t2, _, _ = dyn(x + 0.5 * ds * f1, u, al, km)
    f3, t3, _, _ = dyn(x + 0.5 * ds * f2, u, al, km)
    f4, t4, _, _ = dyn(x + ds * f3, u, al, k1)
    xn = x + ds / 6 * (f1 + 2 * f2 + 2 * f3 + f4)
    dT = ds / 6 * (t1 + 2 * t2 + 2 * t3 + t4)
    return ca.Function("step", [x, u, al, k0, km, k1], [xn, dT, res, aux])


def solve(track, init, model="M1", ds_target=4.0, margin=0.3, mu_scale=1.0, rate_frac=0.9, delta_frac=0.97,
          vmin=8.0, max_iter=500, tol=1e-6, verbose=5, reg_w=1e-5, alpha_max=0.14, alpha_max_r=0.12,
          q_max=0.99, lsd=True, lat=True, log=None, mu_strategy="adaptive", mu_init=0.1, guess=None,
          acc_tol=1e-4, bound_push=1e-6):
    """Periodic min-time OCP.  `init`: dict(s, n, xi, vx, vy, r, delta, Fx, ax[, ay]) on an arbitrary periodic
    s grid.  `guess`: a previous result dict (keys X, U, AL on mesh s) to warm start (mesh may differ)."""
    T, p = load(track)
    L = T.length
    N = int(round(L / ds_target))
    ds = L / N
    s = np.arange(N) * ds
    nal = 2 if model == "M1" else 1
    dyn = make_dynamics(p, model, mu_scale, lsd, lat)
    step = make_step(dyn, ds, nal)
    Fmap = step.map(N)
    kap0 = periodic_interp(s, T.s, T.kappa, L)
    kapm = periodic_interp(s + 0.5 * ds, T.s, T.kappa, L)
    kap1 = periodic_interp(s + ds, T.s, T.kappa, L)
    hw = 0.5 * p["width"]
    wl = periodic_interp(s, T.s, T.wL, L) - hw - margin
    wr = periodic_interp(s, T.s, T.wR, L) - hw - margin
    env = envelope(p)
    Fenv = ca.interpolant("Fenv", "bspline", [env["v"]], env["F_eff"])

    opti = ca.Opti()
    Z = opti.variable(NX, N)
    Uc = opti.variable(NU, N)
    A = opti.variable(nal, N)
    SCm = ca.DM(SC).reshape((NX, 1))
    X = Z * SCm
    U = Uc * ca.DM(USC).reshape((NU, 1))
    AL = A * ALSC
    xn, dT, res, aux = Fmap(X, U, AL, ca.DM(kap0).T, ca.DM(kapm).T, ca.DM(kap1).T)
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
    opti.subject_to((X[6, :] - Fenv.map(N)(X[2, :])) / 1e4 <= 0)         # best-gear envelope (D-5)
    opti.subject_to(opti.bounded(-rate_frac, U[0, :] / p["delta_dot_max"], rate_frac))
    opti.subject_to(opti.bounded(-rate_frac, U[1, :] / p["Fx_dot_max"], rate_frac))
    nq = 2 if model == "M3" else 4
    if model == "M3":
        qi, ai, fi = (0, 1), (4, 5), ()
    else:
        qi, ai, fi = (0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)
    for i in qi:
        opti.subject_to(opti.bounded(-q_max, aux[i, :], q_max))
    for k, i in enumerate(ai):
        am = alpha_max if k < (1 if model == "M3" else 2) else alpha_max_r
        opti.subject_to(opti.bounded(-am, aux[i, :], am))
    for i in fi:
        opti.subject_to(aux[i, :] >= FZ_MIN)
    opti.subject_to(opti.bounded(-6.0, X[3, :], 6.0))
    opti.subject_to(opti.bounded(-0.6, X[1, :], 0.6))

    # ---- initial guess
    if guess is not None:
        sg = guess["s"]
        Xg = np.vstack([periodic_interp(s, sg, guess["X"][i], L) for i in range(NX)])
        Ug = np.vstack([periodic_interp(s, sg, guess["U"][i], L) for i in range(NU)])
        ALg = np.vstack([periodic_interp(s, sg, guess["AL"][i], L) for i in range(nal)])
    else:
        keys = ("n", "xi", "vx", "vy", "r", "delta", "Fx")
        Xg = np.vstack([periodic_interp(s, init["s"], init[k], L) for k in keys])
        Fcap = np.interp(Xg[2], env["v"], env["F_eff"])
        Xg[6] = np.minimum(Xg[6], 0.95 * Fcap)
        vxg = Xg[2]
        dd = (np.roll(Xg[5], -1) - Xg[5]) / ds * vxg
        dF = (np.roll(Xg[6], -1) - Xg[6]) / ds * vxg
        Ug = np.vstack([np.clip(dd, -0.5, 0.5), np.clip(dF, -5e4, 5e4)])
        ALg = [periodic_interp(s, init["s"], init["ax"], L)]
        if nal == 2:
            ALg.append(periodic_interp(s, init["s"], init["ay"], L))
        ALg = np.vstack(ALg)
    opti.set_initial(Z, Xg / SC[:, None])
    opti.set_initial(Uc, Ug / USC[:, None])
    opti.set_initial(A, ALg / ALSC)

    opts = {"ipopt.max_iter": max_iter, "ipopt.tol": tol, "ipopt.print_level": verbose,
            "ipopt.linear_solver": "mumps", "ipopt.mu_strategy": mu_strategy,
            "ipopt.acceptable_tol": acc_tol, "ipopt.acceptable_iter": 10,
            "ipopt.hessian_approximation": "exact", "ipopt.nlp_scaling_method": "gradient-based",
            "ipopt.bound_push": bound_push, "ipopt.bound_frac": bound_push, "ipopt.mu_init": mu_init,
            "ipopt.warm_start_init_point": "no", "print_time": 0}
    if log:
        opts["ipopt.output_file"] = str(log)
    opti.solver("ipopt", opts)
    t0 = time.time()
    try:
        sol = opti.solve()
        get = sol.value
    except RuntimeError as e:
        print("IPOPT failed:", e, file=sys.stderr)
        get = opti.debug.value
    Xs, Us = get(X), get(U)
    ALs = np.atleast_2d(get(AL))
    Ts = float(get(Tlap))
    dTs = np.atleast_1d(get(dT))
    auxs = np.atleast_2d(get(aux))
    stats = opti.stats()
    try:
        inf_pr = float(stats["iterations"]["inf_pr"][-1])
    except Exception:
        inf_pr = float("nan")
    return dict(model=model, track=track, s=s, ds=ds, N=N, L=L, X=Xs, U=Us, AL=ALs, dT=dTs, aux=auxs, T=Ts,
                success=bool(stats.get("success", False)), status=stats.get("return_status"),
                iters=int(stats.get("iter_count", -1)), inf_pr=inf_pr, wall=time.time() - t0,
                margin=margin, mu_scale=mu_scale, lsd=lsd, lat=lat, alpha_max=alpha_max,
                alpha_max_r=alpha_max_r, q_max=q_max, rate_frac=rate_frac)


def consistent_alg(track, guess, iters=30):
    """(ax, ay) fixed point of the M1 force model at the nodes of `guess` (X: 7xN on guess['s'])."""
    T, p = load(track)
    dyn = make_dynamics(p, "M1")
    X, U = guess["X"], guess["U"]
    kap = periodic_interp(guess["s"], T.s, T.kappa, T.length)
    ax = guess["AL"][0].copy()
    ay = X[4] * X[2]
    f = dyn.map(X.shape[1])
    for _ in range(iters):
        al = np.vstack([ax, ay])
        _, _, res, _ = f(X, U, al, kap)
        res = np.array(res)
        ax, ay = ax - res[0], ay - res[1]
    return np.vstack([ax, ay])


def project(track, init, model="M3", ds_target=5.0, lsd=True, lat=1.0, mu_scale=1.0, max_iter=200, verbose=0):
    """Dynamically consistent start: least-squares projection of the reference-lap samples onto the multiple-shooting
    equalities (dynamics + algebraic residuals), path constraints ignored.  Returns a `guess` dict for solve()."""
    T, p = load(track)
    L = T.length
    N = int(round(L / ds_target))
    ds = L / N
    s = np.arange(N) * ds
    nal = 2 if model == "M1" else 1
    dyn = make_dynamics(p, model, mu_scale, lsd, lat)
    Fmap = make_step(dyn, ds, nal).map(N)
    k0 = periodic_interp(s, T.s, T.kappa, L)
    km = periodic_interp(s + 0.5 * ds, T.s, T.kappa, L)
    k1 = periodic_interp(s + ds, T.s, T.kappa, L)
    env = envelope(p)
    keys = ("n", "xi", "vx", "vy", "r", "delta", "Fx")
    Xg = np.vstack([periodic_interp(s, init["s"], init[k], L) for k in keys])
    Xg[6] = np.minimum(Xg[6], 0.95 * np.interp(Xg[2], env["v"], env["F_eff"]))
    vxg = Xg[2]
    Ug = np.vstack([np.clip((np.roll(Xg[5], -1) - Xg[5]) / ds * vxg, -0.5, 0.5),
                    np.clip((np.roll(Xg[6], -1) - Xg[6]) / ds * vxg, -5e4, 5e4)])
    ALg = [periodic_interp(s, init["s"], init["ax"], L)]
    if nal == 2:
        ALg.append(periodic_interp(s, init["s"], init["ay"], L))
    ALg = np.vstack(ALg)
    opti = ca.Opti()
    Z, Uc, A = opti.variable(NX, N), opti.variable(NU, N), opti.variable(nal, N)
    SCm = ca.DM(SC).reshape((NX, 1))
    X, U, AL = Z * SCm, Uc * ca.DM(USC).reshape((NU, 1)), A * ALSC
    xn, dT, res, aux = Fmap(X, U, AL, ca.DM(k0).T, ca.DM(km).T, ca.DM(k1).T)
    opti.subject_to(((xn - ca.horzcat(X[:, 1:], X[:, 0])) / SCm) == 0)
    opti.subject_to(res / ALSC == 0)
    opti.minimize(ca.sumsqr(Z - Xg / SC[:, None]) + 0.1 * ca.sumsqr(Uc - Ug / USC[:, None]) + 0.1 * ca.sumsqr(A - ALg / ALSC))
    opti.set_initial(Z, Xg / SC[:, None]); opti.set_initial(Uc, Ug / USC[:, None]); opti.set_initial(A, ALg / ALSC)
    opti.solver("ipopt", {"ipopt.max_iter": max_iter, "ipopt.print_level": verbose, "ipopt.linear_solver": "mumps",
                          "ipopt.hessian_approximation": "exact", "print_time": 0, "ipopt.tol": 1e-8})
    try:
        sol = opti.solve()
        get = sol.value
    except RuntimeError:
        get = opti.debug.value
    return dict(s=s, X=get(X), U=get(U), AL=np.atleast_2d(get(AL)))
