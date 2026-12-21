"""refctl.py -- numpy-only copy of the conservative reference controller (ruler_v2/controllers/reference.py, SDD_v2 s3.2) used as the BACKUP
driver of the receding-horizon shield.  Same law (curvature feed-forward + Stanley feedback, curvature-limited speed profile, rate-limited
commands, engine-speed gear hysteresis); the only change is that the track comes from arrays (data_v2/tracks/<name>/ files, curvature_clean)
instead of a ruler_v2 Track, and scipy's filters are replaced by numpy equivalents.  Deterministic, memory = the gear-shift timestamp only.
"""
import math

import numpy as np

A_LAT, A_ACC, A_DEC, V_CAP = 10.0, 6.0, 8.0, 75.0
K_PSI, K_N, V_SOFT, K_V = 1.0, 1.2, 3.0, 2.0
W_UP, W_DN, W_DN_MAX, SHIFT_HOLD_S = 0.92, 0.55, 0.88, 0.6


def _uniform_wrap(a, w):
    """scipy.ndimage.uniform_filter1d(a, size=w, mode='wrap') (origin 0)."""
    n = len(a)
    out = np.zeros(n)
    for k in range(w):
        out += np.roll(a, (w // 2) - k)
    return out / w


def _maxfilt_wrap(a, w):
    """scipy.ndimage.maximum_filter1d(a, size=w, mode='wrap')."""
    n = len(a)
    out = np.full(n, -np.inf)
    for k in range(w):
        out = np.maximum(out, np.roll(a, (w // 2) - k))
    return out


class RefProfile:
    """Per-track arrays (built once per run)."""
    def __init__(self, p, kappa_clean, length, lat_scale=1.0):
        self.lat_scale = float(lat_scale)
        N = len(kappa_clean)
        self.N, self.length, self.ds = N, float(length), float(length) / N
        self.L_wb = p["lf"] + p["lr"]
        Fzf = p["m"] * p["g"] * p["lr"] / self.L_wb
        Fzr = p["m"] * p["g"] * p["lf"] / self.L_wb
        mu = lambda mu0, Fz: mu0 * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])
        caf = p["B_f"] * p["C_f"] * mu(p["mu0_f"], Fzf) * Fzf
        car = p["B_r"] * p["C_r"] * mu(p["mu0_r"], Fzr) * Fzr
        self.K_us = p["m"] / self.L_wb * (p["lr"] / caf - p["lf"] / car)
        w = max(1, int(round(10.0 / self.ds)))
        self.kappa_s = _uniform_wrap(np.asarray(kappa_clean, dtype=np.float64), w)
        self.v_ref, self.a_ref = self._speed_profile()

    def _speed_profile(self):
        ds, N = self.ds, self.N
        w = max(1, int(round(30.0 / ds)))
        env = _maxfilt_wrap(np.abs(self.kappa_s), w)
        v = np.minimum(np.sqrt(A_LAT * self.lat_scale ** 2 / np.maximum(env, 1e-4)), V_CAP)
        for _ in range(2):
            for k in range(N - 1, -N, -1):
                i = k % N
                j = (i + 1) % N
                v[i] = min(v[i], math.sqrt(v[j] * v[j] + 2.0 * A_DEC * ds))
        for _ in range(2):
            for k in range(0, 2 * N):
                i = k % N
                j = (i + 1) % N
                v[j] = min(v[j], math.sqrt(v[i] * v[i] + 2.0 * A_ACC * ds))
        return v, (np.roll(v, -1) ** 2 - v ** 2) / (2.0 * ds)

    def interp(self, arr, s):
        s = s % self.length
        i = int(s / self.ds) % self.N
        j = (i + 1) % self.N
        f = (s - i * self.ds) / self.ds
        return arr[i] + (arr[j] - arr[i]) * f


class RefController:
    slip_brake = False          # shield variant V2: brake gentler when the OBSERVED slip (vy, r) is large

    def __init__(self, p, prof):
        self.p, self.prof = p, prof
        self.gears = list(p["gears"])
        self.NG = len(self.gears)
        self.t_last_shift = -1e9

    def _gear(self, obs):
        p = self.p
        k, ks, tau = obs["gear"], obs["gear_target"], obs["shift_left_ms"]
        if tau > 0:
            return ks
        if obs["t"] - self.t_last_shift < SHIFT_HOLD_S:
            return k
        v = max(obs["vx"], 0.0)
        k_ratio = p["i_f"] * v / p["R_w"]
        w_raw = self.gears[k - 1] * k_ratio
        cmd = k
        if k < self.NG and w_raw > W_UP * p["omega_max"]:
            cmd = k + 1
        elif k > 1 and w_raw < W_DN * p["omega_max"] and self.gears[k - 2] * k_ratio <= W_DN_MAX * p["omega_max"]:
            cmd = k - 1
        if cmd != k:
            self.t_last_shift = obs["t"]
        return cmd

    def act(self, obs):
        p, P = self.p, self.prof
        s, n, dpsi, vx = obs["s"], obs["n"], obs["dpsi"], obs["vx"]
        v = max(vx, 1.0)
        la = 0.3 * v + 3.0
        kap = P.interp(P.kappa_s, s + la)
        d_ff = (P.L_wb + P.K_us * v * v) * kap
        d_des = d_ff - K_PSI * dpsi - math.atan(K_N * n / (v + V_SOFT))
        vt = P.interp(P.v_ref, s + 0.2 * v)
        a_ff = P.interp(P.a_ref, s + 0.2 * v)
        fb = 1.0
        if self.slip_brake:
            fb = (1.0 - min(max((abs(obs["vy"]) - 0.5) / 2.5, 0.0), 0.6)) * (1.0 - min(max((abs(obs["r"]) - 0.2) / 0.6, 0.0), 0.5))
        a_des = min(max(a_ff + K_V * (vt - vx), -1.2 * A_DEC * fb), A_ACC)
        F_res = 0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"]
        Fx_des = p["m"] * a_des + F_res
        dmax = 0.98 * p["delta_max"]
        rate_d = 0.95 * p["delta_dot_max"] * 0.02
        d = min(max(d_des, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rate_d), obs["delta_prev"] + rate_d)
        rate_f = 0.95 * p["Fx_dot_max"] * 0.02
        F = min(max(Fx_des, -0.95 * p["Fb_max"]), 0.95 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rate_f), obs["Fx_prev"] + rate_f)
        return d, F, self._gear(obs)


class MinRescue(RefController):
    """Counterfactual minimal backup (attribution experiment, phase B): NO curvature feed-forward, NO speed profile.  Brakes to a constant
    `V_HOLD` m/s (above the ruler's vx >= 5 rule) and steers back to the centre line with the Stanley terms only (heading + offset)."""
    V_HOLD = 14.0

    def act(self, obs):
        p, P = self.p, self.prof
        n, dpsi, vx = obs["n"], obs["dpsi"], obs["vx"]
        v = max(vx, 1.0)
        d_des = -K_PSI * dpsi - math.atan(K_N * n / (v + V_SOFT))
        a_des = min(max(K_V * (self.V_HOLD - vx), -1.2 * A_DEC), 2.0)
        F_res = 0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"]
        Fx_des = p["m"] * a_des + F_res
        dmax = 0.98 * p["delta_max"]
        rate_d = 0.95 * p["delta_dot_max"] * 0.02
        d = min(max(d_des, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rate_d), obs["delta_prev"] + rate_d)
        rate_f = 0.95 * p["Fx_dot_max"] * 0.02
        F = min(max(Fx_des, -0.95 * p["Fb_max"]), 0.95 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rate_f), obs["Fx_prev"] + rate_f)
        return d, F, self._gear(obs)
