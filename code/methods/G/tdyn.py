"""Batched torch copy of the ruler_v2 closed-loop dynamics, for TRAINING only (scoring always uses the frozen ruler).

Advances N cars at once (each on its own track, own in-model disturbance) by one 20 ms control step = 20 x RK4 (h = 1 ms),
with the ruler's rules: ZOH input, shift state machine, fuel cut, load transfer, per-wheel tyres, LSD, windowed Frenet
projection, validity checks (non-finite, vx < 5, progress window / backwards, off track, time limit), two-lap rule.
The equations are transcribed from ruler_v2/vehicle.py and ruler_v2/sim.py (same names in the comments); equivalence is
measured in tests/test_tdyn.py and reported in report/rg_smoke_v2.md.  Nothing in ruler_v2 is modified; ruler_v2 is only
imported to read the parameters / tracks.

Precision: dynamics in `dtype` (float64 for the equivalence test, float32 or float64 for training); pose (X, Y, psi), the
arc length and the projection are always float64 (positions are ~10^3 m and the projection compares them with track
points, float32 would cost ~1e-4 m).  Everything stays on `device`; there is no host/device traffic inside a step.
Only the torque-curve engine and lat_transfer = on are supported (the frozen parameter set); anything else raises.
"""
import math

import numpy as np
import torch

from ruler_v2 import params as prm
from ruler_v2 import track as trk
from ruler_v2.params import H_STEP as H, DT_CTRL
from ruler_v2.track import WINDOW_BACK_M, WINDOW_FWD_M
from ruler_v2.sim import OK, NONFINITE, VX_LOW, OFF_TRACK, PROG_WINDOW, PROG_BACK, TIME_LIMIT, FINISHED, REASONS

NSUB = int(round(DT_CTRL / H))
V_ROLL, V_SLIP_MIN = 0.5, 1.0
# control-input rejection codes (own range, 10+), same order as ruler_v2.inputs.REASON_ORDER
(IN_DELTA_RANGE, IN_FX_RANGE, IN_DELTA_RATE, IN_FX_RATE, IN_GEAR_RANGE, IN_GEAR_IN_SHIFT, IN_GEAR_SKIP,
 IN_GEAR_OVERREV) = range(10, 18)
REASONS_T = dict(REASONS)
REASONS_T.update({IN_DELTA_RANGE: "input_delta_range", IN_FX_RANGE: "input_fx_range", IN_DELTA_RATE: "input_delta_rate",
                  IN_FX_RATE: "input_fx_rate", IN_GEAR_RANGE: "input_gear_range", IN_GEAR_IN_SHIFT: "input_gear_in_shift",
                  IN_GEAR_SKIP: "input_gear_skip", IN_GEAR_OVERREV: "input_gear_overrev"})
TOL = 1e-9


class TrackBank:
    """Tracks as padded tensors [T, Nmax] (index arithmetic is modulo each track's own N)."""

    def __init__(self, names, device, kfeat=None):
        self.names = list(names)
        tr = [trk.load_track(n) for n in self.names]
        self.tracks = tr
        T = len(tr)
        Nmax = max(t.N for t in tr)
        f64 = dict(dtype=torch.float64, device=device)

        def pad(get):
            a = np.zeros((T, Nmax))
            for i, t in enumerate(tr):
                v = np.asarray(get(t), dtype=np.float64)
                a[i, :len(v)] = v
            return torch.as_tensor(a, **f64)

        self.x, self.y, self.th = pad(lambda t: t.x), pad(lambda t: t.y), pad(lambda t: t.theta)
        self.cth, self.sth = torch.cos(self.th), torch.sin(self.th)          # for project(fastrig): no float64 trig per step
        self.kap, self.wl, self.wr = pad(lambda t: t.kappa), pad(lambda t: t.wL), pad(lambda t: t.wR)
        self.ds = torch.as_tensor([t.ds for t in tr], **f64)
        self.L = torch.as_tensor([t.length for t in tr], **f64)
        self.N = torch.as_tensor([t.N for t in tr], dtype=torch.long, device=device)
        self.tlim = torch.as_tensor([trk.time_limit_s(t) for t in tr], **f64)
        self.kb = torch.as_tensor([int(WINDOW_BACK_M / t.ds) for t in tr], dtype=torch.long, device=device)
        self.kf = torch.as_tensor([int(math.ceil(WINDOW_FWD_M / t.ds)) for t in tr], dtype=torch.long, device=device)
        self.KB, self.KF = int(self.kb.max()), int(self.kf.max())
        self.device = device
        self.relx = self.rely = None
        if kfeat is not None:                       # observation features (obs_lib.TrackFeat per track)
            self.fk, self.fwl, self.fwr = pad_from(kfeat, "kappa", Nmax, device), pad_from(kfeat, "wL", Nmax, device), pad_from(kfeat, "wR", Nmax, device)

    def build_rel(self):
        """float32 tables relx[t, i, k] = x[t, (i + k - KB) mod N_t] - x[t, i] (same for y) for the window offsets k - KB in
        [-KB, KF]: lets project() form the squared distances in float32 from contiguous rows (no int64 modulo / random gather
        per window point).  Built in float64, stored in float32 (error <= 4e-6 m, only used to pick the nearest grid point)."""
        if self.relx is not None:
            return
        T, Nmax = self.x.shape
        W = self.KB + self.KF + 1
        ks = torch.arange(-self.KB, self.KF + 1, device=self.device)
        rx = torch.zeros(T, Nmax, W, dtype=torch.float32, device=self.device)
        ry = torch.zeros_like(rx)
        for t in range(T):
            n = int(self.N[t])
            i = torch.arange(n, device=self.device)
            idx = torch.remainder(i[:, None] + ks[None, :], n)
            rx[t, :n] = (self.x[t][idx] - self.x[t, :n, None]).float()
            ry[t, :n] = (self.y[t][idx] - self.y[t, :n, None]).float()
        self.relx, self.rely = rx, ry


