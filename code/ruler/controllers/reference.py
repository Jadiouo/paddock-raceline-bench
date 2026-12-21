"""Reference controller (SDD T7 smoke test): follows the centerline at a low,
curvature-limited speed.  Track-agnostic: reads data/tracks/<track>/processed.npz
and params/gt3.yaml only.  Deterministic, uses feedback on n, dpsi, vx.

  steering  = feedforward  (L + K_us v^2) * kappa(s + lookahead)
              + Stanley feedback  -k_psi*dpsi - atan(k_n * n / (v + v_soft))
  speed     = profile from curvature envelope with lateral limit A_LAT and
              forward/backward passes (A_ACC / A_DEC); P-controller on vx
              plus drag + rolling feed-forward.
Commands are rate-limited/clipped by the controller itself so that it never
violates SDD §4.3 (the ruler rejects, it does not clip).
"""
import json
import math
import sys

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

from ..params import load_params
from ..track import load_track

A_LAT = 10.0      # m/s^2 lateral acceleration used for the speed profile (conservative)
A_ACC = 6.0      # m/s^2
A_DEC = 8.0      # m/s^2
V_CAP = 75.0     # m/s
K_PSI = 1.0
K_N = 1.2
V_SOFT = 3.0
K_V = 2.0        # 1/s, speed P gain; commanded accel = profile accel + K_V * (v_ref - v)


class ReferenceController:
    def __init__(self, track_name, params=None):
        self.p = load_params() if params is None else params
        self.track = load_track(track_name)
        T = self.track
        p = self.p
        self.L_wb = p["lf"] + p["lr"]
        # static understeer gradient from linear cornering stiffness (feed-forward only)
        Fzf = p["m"] * p["g"] * p["lr"] / self.L_wb
        Fzr = p["m"] * p["g"] * p["lf"] / self.L_wb
        mu = lambda Fz: p["mu0"] * (1 + p["k_mu"] * (Fz - p["Fz0"]) / p["Fz0"])
        caf = p["B_f"] * p["C_f"] * mu(Fzf) * Fzf
        car = p["B_r"] * p["C_r"] * mu(Fzr) * Fzr
        self.K_us = p["m"] / self.L_wb * (p["lr"] / caf - p["lf"] / car)
        # curvature (smoothed over ~10 m) for feed-forward
        w = max(1, int(round(10.0 / T.ds)))
        self.kappa_s = uniform_filter1d(T.kappa, size=w, mode="wrap")
        self.v_ref = self._speed_profile()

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
        # profile acceleration v dv/ds (feed-forward for the speed tracker)
        self.a_ref = (np.roll(v, -1) ** 2 - v ** 2) / (2.0 * ds)
        return v

    def act(self, obs):
        p = self.p
        T = self.track
        s, n, dpsi, vx = obs["s"], obs["n"], obs["dpsi"], obs["vx"]
        v = max(vx, 1.0)
        la = 0.3 * v + 3.0
        kap = T.interp(self.kappa_s, s + la)
        d_ff = (self.L_wb + self.K_us * v * v) * kap
        d_des = d_ff - K_PSI * dpsi - math.atan(K_N * n / (v + V_SOFT))
        # speed
        vt = T.interp(self.v_ref, s + 0.2 * v)
        a_ff = T.interp(self.a_ref, s + 0.2 * v)
        a_des = min(max(a_ff + K_V * (vt - vx), -1.2 * A_DEC), A_ACC)
        F_res = 0.5 * p["rho"] * p["CdA"] * vx * vx + p["F_roll"]
        Fx_des = p["m"] * a_des + F_res
        # limits (stay strictly inside SDD §4.3)
        dmax = 0.98 * p["delta_max"]
        rate_d = 0.95 * p["delta_dot_max"] * 0.02
        d = min(max(d_des, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rate_d), obs["delta_prev"] + rate_d)
        rate_f = 0.95 * p["Fx_dot_max"] * 0.02
        F = min(max(Fx_des, -0.95 * p["Fb_max"]), 0.95 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rate_f), obs["Fx_prev"] + rate_f)
        return d, F


def serve(make_controller):
    """JSON-lines protocol of SDD §4.3 on stdin/stdout."""
    ctrl = None
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            ctrl = make_controller(msg["track"])
        elif typ == "obs":
            d, F = ctrl.act(msg)
            sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    a = ap.parse_args(argv)
    # the init message names the track as well; --track is honoured for the protocol check
    serve(lambda t: ReferenceController(t or a.track))


if __name__ == "__main__":
    main()
