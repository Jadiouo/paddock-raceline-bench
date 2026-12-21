"""Closed-loop simulator core v2 (SDD_v2 s4.3-s4.5, T.1.8-T.1.9): RK4 h = 1 ms, ZOH controls at 20 ms,
input checks incl. gear command, validity every integration step, two-lap rule with crossing interpolation.

P1 SLICE SCOPE (what is implemented / not):  implemented -- Simulator with obs/step/result, in-process
`run_policy`, all of s4.3.2 (reject vs clip, via inputs.check), s4.5 rules 1-7, s4.6.2 disturbance
scaling (v1 ranges, in-model only).  NOT implemented -- loop.py (JSON-lines subprocess protocol),
score.py, integrity/entry/sandbox, offmodel perturbations, results JSON of s4.6.6.

Decisions (documented):
  * The vehicle reference point is the CG; margin = w_side(s) - width/2 - |n|.
  * Rate checks: the first control step is checked against delta_prev = 0, Fx_prev = 0; the gear against
    gear0 (the engaged state at t = 0).
  * `gear` of step() must be a Python/numpy integer (not bool/float); anything else is malformed_output.
  * Lap time = t(s_unw crosses 2L) - t(s_unw crosses L), each crossing latched at its FIRST occurrence and
    linearly interpolated inside the 1 ms step; the run ends at the second crossing (s_unw = 2L).
  * record=True logs one row per control step; Fz[4], F_r, F_eng come from the FIRST RK4 stage of the last
    1 ms sub-step of that control step (the forces actually applied), a_x/a_y are the held RK4 means.
"""
import math

import numpy as np
from numba import njit

from . import params as prm
from . import track as trk
from . import inputs
from .road import road_table
from .params import H_STEP as H, DT_CTRL as DT, P_USE3D, P_M, P_G
from .vehicle import (road_at, step_core, wheel_core, N_OUT, O_FZ, O_FR, O_FENG, O_FX, O_FY, O_LIM, N_T3, T_SMU, T_CMU, T_SPHI, T_CPHI,
                      T_KN, T_OZ, T_KH, T_TH, T_N)

NSUB = 20
V_MIN = 5.0
TOL = inputs.TOL

OK, NONFINITE, VX_LOW, OFF_TRACK, PROG_WINDOW, PROG_BACK, TIME_LIMIT, FINISHED = 0, 1, 2, 3, 4, 5, 6, 100
REASONS = {
    NONFINITE: "non_finite_state",
    VX_LOW: "vx_below_5",
    OFF_TRACK: "off_track",
    PROG_WINDOW: "progress_outside_window",
    PROG_BACK: "progress_backward_gt_5m",
    TIME_LIMIT: "time_limit",
}

(S_X, S_Y, S_PSI, S_VX, S_VY, S_R, S_AX, S_AY, S_SUNW, S_SMAX, S_N, S_DPSI,
 S_MIN_ALL, S_MIN_L2, S_TC1, S_TC2, S_WL, S_WR, S_TH, S_AIR, S_PHIB, S_PHIBD) = range(22)   # S_TH (v3): foot-point heading of the last projection
(I_STEP, I_K, I_KS, I_TAU) = range(4)

_proj = trk.get_kernel()