def pad_from(feats, attr, Nmax, device):
    a = np.zeros((len(feats), Nmax))
    for i, f in enumerate(feats):
        v = getattr(f, attr)
        a[i, :len(v)] = v
    return torch.as_tensor(a, dtype=torch.float64, device=device)


class Vehicle:
    """Parameter tensors (scalars + per-env disturbed mu0f, mu0r, CdA, ClA)."""

    def __init__(self, params, device, dtype):
        p = params
        if str(p["lat_transfer"]) != "on" or p["engine_model"] != "torque_curve":
            raise NotImplementedError("tdyn supports lat_transfer = on and the torque-curve engine only")
        self.p, self.dt, self.dev = p, dtype, device
        self.gears = torch.as_tensor(p["gears"], dtype=dtype, device=device)
        tc = np.asarray(p["torque_curve"], dtype=np.float64)
        self.tcw = torch.as_tensor(np.ascontiguousarray(tc[:, 0]), dtype=dtype, device=device)
        self.tct = torch.as_tensor(np.ascontiguousarray(tc[:, 1]), dtype=dtype, device=device)
        L = p["lf"] + p["lr"]
        self.L = L
        self.h_ra = (p["lr"] * p["h_rf"] + p["lf"] * p["h_rr"]) / L
        self.h_phi = p["h"] - self.h_ra
        self.t_shift_steps = int(round(p["t_shift"] / H))
        xs = [p["lf"], p["lf"], -p["lr"], -p["lr"]]
        ys = [0.5 * p["t_f"], -0.5 * p["t_f"], 0.5 * p["t_r"], -0.5 * p["t_r"]]
        self.xs = torch.as_tensor(xs, dtype=dtype, device=device)
        self.ys = torch.as_tensor(ys, dtype=dtype, device=device)
        self.is_front = torch.as_tensor([1, 1, 0, 0], dtype=torch.bool, device=device)
        self.B = torch.as_tensor([p["B_f"], p["B_f"], p["B_r"], p["B_r"]], dtype=dtype, device=device)
        self.C = torch.as_tensor([p["C_f"], p["C_f"], p["C_r"], p["C_r"]], dtype=dtype, device=device)
        self.E = torch.as_tensor([p["E_f"], p["E_f"], p["E_r"], p["E_r"]], dtype=dtype, device=device)

    def te(self, w):
        W, T = self.tcw, self.tct
        n = W.shape[0]
        i = torch.bucketize(w, W).clamp(1, n - 1)           # smallest i with w <= W[i]
        w0, w1, t0, t1 = W[i - 1], W[i], T[i - 1], T[i]
        v = t0 + (t1 - t0) * (w - w0) / (w1 - w0)
        v = torch.where(w <= W[0], T[0], v)
        return torch.where(w > W[-1], T[-1], v)

    def omega_e(self, vx, k):
        p = self.p
        w = self.gears[k - 1] * p["i_f"] * vx.clamp(min=0.0) / p["R_w"]
        return torch.clamp(w, min=p["omega_idle"])

    def f_eng(self, vx, k):
        p = self.p
        w = self.omega_e(vx, k)
        f = p["eta"] * self.te(w) * self.gears[k - 1] * p["i_f"] / p["R_w"]
        return torch.where(w > p["omega_max"], torch.zeros_like(f), f)

    def diff_split(self, F_r, dv, l_rl, l_rr):
        p = self.p
        lam = torch.minimum(p["F_pre"] + p["k_pwr"] * F_r, 0.5 * F_r)
        delta = lam * torch.tanh(dv.abs() / p["v_eps"])
        pos = dv >= 0.0
        l_s = torch.where(pos, l_rl, l_rr)
        l_f = torch.where(pos, l_rr, l_rl)
        Fs = torch.minimum(0.5 * F_r + delta, l_s)
        Ff = torch.minimum(torch.minimum(F_r - Fs, l_f), Fs + 2.0 * lam)
        Fs = torch.minimum(torch.minimum(F_r - Ff, l_s), Ff + 2.0 * lam)
        return torch.where(pos, Fs, Ff), torch.where(pos, Ff, Fs)

    def wheel_core(self, vx, vy, r, delta, Fx_cmd, ax, ay, k, tau, mu0f, mu0r, CdA, ClA):
        """Returns (sumFx, sumFy, Mz, a_x, a_y) for the batch; see ruler_v2.vehicle.wheel_core."""
        p = self.p
        m, lf, lr, L, g = p["m"], p["lf"], p["lr"], self.L, p["g"]
        F_drag = 0.5 * p["rho"] * CdA * vx * vx
        F_down = 0.5 * p["rho"] * ClA * vx * vx
        Fzf = (m * g * lr / L - m * ax * p["h"] / L + p["b_aero"] * F_down).clamp(min=0.0)
        Fzr = (m * g * lf / L + m * ax * p["h"] / L + (1.0 - p["b_aero"]) * F_down).clamp(min=0.0)
        rho_f = p["roll_dist_f"]
        dFf = m * ay * (rho_f * self.h_phi + (lr / L) * p["h_rf"]) / p["t_f"]
        dFr = m * ay * ((1.0 - rho_f) * self.h_phi + (lf / L) * p["h_rr"]) / p["t_r"]
        inf_ = (0.5 * Fzf - dFf.abs()).clamp(min=0.0)
        outf = Fzf - inf_
        inr = (0.5 * Fzr - dFr.abs()).clamp(min=0.0)
        outr = Fzr - inr
        pos = ay >= 0.0
        Fz = torch.stack([torch.where(pos, inf_, outf), torch.where(pos, outf, inf_),
                          torch.where(pos, inr, outr), torch.where(pos, outr, inr)], dim=-1)          # [N,4]
        Fz0w = 0.5 * p["Fz0"]
        mu0 = torch.stack([mu0f, mu0f, mu0r, mu0r], dim=-1)
        mu = (mu0 * (1.0 + p["k_mu"] * (Fz - Fz0w) / Fz0w)).clamp(min=0.0)
        lim = mu * Fz
        Feng = self.f_eng(vx, k)
        drive = (Fx_cmd >= 0.0) & (tau <= 0)
        F_r = torch.where(drive, torch.minimum(Fx_cmd, Feng), torch.zeros_like(Feng))
        d2, d3 = self.diff_split(F_r, r * p["t_r"], lim[:, 2], lim[:, 3])
        brake = Fx_cmd < 0.0
        z = torch.zeros_like(Fx_cmd)
        d01 = torch.where(brake, 0.5 * p["beta_brake"] * Fx_cmd, z)
        d23 = torch.where(brake, 0.5 * (1.0 - p["beta_brake"]) * Fx_cmd, z)
        Fdrv = torch.stack([d01, d01, torch.where(brake, d23, d2), torch.where(brake, d23, d3)], dim=-1)
        vxw = vx[:, None] - self.ys * r[:, None]
        vyw = vy[:, None] + self.xs * r[:, None]
        den = vxw.clamp(min=V_SLIP_MIN)
        di = torch.where(self.is_front, delta[:, None], torch.zeros_like(delta)[:, None])
        alpha = di - torch.atan2(vyw, den)
        fxw = torch.maximum(torch.minimum(Fdrv, lim), -lim)
        okl = lim > 1e-9
        Ba = self.B * alpha
        fy0 = lim * torch.sin(self.C * torch.atan(Ba - self.E * (Ba - torch.atan(Ba))))
        q = fxw / torch.where(okl, lim, torch.ones_like(lim))
        fyw = fy0 * torch.sqrt((1.0 - q * q).clamp(min=0.0))
        fxw = torch.where(okl, fxw, torch.zeros_like(fxw))
        fyw = torch.where(okl, fyw, torch.zeros_like(fyw))
        cd, sd = torch.cos(delta)[:, None], torch.sin(delta)[:, None]
        fr = self.is_front
        fxb = torch.where(fr, fxw * cd - fyw * sd, fxw)
        fyb = torch.where(fr, fxw * sd + fyw * cd, fyw)
        sumFxb, sumFyb = fxb.sum(-1), fyb.sum(-1)
        Mz = (self.xs * fyb - self.ys * fxb).sum(-1)
        F_roll = p["F_roll"] * (vx.clamp(min=0.0) / V_ROLL).clamp(max=1.0)
        sumFx = sumFxb - F_drag - F_roll
        return sumFx, sumFyb, Mz, sumFx / m, sumFyb / m

    def derivs(self, psi, vx, vy, r, delta, Fx, ax, ay, k, tau, dist):
        p = self.p
        sFx, sFy, Mz, ax_n, ay_n = self.wheel_core(vx, vy, r, delta, Fx, ax, ay, k, tau, *dist)
        psid = psi.to(self.dt)
        Xd = vx * torch.cos(psid) - vy * torch.sin(psid)
        Yd = vx * torch.sin(psid) + vy * torch.cos(psid)
        return (Xd, Yd, r, sFx / p["m"] + vy * r, sFy / p["m"] - vx * r, Mz / p["Iz"], ax_n, ay_n)

    def step_core(self, X, Y, psi, vx, vy, r, delta, Fx, ax, ay, k, ks, tau, dist, h=H):
        d = self.derivs
        a1 = d(psi, vx, vy, r, delta, Fx, ax, ay, k, tau, dist)
        h2 = 0.5 * h
        a2 = d(psi + h2 * a1[2].double(), vx + h2 * a1[3], vy + h2 * a1[4], r + h2 * a1[5], delta, Fx, ax, ay, k, tau, dist)
        a3 = d(psi + h2 * a2[2].double(), vx + h2 * a2[3], vy + h2 * a2[4], r + h2 * a2[5], delta, Fx, ax, ay, k, tau, dist)
        a4 = d(psi + h * a3[2].double(), vx + h * a3[3], vy + h * a3[4], r + h * a3[5], delta, Fx, ax, ay, k, tau, dist)
        c = h / 6.0
        mix = lambda i: c * (a1[i] + 2.0 * a2[i] + 2.0 * a3[i] + a4[i])
        Xn = X + mix(0).double()
        Yn = Y + mix(1).double()
        psin = psi + mix(2).double()
        vxn = (vx + mix(3)).clamp(min=0.0)
        vyn = vy + mix(4)
        rn = r + mix(5)
        axn = (a1[6] + 2.0 * a2[6] + 2.0 * a3[6] + a4[6]) / 6.0
        ayn = (a1[7] + 2.0 * a2[7] + 2.0 * a3[7] + a4[7]) / 6.0
        taun = torch.where(tau > 0, tau - 1, tau)
        kn = torch.where((tau > 0) & (taun == 0), ks, k)
        return Xn, Yn, psin, vxn, vyn, rn, axn, ayn, kn, taun


