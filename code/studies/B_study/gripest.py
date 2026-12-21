"""R-B3 online grip estimator (SDD_v2_RB 3.3, D-6).  專精研究，不排名 (specialist study, not ranked).

Per 20 ms step the planar force/moment balance of the OBSERVED motion (finite differences of vx, vy, r over the step, with the
command that was applied) is compared with the same quantities predicted by a pure-Python copy of the nominal four-wheel
model (ruler_v2/vehicle.py wheel_core: per-wheel Fz with lateral transfer, mu_w(Fz), Magic Formula, friction ellipse, engine
+ LSD drive split, brake split).  The tyre side force of each axle is linear in that axle's mu0 scale (kappa), so

    Y_obs - Y_known = kf * Yf + kr * Yr          (lateral force balance)
    M_obs - M_known = kf * Mf + kr * Mr          (yaw moment balance)

with Yf, Yr, Mf, Mr the nominal-model axle contributions and *_known the terms that do not scale with kappa (longitudinal
forces).  Accumulated as 2x2 normal equations over the warm-up lap.
  E1: single kappa (kf = kr), the v1 method B assumption.
  E2: (kf, kr) as two unknowns with a ridge prior toward (1, 1) (the two equations are nearly collinear when both axles are
      unsaturated: only the transient (yaw acceleration) content separates them), reported with the condition number.
Pure function of the observation history: deterministic, no randomness, no access to the disturbance values.
"""
import math

import numpy as np

V_SLIP_MIN = 1.0
V_ROLL = 0.5


def _mf(alpha, B, C, E, lim):
    Ba = B * alpha
    return lim * math.sin(C * math.atan(Ba - E * (Ba - math.atan(Ba))))


