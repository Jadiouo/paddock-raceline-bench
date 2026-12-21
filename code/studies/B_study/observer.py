"""R-B4 A5: model-based state observer with measurement-delay compensation.  專精研究，不排名.

The policy's measured channels (s, n, dpsi, vx, vy, r) may be biased, noisy and DELAYED by d control periods (d unknown, 0..3).
For each delay hypothesis d the observer keeps a state estimate at the delayed time (a constant-gain predictor-corrector driven by
the policy's own applied commands and the internal four-wheel model of gripest.Model), predicts it forward d steps with the stored
commands, and tracks the normalised innovation energy.  The hypothesis with the smallest energy is used (with hysteresis).
It never reads the ruler; everything it knows is the observation stream and the policy's own commands.
"""
import math
from collections import deque

import numpy as np

DT = 0.02
SIG = dict(s=1.0, n=0.05, dpsi=0.004, vx=0.2, vy=0.12, r=0.01)       # innovation scales (normalisation only)


class Observer:
    def __init__(self, model, kap_tab, ds, L, delays=(0, 1, 2, 3), gains=None, d_fixed=None, forget=0.995, hyst=0.85, kf=1.0, kr=1.0, lock=500, d0=0, nmin=60):
        self.mod = model
        self.p = model.p
        self.kap_tab, self.ds, self.L = kap_tab, ds, L
        self.delays = (d_fixed,) if d_fixed is not None else tuple(delays)
        g = dict(s=0.5, n=0.35, dpsi=0.35, vx=0.35, vy=0.25, r=0.35)
        g.update(gains or {})
        self.G = np.array([g["s"], g["n"], g["dpsi"], g["vx"], g["vy"], g["r"]])
        self.forget, self.hyst = forget, hyst
        self.kf, self.kr = kf, kr
        self.hist = deque(maxlen=max(self.delays) + 3)     # per step k: (delta_prev, Fx_prev, gear, shifting)
        self.shist = deque(maxlen=max(self.delays) + 3)    # s is NOT delayed (SDD_v2_RB 12.2: only n, dpsi, vx, vy, r); kept for the delayed frame
        self.st = {d: None for d in self.delays}           # delayed-frame state (6,), plus (ax, ay) memory
        self.E = {d: 0.0 for d in self.delays}
        self.dstar = self.delays[0] if len(self.delays) == 1 else (d0 if d0 in self.delays else 0)
        self.nmin = nmin
        self.nobs = 0
        self.lock = lock                                   # after this many steps the delay hypothesis is frozen (cost)
        self.sigv = np.array([SIG[k] for k in ("s", "n", "dpsi", "vx", "vy", "r")])

    def kappa(self, s):
        x = (s % self.L) / self.ds
        i = int(x) % len(self.kap_tab)
        f = x - int(x)
        return self.kap_tab[i] + (self.kap_tab[(i + 1) % len(self.kap_tab)] - self.kap_tab[i]) * f

    # ----- model
    def _deriv(self, x, delta, Fx, gear, shifting, axy):
        s, n, xi, vx, vy, r = x
        vx = max(vx, 3.0)
        t = self.mod.terms(vx, vy, r, delta, Fx, axy[0], axy[1], gear, shifting, self.kf, self.kr)
        X = t["X"]; Y = t["Yk"] + t["Yf"] + t["Yr"]; M = t["Mk"] + t["Mf"] + t["Mr"]
        m, Iz = self.p["m"], self.p["Iz"]
        kap = self.kappa(s)
        c = vx * math.cos(xi) - vy * math.sin(xi)
        sd = c / (1.0 - kap * n)
        d = np.array([sd, vx * math.sin(xi) + vy * math.cos(xi), r - kap * sd, X / m + vy * r, Y / m - vx * r, M / Iz])
        return d, (X / m, Y / m)

    def _step(self, x, axy, u):
        delta, Fx, gear, shifting = u
        k1, a1 = self._deriv(x, delta, Fx, gear, shifting, axy)
        xp = x + DT * k1
        k2, a2 = self._deriv(xp, delta, Fx, gear, shifting, a1)
        return x + 0.5 * DT * (k1 + k2), a2

    # ----- one control period
    def update(self, meas, u_now, gear, shifting):
        """meas: dict s,n,dpsi,vx,vy,r (delayed, biased, noisy).  u_now: (delta_prev, Fx_prev) applied during the last period;
        gear / shifting: the discrete state at the START of that period.  Returns (x_hat_now (6,), d_star)."""
        y = np.array([meas["s"], meas["n"], meas["dpsi"], meas["vx"], meas["vy"], meas["r"]])
        self.hist.append((u_now[0], u_now[1], gear, shifting))
        self.shist.append(float(meas["s"]))
        self.nobs += 1
        out = {}
        self.al = {}
        for d in self.delays:
            if self.st[d] is None:
                self.st[d] = (y.copy(), (0.0, 0.0))
                self.al[d] = y[3:6].copy()
                out[d] = y.copy()
                continue
            x, axy = self.st[d]
            # input of the period that ended at the delayed time: stored d steps back (index -1-d)
            if len(self.hist) > d:
                u = self.hist[-1 - d]
                x, axy = self._step(x, axy, u)
            x = x.copy()
            x[0] = self.shist[-1 - d] if len(self.shist) > d else y[0]      # s: exact, so its delayed-frame value is the stored one
            inn = y - x
            inn[0] = 0.0
            self.E[d] = self.forget * self.E[d] + float(np.sum((inn / self.sigv) ** 2))
            x = x + self.G * inn
            x[0] = self.shist[-1 - d] if len(self.shist) > d else y[0]
            self.st[d] = (x, axy)
            self.al[d] = x[3:6].copy()
            # forward prediction d steps with the stored commands
            xf, af = x.copy(), axy
            for j in range(d):
                uj = self.hist[-d + j] if len(self.hist) >= d else self.hist[-1]
                xf, af = self._step(xf, af, uj)
            xf[0] = y[0]
            out[d] = xf
        if len(self.delays) > 1 and self.nobs > self.nmin:
            best = min(self.delays, key=lambda d: self.E[d])
            if best != self.dstar and self.E[best] < self.hyst * self.E[self.dstar]:
                self.dstar = best
            if self.lock and self.nobs >= self.lock:
                self.delays = (self.dstar,)
        self.last = out[self.dstar]
        self.aligned = self.al.get(self.dstar)
        return out[self.dstar], self.dstar