def wrap_pi(a):
    return torch.remainder(a + math.pi, 2.0 * math.pi) - math.pi


def _sincos_small(x):
    """sin, cos for |x| <~ 1 by Horner series to x^13 / x^12 (error < 1e-12): float64 add / mul only (the float64 sin / cos of
    the T4 cost ~100 instructions each and were 80 percent of the GPU time of a compiled step)."""
    x2 = x * x
    s = x * (1.0 - x2 / 6.0 * (1.0 - x2 / 20.0 * (1.0 - x2 / 42.0 * (1.0 - x2 / 72.0 * (1.0 - x2 / 110.0 * (1.0 - x2 / 156.0))))))
    c = 1.0 - x2 / 2.0 * (1.0 - x2 / 12.0 * (1.0 - x2 / 30.0 * (1.0 - x2 / 56.0 * (1.0 - x2 / 90.0 * (1.0 - x2 / 132.0)))))
    return s, c


def project(bank, tid, px, py, s_prev, f32=False, fastrig=False, rel=False):
    """Batched ruler_v2.track.project_window_scalar.  Returns s_unw, n, thd, wl, wr, edge (float64 / long).
    f32 (T4 option `proj32`): the candidate search (squared distances + argmin over the window) runs in float32 on the float64
    differences; the Newton refinement and everything after it stay float64.  A near-tie between two neighbouring grid points can
    pick the other one; the refinement (|delta| <= ds) lands on the same projection."""
    ds, N = bank.ds[tid], bank.N[tid]
    kb, kf = bank.kb[tid], bank.kf[tid]
    ks = torch.arange(-bank.KB, bank.KF + 1, device=px.device)
    base = torch.floor(s_prev / ds + 0.5).long()
    if rel:                                   # float32 distances from the tabulated offsets to the base grid point
        b0 = torch.remainder(base, N)
        ddx = (px - bank.x[tid, b0]).float()
        ddy = (py - bank.y[tid, b0]).float()
        dx = ddx[:, None] - bank.relx[tid, b0]
        dy = ddy[:, None] - bank.rely[tid, b0]
        f32 = True
    else:
        idx = torch.remainder(base[:, None] + ks[None, :], N[:, None])
        tix = tid[:, None]
        dx = px[:, None] - bank.x[tix, idx]
        dy = py[:, None] - bank.y[tix, idx]
        if f32:
            dx, dy = dx.float(), dy.float()
    d2 = dx * dx + dy * dy
    inwin = (ks[None, :] >= -kb[:, None]) & (ks[None, :] <= kf[:, None])
    d2 = torch.where(inwin, d2, torch.full_like(d2, 3e38 if f32 else 1e300))
    jb = torch.argmin(d2, dim=1)
    kbest = ks[jb]
    edge = torch.where(kbest == -kb, -1, torch.where(kbest == kf, 1, 0))
    i = torch.remainder(base + kbest, N)
    th, kap, tx, ty = bank.th[tid, i], bank.kap[tid, i], bank.x[tid, i], bank.y[tid, i]
    dxp, dyp = px - tx, py - ty
    if fastrig:
        c, sn = bank.cth[tid, i], bank.sth[tid, i]

        def trig(d):                          # cos, sin of th + kap * d from the tabulated cos / sin of th
            sk, ck = _sincos_small(kap * d)
            return c * ck - sn * sk, sn * ck + c * sk
    else:
        c, sn = torch.cos(th), torch.sin(th)

        def trig(d):
            t = th + kap * d
            return torch.cos(t), torch.sin(t)
    delta = dxp * c + dyp * sn
    for _ in range(2):
        cthd, sthd = trig(delta)
        rx = tx + c * delta - 0.5 * kap * delta * delta * sn
        ry = ty + sn * delta + 0.5 * kap * delta * delta * c
        ex, ey = px - rx, py - ry
        f = ex * cthd + ey * sthd
        nn = -ex * sthd + ey * cthd
        delta = delta + f / (1.0 - kap * nn)
        delta = torch.maximum(torch.minimum(delta, ds), -ds)
    thd = th + kap * delta
    cthd, sthd = trig(delta)
    rx = tx + c * delta - 0.5 * kap * delta * delta * sn
    ry = ty + sn * delta + 0.5 * kap * delta * delta * c
    n = -(px - rx) * sthd + (py - ry) * cthd
    j = torch.where(delta >= 0.0, torch.remainder(i + 1, N), torch.remainder(i - 1, N))
    fr = delta.abs() / ds
    wl = bank.wl[tid, i] + (bank.wl[tid, j] - bank.wl[tid, i]) * fr
    wr = bank.wr[tid, i] + (bank.wr[tid, j] - bank.wr[tid, i]) * fr
    s_unw = (base + kbest).double() * ds + delta
    return s_unw, n, thd, wl, wr, edge