class Model:
    """Nominal four-wheel force model (copy of ruler_v2/vehicle.py, SDD_v2 4.2)."""

    def __init__(self, p):
        self.p = p
        self.tw = [float(w) for w, _ in p["torque_curve"]]
        self.tt = [float(t) for _, t in p["torque_curve"]]

    def f_eng(self, vx, k):
        p = self.p
        w = max(p["omega_idle"], p["gears"][k - 1] * p["i_f"] * max(vx, 0.0) / p["R_w"])
        if w > p["omega_max"]:
            return 0.0
        te = float(np.interp(w, self.tw, self.tt))
        return p["eta"] * te * p["gears"][k - 1] * p["i_f"] / p["R_w"]

    def diff_split(self, F_r, dv, l_rl, l_rr):
        p = self.p
        lam = min(p["F_pre"] + p["k_pwr"] * F_r, 0.5 * F_r)
        delta = lam * math.tanh(abs(dv) / p["v_eps"])
        if dv >= 0.0:
            l_s, l_f = l_rl, l_rr
        else:
            l_s, l_f = l_rr, l_rl
        Fs = min(0.5 * F_r + delta, l_s)
        Ff = min(F_r - Fs, l_f, Fs + 2.0 * lam)
        Fs = min(F_r - Ff, l_s, Ff + 2.0 * lam)
        return (Fs, Ff) if dv >= 0.0 else (Ff, Fs)

    def terms(self, vx, vy, r, delta, Fx_cmd, ax, ay, k, shifting, kf=1.0, kr=1.0):
        """Returns dict(Y_known, Yf, Yr, M_known, Mf, Mr, qmax, minFz).  kappa = (kf, kr) axle mu0 scales (default nominal 1).
        R-B4: also 'X' = total body-x force (incl. drag, rolling resistance) for the observer's state prediction."""
        p = self.p
        m, lf, lr, g, h = p["m"], p["lf"], p["lr"], p["g"], p["h"]
        L = lf + lr
        F_down = 0.5 * p["rho"] * p["ClA"] * vx * vx
        Fzf = max(m * g * lr / L - m * ax * h / L + p["b_aero"] * F_down, 0.0)
        Fzr = max(m * g * lf / L + m * ax * h / L + (1.0 - p["b_aero"]) * F_down, 0.0)
        h_ra = (lr * p["h_rf"] + lf * p["h_rr"]) / L
        h_phi = h - h_ra
        rf = p["roll_dist_f"]
        dFf = m * ay * (rf * h_phi + (lr / L) * p["h_rf"]) / p["t_f"]
        dFr = m * ay * ((1.0 - rf) * h_phi + (lf / L) * p["h_rr"]) / p["t_r"]
        inf_ = max(0.0, 0.5 * Fzf - abs(dFf)); outf = Fzf - inf_
        inr = max(0.0, 0.5 * Fzr - abs(dFr)); outr = Fzr - inr
        if ay >= 0.0:
            Fz = (inf_, outf, inr, outr)
        else:
            Fz = (outf, inf_, outr, inr)
        Fz0w = 0.5 * p["Fz0"]
        lim = []
        for i in range(4):
            mu0 = p["mu0_f"] * kf if i < 2 else p["mu0_r"] * kr
            mu = max(0.0, mu0 * (1.0 + p["k_mu"] * (Fz[i] - Fz0w) / Fz0w))
            lim.append(mu * Fz[i])
        d = [0.0, 0.0, 0.0, 0.0]
        if Fx_cmd >= 0.0:
            if not shifting:
                F_r = min(Fx_cmd, self.f_eng(vx, k))
                d[2], d[3] = self.diff_split(F_r, r * p["t_r"], lim[2], lim[3])
        else:
            d[0] = d[1] = 0.5 * p["beta_brake"] * Fx_cmd
            d[2] = d[3] = 0.5 * (1.0 - p["beta_brake"]) * Fx_cmd
        xs = (lf, lf, -lr, -lr)
        ys = (0.5 * p["t_f"], -0.5 * p["t_f"], 0.5 * p["t_r"], -0.5 * p["t_r"])
        cd, sd = math.cos(delta), math.sin(delta)
        Yk = Yf = Yr = Mk = Mf = Mr = 0.0
        Xs = -(0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"])
        qmax = 0.0
        yuf = yur = 0.0
        for i in range(4):
            if lim[i] <= 1e-9:
                continue
            di = delta if i < 2 else 0.0
            vxw = vx - ys[i] * r
            vyw = vy + xs[i] * r
            alpha = di - math.atan2(vyw, max(vxw, V_SLIP_MIN))
            fxw = min(max(d[i], -lim[i]), lim[i])
            q = fxw / lim[i]
            qmax = max(qmax, abs(q))
            if i < 2:
                fy0 = _mf(alpha, p["B_f"], p["C_f"], p["E_f"], lim[i])
            else:
                fy0 = _mf(alpha, p["B_r"], p["C_r"], p["E_r"], lim[i])
            fy = fy0 * math.sqrt(max(0.0, 1.0 - q * q))
            if i < 2:
                yuf += abs(fy0)
            else:
                yur += abs(fy0)
            Xs += fxw * cd - fy * sd if i < 2 else fxw
            if i < 2:
                Yk += fxw * sd
                Yf += fy * cd
                Mk += xs[i] * fxw * sd - ys[i] * fxw * cd
                Mf += fy * (xs[i] * cd + ys[i] * sd)
            else:
                Mk += -ys[i] * fxw
                Yr += fy
                Mr += xs[i] * fy
        return dict(Yk=Yk, Yf=Yf, Yr=Yr, Mk=Mk, Mf=Mf, Mr=Mr, qmax=qmax, Fzmin=min(Fz), limf=lim[0] + lim[1], limr=lim[2] + lim[3],
                    yuf=yuf, yur=yur, X=Xs)


class GripEst:
    def __init__(self, p, dt=0.02, sig_y=500.0, sig_m=700.0, prior_sd=0.08, q_skip=0.7, y_min=800.0, noise_r=0.0, noise_ay=0.0, seed=0,
                 nuis=False, sd_bvy=0.3, sd_br=0.01, huber=None):
        self.p = p
        self.nuis = bool(nuis)                  # R-B4 A1: extra nuisance parameters (vy bias, r bias) in the regression
        self.npar = 4 if nuis else 2
        self.prior_x = np.array([1.0, 1.0, 0.0, 0.0])[:self.npar]
        self.prior_p = np.array([1.0 / prior_sd ** 2, 1.0 / prior_sd ** 2, 1.0 / sd_bvy ** 2, 1.0 / sd_br ** 2])[:self.npar]
        self.huber = huber                      # None, or threshold (in sigma units) of a Huber weight on the normalised residuals
        self.last_x = None
        self.log = None                         # dev: list to collect per-sample regressors
        self.dt = dt
        self.mod = Model(p)
        self.sy, self.sm = sig_y, sig_m
        self.prior_sd = prior_sd
        self.q_skip = q_skip
        self.y_min = y_min
        self.prev = None
        self.xf_prev = None
        self.A = np.zeros((self.npar, self.npar))      # normal equations in (kf, kr[, b_vy, b_r])
        self.b = np.zeros(self.npar)
        self.n = 0
        self.skipped = 0
        self.ax = 0.0
        self.ay = 0.0
        self.noise_r, self.noise_ay = noise_r, noise_ay      # dev-only measurement noise (gyro [rad/s] on r, accelerometer [m/s^2] on a_y)
        self.rng = np.random.default_rng(seed)

    def update(self, obs, xf=None):
        rn = obs["r"] + (self.rng.normal(0, self.noise_r) if self.noise_r else 0.0)
        cur = (obs["vx"], obs["vy"], rn, int(obs["gear"]), int(obs["shift_left_ms"]))
        pv = self.prev
        self.prev = cur
        if pv is None:
            return
        p, dt = self.p, self.dt
        vx0, vy0, r0, k0, tau0 = pv
        vx1, vy1, r1, k1, tau1 = cur
        if vx1 < 5.0 or vx0 < 5.0:
            return
        vxm, vym, rm = 0.5 * (vx0 + vx1), 0.5 * (vy0 + vy1), 0.5 * (r0 + r1)
        Y_obs = p["m"] * ((vy1 - vy0) / dt + vxm * rm)
        # xf = ((vx, vy, r) filtered at the previous aligned step, same at this step): the model is evaluated at the filtered mid-step state
        vxf, vyf, rf = vxm, vym, rm
        if xf is not None and self.xf_prev is not None:
            vxf, vyf, rf = (0.5 * (self.xf_prev[i] + xf[i]) for i in range(3))
        if xf is not None:
            self.xf_prev = xf
        if self.noise_ay:
            Y_obs += p["m"] * self.rng.normal(0, self.noise_ay)
        M_obs = p["Iz"] * (r1 - r0) / dt
        ax = (vx1 - vx0) / dt - vym * rm
        ay = Y_obs / p["m"]
        self.ax, self.ay = ax, ay
        shifting = tau0 > 0 or tau1 > 0
        t = self.mod.terms(vxf, vyf, rf, obs["delta_prev"], obs["Fx_prev"], ax, ay, k0, shifting)
        if t["qmax"] > self.q_skip or t["Fzmin"] < 300.0 or abs(t["Yf"]) + abs(t["Yr"]) < self.y_min:
            self.skipped += 1
            return
        phi_y = np.array([t["Yf"], t["Yr"]]) / self.sy
        phi_m = np.array([t["Mf"], t["Mr"]]) / self.sm
        wy = wm = 1.0
        if self.nuis:
            dv = 0.05
            t2 = self.mod.terms(vxf, vyf + dv, rf, obs["delta_prev"], obs["Fx_prev"], ax, ay, k0, shifting)
            dY = ((t2["Yk"] + t2["Yf"] + t2["Yr"]) - (t["Yk"] + t["Yf"] + t["Yr"])) / dv
            dM = ((t2["Mk"] + t2["Mf"] + t2["Mr"]) - (t["Mk"] + t["Mf"] + t["Mr"])) / dv
            phi_y = np.concatenate([phi_y, [-dY / self.sy, p["m"] * vxm / self.sy]])
            phi_m = np.concatenate([phi_m, [-dM / self.sm, 0.0]])
        if self.log is not None:
            self.log.append((phi_y.copy(), phi_m.copy(), (Y_obs - t['Yk']) / self.sy, (M_obs - t['Mk']) / self.sm, t['yuf'] / max(t['limf'], 1.0), t['yur'] / max(t['limr'], 1.0), t['qmax'], vxm, ay))
        self.A += np.outer(phi_y, phi_y) + np.outer(phi_m, phi_m)
        self.b += phi_y * (Y_obs - t["Yk"]) / self.sy + phi_m * (M_obs - t["Mk"]) / self.sm
        self.n += 1

    # ------------------------------------------------------------------
    def e2(self):
        """(kf, kr) ridge solution toward (1, 1)  [R-B4 with nuis: joint solution with (b_vy, b_r) and their priors]."""
        if self.nuis:
            Lam = np.diag(self.prior_p)
            x = np.linalg.solve(self.A + Lam, self.b + Lam @ self.prior_x)
            self.last_x = x
            return float(x[0]), float(x[1])
        lam = 1.0 / self.prior_sd ** 2
        A = self.A + lam * np.eye(2)
        x = np.linalg.solve(A, self.b + lam * np.ones(2))
        return float(x[0]), float(x[1])

    def sigma(self):
        """Posterior standard deviation of (kf, kr) from the (prior-regularised) normal equations."""
        lam = np.diag(self.prior_p) if self.nuis else np.eye(2) / self.prior_sd ** 2
        C = np.linalg.inv(self.A + lam)
        return float(math.sqrt(C[0, 0])), float(math.sqrt(C[1, 1]))

    def e1(self):
        """single kappa (kf = kr = kappa), same prior."""
        u = np.ones(2)
        lam = 1.0 / self.prior_sd ** 2
        A2, b2 = self.A[:2, :2], self.b[:2]
        k = (u @ b2 + lam) / (u @ A2 @ u + lam)
        return float(k)

    def info(self):
        lam = 1.0 / self.prior_sd ** 2
        ev = np.linalg.eigvalsh(self.A[:2, :2])
        k1 = self.e1()
        kf, kr = self.e2()
        out = dict(n=self.n, skipped=self.skipped, kf=kf, kr=kr, k1=k1,
                   eig_min=float(ev[0]), eig_max=float(ev[1]),
                   cond=float((ev[1] + lam) / (ev[0] + lam)), cond_raw=float(ev[1] / max(ev[0], 1e-12)))
        if self.nuis and self.last_x is not None:
            out.update(b_vy=float(self.last_x[2]), b_r=float(self.last_x[3]))
        return out
