"""Reference controller v3 (SDD_v2 s3.2 location; T7/V2-M6 smoke test; v3: adds the m g sin(mu) feed-forward from obs['grade']): follows the centerline at a
conservative, curvature-limited speed with automatic gear changes.  Track-agnostic (no track names): reads
data_v3/tracks/<track>/ (incl. curvature_clean.npz for the curvature feed-forward) and params_v3/gt3.yaml
only.  Deterministic.

  steering = feed-forward (L + K_us v^2) * kappa_clean_smoothed(s + lookahead)
             - K_PSI dpsi - atan(K_N n / (v + V_SOFT))                         (Stanley-type feedback)
  speed    = profile from the curvature envelope with lateral limit A_LAT and forward/backward passes
             (A_ACC / A_DEC); P-controller on vx plus drag + rolling feed-forward.
  gear     = engine-speed hysteresis:  up when w_raw > W_UP*w_max, down when w_raw < W_DN*w_max and the
             lower gear stays below W_DN_MAX*w_max; during a shift it repeats gear_target; no new shift
             within SHIFT_HOLD_S of the last one.
Commands are rate-limited/clipped by the controller itself so it never violates SDD §4.3 (the ruler
rejects, it does not clip).
"""
import json
import math
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from ..params import load_params
from ..track import load_track

A_LAT = 10.0      # m/s^2 lateral acceleration for the speed profile (conservative)
A_ACC = 6.0       # m/s^2
A_DEC = 8.0       # m/s^2
V_CAP = 75.0      # m/s
K_PSI = 1.0
K_N = 1.2
V_SOFT = 3.0
K_V = 2.0         # 1/s
W_UP = 0.92       # up-shift when raw engine speed exceeds this fraction of omega_max
W_DN = 0.55       # down-shift when raw engine speed is below this fraction ...
W_DN_MAX = 0.88   # ... and the lower gear would stay below this fraction of omega_max
SHIFT_HOLD_S = 0.6


class ReferenceController:
    def __init__(self, track_name, params=None):
        self.p = load_params() if params is None else params
        self.track = load_track(track_name)
        T = self.track
        p = self.p
        self.L_wb = p["lf"] + p["lr"]
        Fzf = p["m"] * p["g"] * p["lr"] / self.L_wb
        Fzr = p["m"] * p["g"] * p["lf"] / self.L_wb
        mu = lambda mu0, Fz: mu0 * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])
        caf = p["B_f"] * p["C_f"] * mu(p["mu0_f"], Fzf) * Fzf
        car = p["B_r"] * p["C_r"] * mu(p["mu0_r"], Fzr) * Fzr
        self.K_us = p["m"] / self.L_wb * (p["lr"] / caf - p["lf"] / car)
        kap = T.kappa_clean if T.kappa_clean is not None else T.kappa
        w = max(1, int(round(10.0 / T.ds)))
        self.kappa_s = uniform_filter1d(kap, size=w, mode="wrap")
        self.v_ref = self._speed_profile()
        self.gears = list(p["gears"])
        self.N = len(self.gears)
        self.t_last_shift = -1e9

    def _speed_profile(self):
        T = self.track
        ds = T.ds
        w = max(1, int(round(30.0 / ds)))
        env = maximum_filter1d(np.abs(self.kappa_s), size=w, mode="wrap")
        v = np.minimum(np.sqrt(A_LAT / np.maximum(env, 1e-4)), V_CAP)
        N = T.N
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
        self.a_ref = (np.roll(v, -1) ** 2 - v ** 2) / (2.0 * ds)
        return v

    def _gear(self, obs):
        p = self.p
        k, ks, tau = obs["gear"], obs["gear_target"], obs["shift_left_ms"]
        if tau > 0:
            return ks                                  # repeat the target (anything else is rejected)
        if obs["t"] - self.t_last_shift < SHIFT_HOLD_S:
            return k
        v = max(obs["vx"], 0.0)
        k_ratio = p["i_f"] * v / p["R_w"]
        w_raw = self.gears[k - 1] * k_ratio
        cmd = k
        if k < self.N and w_raw > W_UP * p["omega_max"]:
            cmd = k + 1
        elif k > 1 and w_raw < W_DN * p["omega_max"] and self.gears[k - 2] * k_ratio <= W_DN_MAX * p["omega_max"]:
            cmd = k - 1
        if cmd != k:
            self.t_last_shift = obs["t"]
        return cmd

    def act(self, obs):
        p = self.p
        T = self.track
        s, n, dpsi, vx = obs["s"], obs["n"], obs["dpsi"], obs["vx"]
        v = max(vx, 1.0)
        la = 0.3 * v + 3.0
        kap = T.interp(self.kappa_s, s + la)
        d_ff = (self.L_wb + self.K_us * v * v) * kap
        d_des = d_ff - K_PSI * dpsi - math.atan(K_N * n / (v + V_SOFT))
        vt = T.interp(self.v_ref, s + 0.2 * v)
        a_ff = T.interp(self.a_ref, s + 0.2 * v)
        a_des = min(max(a_ff + K_V * (vt - vx), -1.2 * A_DEC), A_ACC)
        F_res = 0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"]
        g1 = obs.get("grade", 0.0)                          # v3: road grade tan(mu) from the observation; gravity along the road m g sin(mu)
        F_res += p["m"] * p["g"] * (g1 / math.sqrt(1.0 + g1 * g1))
        Fx_des = p["m"] * a_des + F_res
        dmax = 0.98 * p["delta_max"]
        rate_d = 0.95 * p["delta_dot_max"] * 0.02
        d = min(max(d_des, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rate_d), obs["delta_prev"] + rate_d)
        rate_f = 0.95 * p["Fx_dot_max"] * 0.02
        F = min(max(Fx_des, -0.95 * p["Fb_max"]), 0.95 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rate_f), obs["Fx_prev"] + rate_f)
        return d, F, self._gear(obs)


def serve(make_controller):
    """JSON-lines protocol of SDD_v2 s4.3.1 on stdin/stdout."""
    ctrl = None
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            ctrl = make_controller(msg["track"])
        elif typ == "obs":
            d, F, g = ctrl.act(msg)
            sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    a = ap.parse_args(argv)
    serve(lambda t: ReferenceController(t or a.track))


if __name__ == "__main__":
    main()