def _hit(cond, c, code, commit):
    """first failing rule wins: cars in `commit` that fail `cond` get code c and stop committing."""
    h = commit & cond & (code == 0)
    return torch.where(h, torch.full_like(code, c), code), commit & ~h


class BatchSim:
    """N cars, state tensors on `device`.  Use reset_all(...)/reset_idx(...) then step(delta, Fx, gear)."""

    FIELDS = ("X", "Y", "psi", "vx", "vy", "r", "ax", "ay", "s", "smax", "n", "dpsi", "wl", "wr")

    def __init__(self, bank, tid, params=None, device="cpu", dtype=torch.float64, laps=2):
        self.bank, self.dev, self.dt = bank, torch.device(device), dtype
        self.params = prm.load_params() if params is None else dict(params)
        self.veh = Vehicle(self.params, self.dev, dtype)
        self.N = int(tid.shape[0])
        self.tid = tid.to(self.dev)
        self.laps = laps
        N, d = self.N, self.dev
        z = lambda dt_=dtype: torch.zeros(N, dtype=dt_, device=d)
        f64 = torch.float64
        self.X, self.Y, self.psi = z(f64), z(f64), z(f64)
        self.s, self.smax, self.n, self.dpsi, self.wl, self.wr = z(f64), z(f64), z(f64), z(f64), z(f64), z(f64)
        self.vx, self.vy, self.r, self.ax, self.ay = z(), z(), z(), z(), z()
        L = lambda: torch.zeros(N, dtype=torch.long, device=d)
        self.k, self.ks, self.tau, self.istep, self.code = L(), L(), L(), L(), L()
        self.tc1 = torch.full((N,), float("nan"), dtype=f64, device=d)
        self.tc2 = torch.full((N,), float("nan"), dtype=f64, device=d)
        self.delta_prev, self.Fx_prev = z(), z()
        self.mu0f, self.mu0r = z() + self.params["mu0_f"], z() + self.params["mu0_r"]
        self.CdA, self.ClA = z() + self.params["CdA"], z() + self.params["ClA"]
        self.hw = 0.5 * self.params["width"]
        self.min_margin = torch.full((N,), float("inf"), dtype=f64, device=d)
        self.projrel = False                   # T4 option: float32 distances from tabulated offsets (bank.build_rel)
        self.fastrig = False                   # T4 option: no float64 sin / cos in the projection
        self.proj32 = False                    # T4 option: float32 candidate search in the projection
        self.functional = False                # T4 option: substep as a pure function (needed for compile_sim)
        self._sub_c = None
        self._graph = None
        self._L, self._ds, self._tlim = bank.L[self.tid], bank.ds[self.tid], bank.tlim[self.tid]

    # ------------------------------------------------------------ placement
    def place(self, idx, s0, n0, dpsi0, v0, gear, mu_scale=None, cda_scale=None, cla_scale=None, line=None):
        """Put cars `idx` (long tensor) on the track at arc length s0 with lateral offset n0, heading error dpsi0,
        speed v0, engaged gear.  Mirrors Simulator.reset (line start: s0 = 0, n0 = n_start, v0 = v0 + v0_delta)."""
        b, tid, dt, dev = self.bank, self.tid[idx], self.dt, self.dev
        ds, N = b.ds[tid], b.N[tid]
        s0 = torch.remainder(s0, b.L[tid])
        i = torch.remainder(torch.floor(s0 / ds).long(), N)
        j = torch.remainder(i + 1, N)
        f = (s0 - i * ds) / ds
        th0 = b.th[tid, i] + wrap_pi(b.th[tid, j] - b.th[tid, i]) * f
        x0 = b.x[tid, i] + (b.x[tid, j] - b.x[tid, i]) * f
        y0 = b.y[tid, i] + (b.y[tid, j] - b.y[tid, i]) * f
        if line is not None:                    # the real start: sample 0 of the track, as Simulator.reset does
            x0, y0, th0 = b.x[tid, 0], b.y[tid, 0], b.th[tid, 0]
        X = x0 - n0 * torch.sin(th0)
        Y = y0 + n0 * torch.cos(th0)
        psi = th0 + dpsi0
        s, n, thd, wl, wr, _ = project(b, tid, X, Y, s0, self.proj32, self.fastrig, self.projrel)
        fill = lambda t, v: t.index_fill_(0, idx, v)          # scalar fills without a host tensor (CUDA-graph safe)
        self.X[idx], self.Y[idx], self.psi[idx] = X, Y, psi
        self.vx[idx] = v0.to(dt)
        fill(self.vy, 0.0)
        fill(self.r, 0.0)
        fill(self.ax, 0.0)
        fill(self.ay, 0.0)
        self.s[idx] = s
        self.smax[idx] = s
        self.n[idx] = n
        self.dpsi[idx] = wrap_pi(psi - thd)
        self.wl[idx], self.wr[idx] = wl, wr
        if torch.is_tensor(gear):
            self.k[idx] = gear
            self.ks[idx] = gear
        else:
            fill(self.k, int(gear))
            fill(self.ks, int(gear))
        fill(self.tau, 0)
        fill(self.istep, 0)
        fill(self.code, 0)
        fill(self.tc1, float("nan"))
        fill(self.tc2, float("nan"))
        fill(self.delta_prev, 0.0)
        fill(self.Fx_prev, 0.0)
        fill(self.min_margin, float("inf"))
        one = torch.ones(len(idx), dtype=dt, device=dev)
        self.mu0f[idx] = self.params["mu0_f"] * (one if mu_scale is None else mu_scale.to(dt))
        self.mu0r[idx] = self.params["mu0_r"] * (one if mu_scale is None else mu_scale.to(dt))
        self.CdA[idx] = self.params["CdA"] * (one if cda_scale is None else cda_scale.to(dt))
        self.ClA[idx] = self.params["ClA"] * (one if cla_scale is None else cla_scale.to(dt))

    @property
    def t(self):
        return self.istep.double() * H

    def lap(self):
        return torch.floor(self.s / self.bank.L[self.tid]).clamp(min=0).long()

    # ------------------------------------------------------------ control-step input checks (ruler_v2.inputs.check)
    def check_inputs(self, delta, Fx, gear):
        p, v = self.params, self.veh
        code = torch.zeros_like(self.code)

        def put(cond, c):
            nonlocal code
            code = torch.where((code == 0) & cond, torch.full_like(code, c), code)

        put(delta.abs() > p["delta_max"] + TOL, IN_DELTA_RANGE)
        put((Fx > p["Fd_max"] + TOL) | (Fx < -p["Fb_max"] - TOL), IN_FX_RANGE)
        put((delta - self.delta_prev).abs() > p["delta_dot_max"] * DT_CTRL + TOL, IN_DELTA_RATE)
        put((Fx - self.Fx_prev).abs() > p["Fx_dot_max"] * DT_CTRL + TOL, IN_FX_RATE)
        ng = len(p["gears"])
        put((gear < 1) | (gear > ng), IN_GEAR_RANGE)
        insh = self.tau > 0
        put(insh & (gear != self.ks), IN_GEAR_IN_SHIFT)
        free = ~insh
        put(free & ((gear - self.k).abs() >= 2), IN_GEAR_SKIP)
        gi = (gear.clamp(1, ng) - 1)
        over = v.gears[gi] * p["i_f"] * self.vx.clamp(min=0.0) / p["R_w"] > p["omega_max"]
        put(free & (gear < self.k) & over, IN_GEAR_OVERREV)
        return code

    # ------------------------------------------------------------ one control step
    STATE = ("X", "Y", "psi", "s", "smax", "n", "dpsi", "wl", "wr", "vx", "vy", "r", "ax", "ay", "k", "ks", "tau", "istep",
             "code", "tc1", "tc2", "delta_prev", "Fx_prev", "min_margin", "mu0f", "mu0r", "CdA", "ClA")

    SUBSTATE = ("code", "X", "Y", "psi", "vx", "vy", "r", "ax", "ay", "k", "tau", "s", "smax", "n", "dpsi", "wl", "wr",
                "istep", "tc1", "tc2", "min_margin")

    def set_functional(self, compile_sim=False):
        """T4 options: run the 20 sub-steps through the pure function `_sub` (identical maths to the loop in `_step_impl`);
        compile_sim = torch.compile it (one compiled sub-step, called NSUB times; fuses the ~10^3 tiny kernels of a sub-step)."""
        self.functional = True
        self._sub_c = torch.compile(self._sub, dynamic=False) if compile_sim else None

    def _sub(self, st, delta, Fx, ks, mu0f, mu0r, CdA, ClA):
        (code, X0, Y0, psi0, vx0, vy0, r0, ax0, ay0, k0, tau0, s0, smax0, n0, dpsi0, wl0, wr0, i0, tc1, tc2, mm) = st
        b, tid = self.bank, self.tid
        L, tlim = self._L, self._tlim
        act = code == 0
        nf = ~(torch.isfinite(ax0) & torch.isfinite(ay0))
        code = torch.where(act & nf, torch.full_like(code, NONFINITE), code)
        act = code == 0
        X, Y, psi, vx, vy, r, ax, ay, k, tau = self.veh.step_core(
            X0, Y0, psi0, vx0, vy0, r0, delta, Fx, ax0, ay0, k0, ks, tau0, (mu0f, mu0r, CdA, ClA))
        fin = (torch.isfinite(X) & torch.isfinite(Y) & torch.isfinite(psi) & torch.isfinite(vx) & torch.isfinite(vy)
               & torch.isfinite(r) & torch.isfinite(ax) & torch.isfinite(ay))
        code = torch.where(act & ~fin, torch.full_like(code, NONFINITE), code)
        af = act & fin
        commit = af
        Xs = torch.where(commit, X, X0)
        Ys = torch.where(commit, Y, Y0)
        s_new, n, thd, wl, wr, edge = project(b, tid, Xs, Ys, torch.nan_to_num(s0), self.proj32, self.fastrig, self.projrel)
        code, commit = _hit(vx < 5.0, VX_LOW, code, commit)
        code, commit = _hit(edge != 0, PROG_WINDOW, code, commit)
        smax = torch.maximum(smax0, s_new)
        code, commit = _hit(smax - s_new > 5.0, PROG_BACK, code, commit)
        margin = torch.where(n >= 0.0, wl, wr) - self.hw - n.abs()
        code, commit = _hit(margin < 0.0, OFF_TRACK, code, commit)
        psi_n = torch.where(af, psi, psi0)
        n_n = torch.where(af, n, n0)
        dpsi_n = torch.where(af, wrap_pi(psi_n - thd), dpsi0)
        i_n = torch.where(af, i0 + 1, i0)
        mm = torch.where(commit, torch.minimum(mm, margin), mm)
        adv = commit & (s_new > s0)
        denom = torch.where(adv, s_new - s0, torch.ones_like(s_new))
        c1 = adv & (s0 < L) & (L <= s_new) & torch.isnan(tc1)
        tc1 = torch.where(c1, (i0.double() + (L - s0) / denom) * H, tc1)
        c2 = adv & (s0 < 2.0 * L) & (2.0 * L <= s_new) & torch.isnan(tc2)
        tc2 = torch.where(c2, (i0.double() + (2.0 * L - s0) / denom) * H, tc2)
        if self.laps == 2:
            code = torch.where(c2 & (code == 0), torch.full_like(code, FINISHED), code)
            commit = commit & ~c2
        tl = commit & (i_n.double() * H > tlim + 1e-9)
        code = torch.where(tl & (code == 0), torch.full_like(code, TIME_LIMIT), code)
        return (code, Xs, Ys, psi_n, torch.where(af, vx, vx0), torch.where(af, vy, vy0), torch.where(af, r, r0),
                torch.where(af, ax, ax0), torch.where(af, ay, ay0), torch.where(af, k, k0), torch.where(af, tau, tau0),
                torch.where(af, s_new, s0), torch.where(af, smax, smax0), n_n, dpsi_n,
                torch.where(af, wl, wl0), torch.where(af, wr, wr0), i_n, tc1, tc2, mm)

    def enable_cuda_graph(self):
        """Capture one whole control step (20 x RK4 + projection + checks, ~10^4 small kernels) in a CUDA graph and replay it:
        removes the kernel-launch overhead that dominates this workload.  UNTESTED here (no GPU use allowed in the smoke
        test) -- tests/test_tdyn.py checks the eager path only; compare with `equiv.py --device cuda --cuda-graph` first."""
        assert self.dev.type == "cuda"
        self._gin = {"d": torch.zeros(self.N, dtype=self.dt, device=self.dev), "F": torch.zeros(self.N, dtype=self.dt, device=self.dev),
                     "g": torch.zeros(self.N, dtype=torch.long, device=self.dev)}
        s = torch.cuda.Stream()
        s.wait_stream(torch.cuda.current_stream())
        saved = {n: getattr(self, n).clone() for n in self.STATE}
        with torch.cuda.stream(s):                      # warm-up on a side stream (required before capture)
            self._step_impl(self._gin["d"], self._gin["F"], self._gin["g"])
        torch.cuda.current_stream().wait_stream(s)
        for n, v in saved.items():
            setattr(self, n, v)
        self._static = {n: getattr(self, n) for n in self.STATE}
        self._graph = torch.cuda.CUDAGraph()
        with torch.cuda.graph(self._graph):
            self._step_impl(self._gin["d"], self._gin["F"], self._gin["g"])
            for n in self.STATE:
                self._static[n].copy_(getattr(self, n))
        for n in self.STATE:
            setattr(self, n, self._static[n])
        for n, v in saved.items():
            self._static[n].copy_(v)

    def step(self, delta, Fx, gear):
        """delta, Fx: [N] (dtype); gear: [N] long.  Cars with code != 0 are frozen.  Returns self.code."""
        if getattr(self, "_graph", None) is not None:
            self._gin["d"].copy_(delta)
            self._gin["F"].copy_(Fx)
            self._gin["g"].copy_(gear)
            self._graph.replay()
            return self.code
        return self._step_impl(delta, Fx, gear)

    def _step_impl(self, delta, Fx, gear):
        dt, b = self.dt, self.bank
        delta, Fx = delta.to(dt), Fx.to(dt)
        run = self.code == 0
        bad = self.check_inputs(delta, Fx, gear)
        self.code = torch.where(run & (bad != 0), bad, self.code)
        # command side of the shift state machine (Simulator.step / inputs.apply_gear_cmd)
        start = (self.code == 0) & (self.tau == 0) & (gear != self.k)
        self.ks = torch.where(start, gear, self.ks)
        self.tau = torch.where(start, torch.full_like(self.tau, self.veh.t_shift_steps), self.tau)
        tid = self.tid
        L, ds, tlim = b.L[tid], b.ds[tid], b.tlim[tid]
        dist = (self.mu0f, self.mu0r, self.CdA, self.ClA)
        if self.functional:
            st = tuple(getattr(self, n) for n in self.SUBSTATE)
            sub = self._sub_c or self._sub
            for _ in range(NSUB):
                st = sub(st, delta, Fx, self.ks, self.mu0f, self.mu0r, self.CdA, self.ClA)
            for n, v in zip(self.SUBSTATE, st):
                setattr(self, n, v)
            self.delta_prev = torch.where(self.code == 0, delta, self.delta_prev)
            self.Fx_prev = torch.where(self.code == 0, Fx, self.Fx_prev)
            return self.code
        for _ in range(NSUB):
            act = self.code == 0
            nf = ~(torch.isfinite(self.ax) & torch.isfinite(self.ay))
            self.code = torch.where(act & nf, torch.full_like(self.code, NONFINITE), self.code)
            act = self.code == 0
            X, Y, psi, vx, vy, r, ax, ay, k, tau = self.veh.step_core(
                self.X, self.Y, self.psi, self.vx, self.vy, self.r, delta, Fx, self.ax, self.ay, self.k, self.ks, self.tau, dist)
            fin = (torch.isfinite(X) & torch.isfinite(Y) & torch.isfinite(psi) & torch.isfinite(vx) & torch.isfinite(vy)
                   & torch.isfinite(r) & torch.isfinite(ax) & torch.isfinite(ay))
            code = torch.where(act & ~fin, torch.full_like(self.code, NONFINITE), self.code)
            commit = act & fin
            i0 = self.istep
            s_old = self.s
            Xs = torch.where(commit, X, self.X)
            Ys = torch.where(commit, Y, self.Y)
            s_new, n, thd, wl, wr, edge = project(b, tid, Xs, Ys, torch.nan_to_num(self.s), self.proj32, self.fastrig, self.projrel)
            # sequential rules of ruler_v2.sim.advance (first failing rule wins)
            def fail(cond, c):
                nonlocal code, commit
                hit = commit & cond & (code == 0)
                code = torch.where(hit, torch.full_like(code, c), code)
                commit = commit & ~hit
            fail(vx < 5.0, VX_LOW)
            fail(edge != 0, PROG_WINDOW)
            smax = torch.maximum(self.smax, s_new)
            fail(smax - s_new > 5.0, PROG_BACK)
            margin = torch.where(n >= 0.0, wl, wr) - self.hw - n.abs()
            fail(margin < 0.0, OFF_TRACK)
            # the failing car keeps its state from this sub-step on (it is frozen; reset by the caller)
            cm = lambda new, old: torch.where(act & fin, new, old)
            self.X, self.Y, self.psi = Xs, Ys, cm(psi, self.psi)
            self.vx, self.vy, self.r, self.ax, self.ay = cm(vx, self.vx), cm(vy, self.vy), cm(r, self.r), cm(ax, self.ax), cm(ay, self.ay)
            self.k, self.tau = cm(k, self.k), cm(tau, self.tau)
            self.s = torch.where(act & fin, s_new, self.s)
            self.n, self.wl, self.wr = cm(n, self.n), cm(wl, self.wl), cm(wr, self.wr)
            self.dpsi = cm(wrap_pi(self.psi - thd), self.dpsi)
            self.smax = torch.where(act & fin, smax, self.smax)
            self.istep = torch.where(act & fin, i0 + 1, i0)
            self.min_margin = torch.where(commit, torch.minimum(self.min_margin, margin), self.min_margin)
            # lap crossings (linear interpolation inside the step, first occurrence only)
            adv = commit & (s_new > s_old)
            denom = torch.where(adv, s_new - s_old, torch.ones_like(s_new))
            c1 = adv & (s_old < L) & (L <= s_new) & torch.isnan(self.tc1)
            self.tc1 = torch.where(c1, (i0.double() + (L - s_old) / denom) * H, self.tc1)
            c2 = adv & (s_old < 2.0 * L) & (2.0 * L <= s_new) & torch.isnan(self.tc2)
            self.tc2 = torch.where(c2, (i0.double() + (2.0 * L - s_old) / denom) * H, self.tc2)
            if self.laps == 2:
                code = torch.where(c2 & (code == 0), torch.full_like(code, FINISHED), code)
                commit = commit & ~c2
            tl = commit & ((self.istep.double()) * H > tlim + 1e-9)
            code = torch.where(tl & (code == 0), torch.full_like(code, TIME_LIMIT), code)
            self.code = code
        self.delta_prev = torch.where(self.code == 0, delta, self.delta_prev)
        self.Fx_prev = torch.where(self.code == 0, Fx, self.Fx_prev)
        return self.code

    def obs_dict(self):
        """Tensors with the keys of the ruler observation (protocol s4.3.1)."""
        L = self.bank.L[self.tid]
        return {"t": self.t, "vx": self.vx, "vy": self.vy, "r": self.r, "s": torch.remainder(self.s, L), "n": self.n,
                "dpsi": self.dpsi, "delta_prev": self.delta_prev, "Fx_prev": self.Fx_prev, "gear": self.k,
                "gear_target": self.ks, "shift_left_ms": self.tau, "lap": self.lap(), "psi": wrap_pi(self.psi),
                "X": self.X, "Y": self.Y}