@njit(cache=True)
def advance(S, I, delta, Fx, nsub, P, tx, ty, tth, tk, twl, twr, ds, N, L, hw, h, tlim, buf, rec, do_rec,
            nlaps, tcx, E, T3, RS):
    """nsub RK4 steps with ZOH input; SDD §4.5 checked after each step.
    S float state, I int state (step counter, k, k*, tau_s), buf scratch (N_OUT), rec log row (N_OUT)."""
    for j in range(nsub):
        i0 = I[I_STEP]
        # rule 5 also covers the auxiliaries a_x, a_y held from the previous step (a poisoned aux would otherwise be
        # absorbed by the tyre model and never surface in the next output; V2-V5 poisoning of a_x / a_y)
        if not (math.isfinite(S[S_AX]) and math.isfinite(S[S_AY])):
            return NONFINITE
        if P[P_USE3D] != 0.0:
            RS[0] = S[S_SUNW]
            RS[1] = S[S_N]
            RS[2] = S[S_TH]
            RS[3] = S[S_PHIB]
            RS[4] = S[S_PHIBD]
            T3[T_TH] = S[S_TH]
            T3[T_N] = S[S_N]
            road_at(E, ds, N, L, S[S_SUNW], T3)
            # airborne counter (SDD v3 s3.4): N_s <= 0 at the start of the sub-step
            vv = S[S_VX] * S[S_VX] + S[S_VY] * S[S_VY]
            if P[P_M] * (((P[P_G] * T3[T_CMU]) * T3[T_CPHI]) + (vv * T3[T_KN])) <= 0.0:
                S[S_AIR] += 1.0
        if do_rec and j == nsub - 1:
            # forces actually applied in the last sub-step (first RK4 stage of that step)
            wheel_core(S[S_VX], S[S_VY], S[S_R], delta, Fx, S[S_AX], S[S_AY], I[I_K], I[I_TAU], P, T3, rec)
        X, Y, psi, vx, vy, r, ax, ay, k, ks, tau = step_core(
            S[S_X], S[S_Y], S[S_PSI], S[S_VX], S[S_VY], S[S_R], delta, Fx, S[S_AX], S[S_AY],
            I[I_K], I[I_KS], I[I_TAU], P, E, ds, N, L, RS, T3, h, buf)
        S[S_PHIB] = RS[3]
        S[S_PHIBD] = RS[4]
        I[I_STEP] = i0 + 1
        I[I_K] = k
        I[I_KS] = ks
        I[I_TAU] = tau
        S[S_X] = X
        S[S_Y] = Y
        S[S_PSI] = psi
        S[S_VX] = vx
        S[S_VY] = vy
        S[S_R] = r
        S[S_AX] = ax
        S[S_AY] = ay
        # rule 5: all states and auxiliaries (a_x, a_y) finite
        if not (math.isfinite(X) and math.isfinite(Y) and math.isfinite(psi) and
                math.isfinite(vx) and math.isfinite(vy) and math.isfinite(r) and
                math.isfinite(ax) and math.isfinite(ay)):
            return NONFINITE
        s_old = S[S_SUNW]
        s_new, n, thf, wl, wr, edge = _proj(X, Y, s_old, tx, ty, tth, tk, twl, twr, ds, N)
        S[S_SUNW] = s_new
        S[S_N] = n
        S[S_TH] = thf
        S[S_WL] = wl
        S[S_WR] = wr
        d = psi - thf
        S[S_DPSI] = (d + math.pi) % (2.0 * math.pi) - math.pi
        # rule 5: vx >= 5
        if vx < 5.0:
            return VX_LOW
        # rule 4: progress only inside the window / not backwards by > 5 m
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
        # rule 2: lap crossings, linear interpolation inside the step, first occurrence only
        if s_new > s_old:
            if s_old < L <= s_new and math.isnan(S[S_TC1]):
                S[S_TC1] = (i0 + (L - s_old) / (s_new - s_old)) * h
            if s_old < 2.0 * L <= s_new and math.isnan(S[S_TC2]):
                S[S_TC2] = (i0 + (2.0 * L - s_old) / (s_new - s_old)) * h
                if nlaps == 2:
                    return FINISHED
            for jl in range(3, nlaps + 1):        # practice runs (s4.6.4): crossings of 3L ... nlaps*L
                if s_old < jl * L <= s_new and math.isnan(tcx[jl - 3]):
                    tcx[jl - 3] = (i0 + (jl * L - s_old) / (s_new - s_old)) * h
                    if jl == nlaps:
                        return FINISHED
        # rule 7: T_lim(track)
        if (i0 + 1) * h > tlim + 1e-9:
            return TIME_LIMIT
    return OK


