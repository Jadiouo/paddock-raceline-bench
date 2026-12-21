"""Closed-loop simulator core: RK4 (h = 1 ms), ZOH controls at 20 ms,
input checks (SDD §4.3), validity checks every integration step (SDD §4.5),
disturbance injection (SDD §4.6).  float64, no fastmath -> deterministic.

In-process API usable by methods for training / optimisation (ruler.sim as a
black box):

    from ruler import sim, track as trk, params as prm
    T = trk.load_track("suzuka"); p = prm.load_params()
    res = sim.run_policy(lambda obs: (delta, Fx), T, p)          # standard
    res = sim.run_policy(fn, T, p, disturb=prm.sample_disturbance(seed, cfg))
    s = sim.Simulator(T, p); s.obs(); s.step(delta, Fx); ...

Decisions (documented):
  * Rate checks: the first control step is checked against delta_prev = 0 and
    Fx_prev = 0 (the car "starts" with zero commands).  Float tolerance
    TOL = 1e-9 on all limit comparisons (round-off of JSON round trips only).
  * The vehicle reference point is the CG (X, Y); n is the signed distance of
    the CG from the centerline; the margin is w_side(s) - width/2 - |n|.
  * Lap time = t(s_unw crosses 2L) - t(s_unw crosses L), crossing instants
    linearly interpolated inside the 1 ms step.  The crossing at t = 0 (start
    line, s = 0) is the first crossing.  The simulation ends at the third
    crossing (s_unw = 2L).
  * Validity rules (SDD §4.5) are evaluated after every 1 ms step; the first
    violation is reported with its time, s and reason.
"""
import math
import numbers

import numpy as np
from numba import njit

from . import params as prm
from . import track as trk
from .vehicle import rk4_step, diagnostics

H = 1e-3            # internal integration step [s]
DT = 0.02           # control period [s]
NSUB = 20
T_LIMIT = 400.0     # SDD §4.5 rule 7
V_MIN = 5.0         # SDD §4.5 rule 5
TOL = 1e-9

OK, NONFINITE, VX_LOW, OFF_TRACK, PROG_WINDOW, PROG_BACK, TIME_LIMIT, FINISHED = 0, 1, 2, 3, 4, 5, 6, 100
REASONS = {
    NONFINITE: "non_finite_state",
    VX_LOW: "vx_below_5",
    OFF_TRACK: "off_track",
    PROG_WINDOW: "progress_outside_window",
    PROG_BACK: "progress_backward_gt_5m",
    TIME_LIMIT: "time_limit_400s",
}

# state vector layout
(S_X, S_Y, S_PSI, S_VX, S_VY, S_R, S_AX, S_SUNW, S_SMAX, S_N, S_DPSI,
 S_MIN_ALL, S_MIN_L2, S_TC1, S_TC2, S_WL, S_WR) = range(17)

_proj = trk.get_kernel()


@njit(cache=True)
def advance(S, I, delta, Fx, nsub, P, tx, ty, tth, tk, twl, twr, ds, N, L, hw, h):
    """Advance nsub RK4 steps with ZOH input; check SDD §4.5 after each step.
    S: float state vector, I[0]: integer step counter (t = I[0]*h)."""
    for _ in range(nsub):
        i0 = I[0]
        X, Y, psi, vx, vy, r, ax = rk4_step(S[S_X], S[S_Y], S[S_PSI], S[S_VX], S[S_VY], S[S_R],
                                            delta, Fx, S[S_AX], P, h)
        I[0] = i0 + 1
        S[S_X] = X
        S[S_Y] = Y
        S[S_PSI] = psi
        S[S_VX] = vx
        S[S_VY] = vy
        S[S_R] = r
        S[S_AX] = ax
        # rule 5: finite
        if not (math.isfinite(X) and math.isfinite(Y) and math.isfinite(psi) and
                math.isfinite(vx) and math.isfinite(vy) and math.isfinite(r) and math.isfinite(ax)):
            return NONFINITE
        s_old = S[S_SUNW]
        s_new, n, thf, wl, wr, edge = _proj(X, Y, s_old, tx, ty, tth, tk, twl, twr, ds, N)
        S[S_SUNW] = s_new
        S[S_N] = n
        S[S_WL] = wl
        S[S_WR] = wr
        d = psi - thf
        S[S_DPSI] = (d + math.pi) % (2.0 * math.pi) - math.pi
        # rule 5: vx >= 5
        if vx < 5.0:
            return VX_LOW
        # rule 4: progress only inside the window / no backward > 5 m
        if edge != 0:
            return PROG_WINDOW
        if s_new > S[S_SMAX]:
            S[S_SMAX] = s_new
        if S[S_SMAX] - s_new > 5.0:
            return PROG_BACK
        # rule 3: |n| <= w_side - width/2
        w = wl if n >= 0.0 else wr
        margin = w - hw - abs(n)
        if margin < S[S_MIN_ALL]:
            S[S_MIN_ALL] = margin
        if s_new >= L and margin < S[S_MIN_L2]:
            S[S_MIN_L2] = margin
        if margin < 0.0:
            return OFF_TRACK
        # lap crossings (linear interpolation inside the step)
        if s_new > s_old:
            if s_old < L <= s_new and math.isnan(S[S_TC1]):   # latch the FIRST crossing only
                S[S_TC1] = (i0 + (L - s_old) / (s_new - s_old)) * h
            if s_old < 2.0 * L <= s_new and math.isnan(S[S_TC2]):
                S[S_TC2] = (i0 + (2.0 * L - s_old) / (s_new - s_old)) * h
                return FINISHED
        # rule 7: 400 s
        if (i0 + 1) * h > 400.0 + 1e-9:
            return TIME_LIMIT
    return OK


