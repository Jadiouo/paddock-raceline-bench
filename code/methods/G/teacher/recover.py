"""Recoverable teacher (R-G phase B): the R-B2 time-varying LQR tracker (bpolicy.Policy) on a CONSERVATIVE plan, plus a thrust boost
when the car is far below the plan speed.  Three ingredients, each measured useful (report/rg_phaseB_v2.md, ablation):

1. Conservative plan (built offline, teacher/README.md): the OCP is solved with a 2.0 m edge margin (nominal: 0.3 m; the development ablation used 1.0 m) and 85% of the
   friction ellipse (nominal 95%), slip-angle caps 0.08/0.07, LSD homotopy as before.  The lap time costs ~3-5% but the plan tube is
   wide enough for the 0.6-1.2 m lateral tracking lag the LQR shows when it starts from a perturbed state or a student's state.
   The out-lap (lap 0) uses a slower plan of the same family (margin 2.0 m, 70% of the ellipse).
2. Thrust boost: the LQR clips the speed error at emax (6 m/s) and its linear thrust law then accelerates gently -- a car at 12 m/s
   on a 40 m/s plan crawls into the next corner and stalls or runs wide.  Below `b_from` * plan speed the thrust is raised to a speed
   loop towards the plan speed, limited by a crude friction-ellipse rule on the measured lateral acceleration (|v r| / b_ay).

3. Far-from-plan fallback: the LQR clips the lateral error at emax[0] = 1.5 m, so a car further away than that gets no extra steering
   demand and the LQR drives it across the track.  Between r_lo = 1.5 m and r_hi = 3.0 m of lateral distance to the plan line the command is
   blended (linearly in the distance) into the conservative centre-line follower of the ruler's reference controller (ruler_v2.
   controllers.reference, training-time use only: Stanley steering + curvature-limited speed profile).  Inside 1.5 m nothing changes.

Memoryless: the command is a function of the protocol observation only (plus the gear-shift timer inherited from bpolicy), so the
labels the student regresses onto are a deterministic function of the state.  Tried and rejected (negative results in the report):
speed-scaling the plan (rho), stiffer/speed-scheduled steering gains, blending in the reference line-follower, a Stanley-like
heading offset for lateral errors beyond the LQR clip, gating the boost by the lateral error, blending the reference controller in on speed/margin triggers (as opposed to only on a large lateral error).
"""
import math

from .bpolicy import Policy, DT

RCFG = dict(boost=1, b_from=0.9, b_to=1.0, b_acc=6.0, b_k=0.4, b_ay=11.0, ref_blend=1, r_lo=1.5, r_hi=3.0)


class RecPolicy(Policy):
    def __init__(self, track, plan_path=None, rcfg=None, pcfg=None):
        super().__init__(track, plan_path=plan_path, cfg=pcfg, mode="E0")
        self.rc = dict(RCFG, **(rcfg or {}))
        self.track_name = track
        self._ref = None

    def reset_state(self):
        self.t_last_shift = -1e9

    def act(self, obs):
        cmd = Policy.act(self, obs)
        s = obs["s"] % self.L
        x = s / self.ds
        i = int(x) % self.N
        f = x - int(x)
        Xt = self.X0 if obs["lap"] == 0 else self.X
        if self.rc["boost"]:
            cmd = self._boost(obs, cmd, max(float(Xt[i, 2]), 1.0))
        if self.rc["ref_blend"] and obs["lap"] >= 1:        # not on the out-lap: the car starts on the centre line, far from a plan that may start at n = 3 m
            err = abs(obs["n"] - (Xt[i, 0] + (Xt[i + 1, 0] - Xt[i, 0]) * f))
            w = min(max((err - self.rc["r_lo"]) / (self.rc["r_hi"] - self.rc["r_lo"]), 0.0), 1.0)
            if w > 0.0:
                if self._ref is None:
                    import mirror as MR
                    self._ref = MR.mirrored_reference(self.track_name)
                self._ref.t_last_shift = self.t_last_shift
                d2, F2, _ = self._ref.act(obs)
                cmd = ((1 - w) * cmd[0] + w * d2, (1 - w) * cmd[1] + w * F2, cmd[2])
        return cmd

    def _boost(self, obs, cmd, vr):
        rc = self.rc
        d, F, g = cmd
        v = obs["vx"]
        if v >= rc["b_from"] * vr or obs["shift_left_ms"] > 0:
            return cmd
        p = self.p
        a_des = min(rc["b_acc"], rc["b_k"] * (rc["b_to"] * vr - v))
        drag = 0.5 * p["rho"] * p["CdA"] * v * v + p["F_roll"]
        ay = abs(v * obs["r"])
        cap = math.sqrt(max(1.0 - (ay / rc["b_ay"]) ** 2, 0.05))
        Fb = min(drag + p["m"] * a_des, p["Fd_max"] * cap)
        rf = 0.995 * p["Fx_dot_max"] * DT
        if Fb > F:
            F = min(Fb, obs["Fx_prev"] + rf)
        return d, F, g