def tier_is_3d(elev):
    """S0 addendum 3: a track runs 3D only if its elevation data is tier A or B and at least one point is valid; C / missing => flat."""
    if elev is None:
        return False
    try:
        return str(elev["source_tier"]) in ("A", "B") and bool(np.any(elev["valid"]))
    except KeyError:
        return False


class Simulator:
    """One simulation run.  obs() -> controller -> step(delta, Fx, gear)."""

    def __init__(self, track, params=None, disturb=None, record=False, laps=2):
        """`laps` (default 2 = standard scoring) > 2 is the practice run of s4.6.4 (N + 2 laps, time limit
        T_lim * laps / 2).  `disturb` keys (all optional, missing = nominal): in-model mu0_scale, CdA_scale,
        ClA_scale, n_start, v0_delta (s4.6.2); off-model mu0_f_scale, mu0_r_scale, b_aero_add,
        roll_dist_f_add (s4.6.3, applied directly by the ruler)."""
        if int(laps) < 2:
            raise ValueError("laps must be >= 2")
        _g = trk._guard()                          # L1 (harness_v3/guard.py): no-op unless the train phase is sealed
        if _g is not None:
            _g.check_polyline(track.name, track.x, track.y, "Simulator")
        self.laps = int(laps)
        self.p = prm.load_params() if params is None else dict(params)
        if self.p.get("width_source", "tumftm") == "override":
            # SDD v3 s2.6 / D2: widths from the data's wL3 / wR3 (TUMFTM widths plus the measured overrides of P0d); the legal-width RULE is unchanged
            if getattr(track, "elev", None) is None:
                raise ValueError(f"track {track.name!r} has no elevation.npz but width_source=override")
            trk.validate_elev(track.name, track.elev, track.N)
            import copy
            track = copy.copy(track)
            track.wL = np.ascontiguousarray(track.elev["wL3"], dtype=np.float64)
            track.wR = np.ascontiguousarray(track.elev["wR3"], dtype=np.float64)
        self.track = track
        self.disturb = disturb
        # SDD v3 S0 addendum 3 (item 5): effective flat = requested flat OR source_tier not in {A, B}.  force_3d stays an explicit override.
        self.flat_requested = bool(self.p["flat"])
        self.flat_reason = "param" if self.flat_requested else "3d"
        if not self.flat_requested and not self.p["force_3d"] and not tier_is_3d(getattr(track, "elev", None)):
            self.p = dict(self.p)
            self.p["flat"] = True
            self.flat_reason = "tier_flat"
        d = disturb or {}
        pp = dict(self.p)
        pp["mu0_f"] *= d.get("mu0_scale", 1.0) * d.get("mu0_f_scale", 1.0)   # mu0_scale: ONE factor on BOTH axles
        pp["mu0_r"] *= d.get("mu0_scale", 1.0) * d.get("mu0_r_scale", 1.0)
        pp["CdA"] *= d.get("CdA_scale", 1.0)
        pp["ClA"] *= d.get("ClA_scale", 1.0)
        pp["b_aero"] += d.get("b_aero_add", 0.0)
        pp["roll_dist_f"] += d.get("roll_dist_f_add", 0.0)
        self.P = prm.params_array(pp)
        if self.P[prm.P_USE3D] != 0.0:
            if getattr(track, 'elev', None) is None:
                raise ValueError(f"track {track.name!r} has no elevation.npz but flat=off or force_3d=True (SDD v3: no silent flat fallback)")
            trk.validate_elev(track.name, track.elev, track.N)
        self.N_gears = len(self.p["gears"])
        self.gear0 = int(round(self.p["gear0"]))
        self.v0 = self.p["v0"] + d.get("v0_delta", 0.0)
        self.n0 = d.get("n_start", 0.0)
        self.tlim = trk.time_limit_s(track) * self.laps / 2.0
        self.record = record
        self._buf = np.zeros(N_OUT)
        self._rec = np.zeros(N_OUT)
        self._T3 = np.zeros(N_T3)
        self._RS = np.zeros(5)
        self.E = self._build_E(track, self.p)
        self.reset()

    @staticmethod
    def _build_E(track, p):
        """(6, N) road terms [sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z] (SDD v3 s3.3) with the V3-D3 switches applied.
        Unused (dummy) when the 3D path is off (flat and not force_3d)."""
        N = track.N
        if (p["flat"] and not p["force_3d"]) or getattr(track, "elev", None) is None:
            return np.zeros((9, 1))
        e = track.elev
        zeros = np.zeros(N)
        if p["elev_variant"] == "common" and not p["flat"]:       # D3 auxiliary report: smoothed GLO-30 grade only, no kappa_v, no banking
            return road_table(track.kappa, e["mu_common"] if p["gravity"] else zeros, zeros, zeros, track.ds)
        mu = e["mu"] if p["gravity"] else zeros
        phi = e["phi"] if p["bank"] else zeros
        kv = e["kappa_v"] if p["normal_curv"] else zeros
        if p["flat"]:
            mu, phi, kv = zeros, zeros, zeros
        return road_table(track.kappa, mu, phi, kv, track.ds)

    # ----------------------------------------------------------------
    def reset(self):
        T = self.track
        x0, y0, th0 = T.x[0], T.y[0], T.theta[0]
        S = np.zeros(22, dtype=np.float64)
        S[S_X] = x0 - self.n0 * math.sin(th0)
        S[S_Y] = y0 + self.n0 * math.cos(th0)
        S[S_PSI] = th0
        S[S_VX] = self.v0
        S[S_MIN_ALL] = np.inf
        S[S_MIN_L2] = np.inf
        S[S_TC1] = np.nan
        S[S_TC2] = np.nan
        self.S = S
        self.I = np.zeros(4, dtype=np.int64)
        self.I[I_K] = self.gear0
        self.I[I_KS] = self.gear0
        pr = T.project(S[S_X], S[S_Y], S[S_PSI], 0.0)
        S[S_SUNW] = pr["s_unw"]
        S[S_SMAX] = pr["s_unw"]
        S[S_N] = pr["n"]
        S[S_DPSI] = pr["dpsi"]
        S[S_TH] = pr["th"]
        S[S_WL] = pr["wL"]
        S[S_WR] = pr["wR"]
        self.tcx = np.full(max(self.laps - 2, 1), np.nan, dtype=np.float64)
        self.delta_prev = 0.0
        self.Fx_prev = 0.0
        self.finished = False
        self.valid = True
        self.reason = None
        self.t_viol = None
        self.s_viol = None
        self.n_steps = 0
        self.n_shifts = 0
        self.log = []

    @property
    def t(self):
        return int(self.I[I_STEP]) * H

    def aux(self):
        S, I = self.S, self.I
        return (float(S[S_AX]), float(S[S_AY]), int(I[I_K]), int(I[I_KS]), int(I[I_TAU]))

    def obs(self):
        S, I = self.S, self.I
        L = self.track.length
        s_unw = float(S[S_SUNW])
        return {
            "type": "obs", "t": self.t,
            "X": float(S[S_X]), "Y": float(S[S_Y]), "psi": trk.wrap_pi(float(S[S_PSI])),
            "vx": float(S[S_VX]), "vy": float(S[S_VY]), "r": float(S[S_R]),
            "s": s_unw % L, "n": float(S[S_N]), "dpsi": float(S[S_DPSI]),
            "lap": int(max(0, math.floor(s_unw / L))),
            "delta_prev": self.delta_prev, "Fx_prev": self.Fx_prev,
            "gear": int(I[I_K]), "gear_target": int(I[I_KS]), "shift_left_ms": int(I[I_TAU]),
            # v3 additions (SDD v3 s4.2(4)): current road grade, banking and vertical curvature; 0.0 when flat or unknown
            "grade": self._road_now(0), "bank": self._road_now(1), "kappa_v": self._road_now(2),
        }

    def _road_info(self):
        """Audit fields (SDD v3 s4.2, D3): data tier and what the run actually used."""
        e = getattr(self.track, "elev", None)
        used = bool(self.P[prm.P_USE3D] != 0.0 and e is not None and e.get("valid") is not None and bool(np.any(e["valid"])))
        return {"source_tier": None if e is None else str(e["source_tier"]), "elev_variant": self.p["elev_variant"], "flat": bool(self.p["flat"]),
                "flat_requested": self.flat_requested, "flat_reason": self.flat_reason, "elevation_used": used, "kv_known": None if e is None else bool(e["kv_known"]), "bank_known": None if e is None else bool(e["bank_known"])}

    def _road_now(self, which):
        """grade = tan(mu), bank = phi [rad], kappa_v at the current progress (linear interpolation of the E table)."""
        E = self.E
        if E.shape[1] == 1 or self.track.elev is None:
            return 0.0
        N, ds, L = self.track.N, self.track.ds, self.track.length
        sw = float(self.S[S_SUNW]) % L
        i = int(sw / ds) % N
        j = (i + 1) % N
        f = (sw - i * ds) / ds
        if which == 0:
            return float(np.tan(np.arcsin(E[0, i] + (E[0, j] - E[0, i]) * f)))
        if which == 1:
            return float(np.arcsin(E[2, i] + (E[2, j] - E[2, i]) * f))
        e = self.track.elev
        return float((e["kappa_v"][i] + (e["kappa_v"][j] - e["kappa_v"][i]) * f)) if self.p["normal_curv"] else 0.0

    def _invalid(self, reason):
        self.valid = False
        self.finished = True
        self.reason = reason
        self.t_viol = self.t
        self.s_viol = float(self.S[S_SUNW]) % self.track.length

    def check_inputs(self, delta, Fx, gear):
        """s4.3.2 / T.1.8 (reject, never clip).  Returns the reason code or None."""
        return inputs.check((delta, Fx, gear), (self.delta_prev, self.Fx_prev, None), self.aux(),
                            self.P, vx=float(self.S[S_VX]))

    def invalidate(self, reason):
        """For protocol-level violations (timeout, ...) raised by the (future) loop."""
        if not self.finished:
            self._invalid(reason)

    def step(self, delta, Fx, gear):
        """Apply (delta, Fx, gear) for one 20 ms control period."""
        if self.finished:
            raise RuntimeError("simulation already finished")
        reason = self.check_inputs(delta, Fx, gear)
        if reason is not None:
            self._invalid(reason)
            return
        delta = float(delta)
        Fx = float(Fx)
        S, I = self.S, self.I
        # shift state machine, command side (SDD §4.2.5)
        ax_, ay_, k, ks, tau = inputs.apply_gear_cmd(self.aux(), gear, float(S[S_VX]), self.P)
        if tau != int(I[I_TAU]):
            self.n_shifts += 1
        I[I_KS] = ks
        I[I_TAU] = tau
        T = self.track
        code = advance(S, I, delta, Fx, NSUB, self.P, T.x, T.y, T.theta, T.kappa, T.wL, T.wR, T.ds,
                       T.N, T.length, 0.5 * self.p["width"], H, self.tlim, self._buf, self._rec,
                       bool(self.record), self.laps, self.tcx, self.E, self._T3, self._RS)
        self.delta_prev = delta
        self.Fx_prev = Fx
        self.n_steps += 1
        if self.record:
            rc = self._rec
            use = []
            for a0 in (0, 2):                      # axle usage sum_w |F_w| / sum_w mu_w Fz_w (s4.6.6 use_f, use_r)
                num = den = 0.0
                for i in (a0, a0 + 1):
                    num += math.hypot(rc[O_FX + i], rc[O_FY + i])
                    den += rc[O_LIM + i]
                use.append(num / den if den > 1e-9 else 0.0)
            self.log.append((self.t, S[S_SUNW], S[S_X], S[S_Y], S[S_PSI], S[S_VX], S[S_VY], S[S_R],
                             S[S_N], S[S_AX], S[S_AY], int(I[I_K]), int(I[I_KS]), int(I[I_TAU]),
                             rc[O_FR], rc[O_FENG], rc[O_FZ], rc[O_FZ + 1], rc[O_FZ + 2], rc[O_FZ + 3],
                             delta, Fx, int(gear), rc[O_FX], rc[O_FX + 1], rc[O_FX + 2], rc[O_FX + 3],
                             use[0], use[1]))
        if code == OK:
            return
        if code == FINISHED:
            self.finished = True
            return
        self._invalid(REASONS[code])

    # ----------------------------------------------------------------
    LOG_COLS = ("t", "s_unw", "X", "Y", "psi", "vx", "vy", "r", "n", "ax", "ay", "gear", "gear_target",
                "shift_left_ms", "F_r", "F_eng", "Fz_FL", "Fz_FR", "Fz_RL", "Fz_RR", "delta", "Fx_cmd",
                "gear_cmd", "Fxw_FL", "Fxw_FR", "Fxw_RL", "Fxw_RR", "use_f", "use_r")

    def result(self):
        S = self.S
        L = self.track.length
        tc1, tc2 = float(S[S_TC1]), float(S[S_TC2])
        lap2 = tc2 - tc1 if (self.valid and self.finished and not math.isnan(tc2)) else None
        nn = lambda x: None if math.isnan(x) else x
        tcs = [tc1, tc2] + [float(x) for x in self.tcx[:max(self.laps - 2, 0)]]
        lap_times = None
        if self.valid and self.finished and not any(math.isnan(x) for x in tcs):
            lap_times = [tcs[i] - tcs[i - 1] for i in range(1, len(tcs))]       # laps 2 .. laps
        mm = float(S[S_MIN_ALL])
        mm2 = float(S[S_MIN_L2])
        return {
            "valid": bool(self.valid and self.finished and lap2 is not None),
            "reason": self.reason, "t_violation": self.t_viol, "s_violation": self.s_viol,
            "lap2": lap2, "laps": self.laps, "lap_times": lap_times, "t_cross": [nn(tc1), nn(tc2)], "t_end": self.t,
            "min_margin": mm if math.isfinite(mm) else None,
            "min_margin_lap2": mm2 if math.isfinite(mm2) else None,
            "steps": self.n_steps, "airborne_steps": int(self.S[S_AIR]), "n_shifts": self.n_shifts, "track_length": L,
            "ruler_status": "UNFROZEN",
            "road": self._road_info(),
            "log": np.array(self.log, dtype=np.float64) if self.record else None,
            "log_cols": self.LOG_COLS if self.record else None,
        }


_WARM = False


def warmup(track, params=None):
    """Compile the numba kernels (before any timing)."""
    global _WARM
    if not _WARM:
        s = Simulator(track, params, record=True)
        s.step(0.0, 0.0, s.gear0)
        _WARM = True


def run_policy(policy, track, params=None, disturb=None, record=False, max_steps=None):
    """In-process run of policy(obs) -> (delta, Fx, gear)."""
    sim = Simulator(track, params, disturb, record)
    k = 0
    while not sim.finished:
        delta, Fx, gear = policy(sim.obs())
        sim.step(delta, Fx, gear)
        k += 1
        if max_steps is not None and k >= max_steps and not sim.finished:
            sim.invalidate("max_steps")
    return sim.result()