def _wrap_pi(a):
    return trk.wrap_pi(a)


class Simulator:
    """One simulation run.  Use obs() -> controller -> step(delta, Fx)."""

    def __init__(self, track, params=None, disturb=None, record=False):
        self.track = track
        self.p = prm.load_params() if params is None else dict(params)
        self.disturb = disturb
        d = disturb or {}
        pp = dict(self.p)
        pp["mu0"] *= d.get("mu0_scale", 1.0)
        pp["CdA"] *= d.get("CdA_scale", 1.0)
        pp["ClA"] *= d.get("ClA_scale", 1.0)
        self.P = prm.params_array(pp)
        self.v0 = self.p["v0"] + d.get("v0_delta", 0.0)
        self.n0 = d.get("n_start", 0.0)
        self.record = record
        self.log = []
        self.controls = []
        self.reset()

    # ----------------------------------------------------------------
    def reset(self):
        T = self.track
        x0, y0, th0 = T.x[0], T.y[0], T.theta[0]
        S = np.zeros(17, dtype=np.float64)
        S[S_X] = x0 - self.n0 * math.sin(th0)
        S[S_Y] = y0 + self.n0 * math.cos(th0)
        S[S_PSI] = th0
        S[S_VX] = self.v0
        S[S_MIN_ALL] = np.inf
        S[S_MIN_L2] = np.inf
        S[S_TC1] = np.nan
        S[S_TC2] = np.nan
        self.S = S
        self.I = np.zeros(2, dtype=np.int64)
        pr = T.project(S[S_X], S[S_Y], S[S_PSI], 0.0)
        S[S_SUNW] = pr["s_unw"]
        S[S_SMAX] = pr["s_unw"]
        S[S_N] = pr["n"]
        S[S_DPSI] = pr["dpsi"]
        S[S_WL] = pr["wL"]
        S[S_WR] = pr["wR"]
        self.delta_prev = 0.0
        self.Fx_prev = 0.0
        self.finished = False
        self.valid = True
        self.reason = None
        self.t_viol = None
        self.s_viol = None
        self.n_steps = 0
        self.log = []
        self.controls = []

    # ----------------------------------------------------------------
    @property
    def t(self):
        return int(self.I[0]) * H

    def obs(self):
        S = self.S
        L = self.track.length
        s_unw = float(S[S_SUNW])
        return {
            "type": "obs",
            "t": self.t,
            "X": float(S[S_X]), "Y": float(S[S_Y]),
            "psi": _wrap_pi(float(S[S_PSI])),
            "vx": float(S[S_VX]), "vy": float(S[S_VY]), "r": float(S[S_R]),
            "s": s_unw % L, "n": float(S[S_N]), "dpsi": float(S[S_DPSI]),
            "lap": int(max(0, math.floor(s_unw / L))),
            "delta_prev": self.delta_prev, "Fx_prev": self.Fx_prev,
        }

    def _invalid(self, reason):
        self.valid = False
        self.finished = True
        self.reason = reason
        self.t_viol = self.t
        self.s_viol = float(self.S[S_SUNW]) % self.track.length

    def check_inputs(self, delta, Fx):
        """SDD §4.3 input checks (reject, never clip).  Returns reason or None.
        bool / str / non-real / non-finite / un-representable values -> malformed_output."""
        p = self.p
        vals = []
        for v in (delta, Fx):
            if isinstance(v, (bool, np.bool_)) or not isinstance(v, numbers.Real):
                return "malformed_output"
            try:
                f = float(v)
            except (OverflowError, ValueError, TypeError):
                return "malformed_output"
            if not math.isfinite(f):
                return "malformed_output"
            vals.append(f)
        delta, Fx = vals
        if abs(delta) > p["delta_max"] + TOL:
            return "input_delta_range"
        if Fx > p["Fd_max"] + TOL or Fx < -p["Fb_max"] - TOL:
            return "input_fx_range"
        if abs(delta - self.delta_prev) > p["delta_dot_max"] * DT + TOL:
            return "input_delta_rate"
        if abs(Fx - self.Fx_prev) > p["Fx_dot_max"] * DT + TOL:
            return "input_fx_rate"
        return None

    def invalidate(self, reason):
        """Used by the loop for protocol-level violations (timeout, malformed...)."""
        if not self.finished:
            self._invalid(reason)

    def step(self, delta, Fx):
        """Apply (delta, Fx) for one 20 ms control period."""
        if self.finished:
            raise RuntimeError("simulation already finished")
        reason = self.check_inputs(delta, Fx)
        if reason is not None:
            self._invalid(reason)
            return
        delta = float(delta)
        Fx = float(Fx)
        T = self.track
        code = advance(self.S, self.I, delta, Fx, NSUB, self.P, T.x, T.y, T.theta, T.kappa,
                       T.wL, T.wR, T.ds, T.N, T.length, 0.5 * self.p["width"], H)
        self.delta_prev = delta
        self.Fx_prev = Fx
        self.n_steps += 1
        if self.record:
            self.controls.append((delta, Fx))
            S = self.S
            ax, ay, uf, ur, _, _ = diagnostics(S[S_VX], S[S_VY], S[S_R], delta, Fx, S[S_AX], self.P)
            self.log.append((self.t, S[S_SUNW], S[S_X], S[S_Y], S[S_PSI], S[S_VX], S[S_VY],
                             S[S_R], S[S_N], ax, ay, uf, ur))
        if code == OK:
            return
        if code == FINISHED:
            self.finished = True
            return
        self._invalid(REASONS[code])

    # ----------------------------------------------------------------
    def result(self):
        S = self.S
        L = self.track.length
        tc1, tc2 = float(S[S_TC1]), float(S[S_TC2])
        lap2 = tc2 - tc1 if (self.valid and self.finished and not math.isnan(tc2)) else None
        nn = lambda x: None if math.isnan(x) else x   # NaN is not valid JSON
        mm = float(S[S_MIN_ALL])
        mm2 = float(S[S_MIN_L2])
        return {
            "valid": bool(self.valid and self.finished and lap2 is not None),
            "reason": self.reason,
            "t_violation": self.t_viol,
            "s_violation": self.s_viol,
            "lap2": lap2,
            "t_cross": [nn(tc1), nn(tc2)],
            "t_end": self.t,
            "min_margin": mm if math.isfinite(mm) else None,
            "min_margin_lap2": mm2 if math.isfinite(mm2) else None,
            "steps": self.n_steps,
            "track_length": L,
            "log": np.array(self.log, dtype=np.float64) if self.record else None,
            "controls": list(self.controls) if self.record else None,
        }


_WARM = False


def warmup(track, params=None):
    """Compile the numba kernels (call before any controller subprocess exists)."""
    global _WARM
    if not _WARM:
        s = Simulator(track, params)
        s.step(0.0, 0.0)
        _WARM = True


def run_policy(policy, track, params=None, disturb=None, record=False, max_steps=None):
    """Run a Python callable policy(obs_dict) -> (delta, Fx) in-process
    (fast path for training; the official scoring uses ruler.loop)."""
    sim = Simulator(track, params, disturb, record)
    k = 0
    while not sim.finished:
        delta, Fx = policy(sim.obs())
        sim.step(delta, Fx)
        k += 1
        if max_steps is not None and k >= max_steps and not sim.finished:
            sim.invalidate("max_steps")
    return sim.result()
