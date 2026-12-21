"""shield.py -- receding-horizon backup shield for the scoring controller (R-G phase B, SDD_v2_RG s15).

Every 10 Hz decision tick: copy the observed state into the vehicle-model copy (vmodel.py), apply the STUDENT's command for the tick
(0.1 s, held), then run the conservative reference controller (refctl.py, the backup driver) for `horizon_s` and look whether the car
stays on the track (margin >= margin_min, no ruler validity violation).  If yes, the student's command is released.  If not, and the
backup from the current state survives longer than the student path, the backup drives for at least `hold_s` (hysteresis) and the
student takes over again only after its own check passes.  If neither survives, the student keeps driving.

Compliance (SDD_v2 T.7.1): a prediction from the CURRENT observed state over a horizon <= THR-HORIZON = 10 s (here 4 s) is allowed; no
rollout from synthetic states, none before the run; the model is a copy of the frozen vehicle equations; numba compile + rollouts are
counted in the CPU budget THR-CPU-GEN (measured by the evaluation driver).  Declared in MANIFEST.json under "shield" for the verifier.
Stateless across runs.  Counters (ticks, overrides) are kept for the evaluation only; nothing leaves the process.
"""
import math

import numpy as np

import vmodel as VM
from refctl import RefProfile, RefController, MinRescue

DEFAULT = dict(enabled=True, horizon_s=5.0, backup_scales=[1.0, 0.8, 0.65], margin_min=0.4, hold_s=1.5, calm_vy=1.0, calm_r=0.15, calm_n=0.6, tick_steps=10, backup_kind="ref", calm_off=False, slip_brake=False, model_sub=2, any_backup_ok=True, fast_check=True, fast_v=0.85, fast_vy=0.6, fast_r=0.12, fast_n=0.5, fast_dpsi=0.15, full_every=10, speed_env=True, env_k=1.05, env_lat_scale=1.25)


class Shield:
    def __init__(self, root, track_name, cfg=None):
        from pathlib import Path
        self.cfg = dict(DEFAULT, **(cfg or {}))
        root = Path(root)
        d = root / "data_v2" / "tracks" / track_name
        self.p = VM.load_params(root / "params_v2" / "gt3.yaml")
        P = VM.params_array(self.p)
        z = np.load(d / "processed.npz")
        import json
        L = json.load(open(d / "meta.json"))["length_m"]
        trk = VM.TrackArrays(z["x"], z["y"], z["theta"], z["kappa"], z["wL"], z["wR"], L)
        kc = d / "curvature_clean.npz"
        kap = np.load(kc)["kappa_clean"] if kc.exists() else z["kappa"]
        self.profs = [RefProfile(self.p, kap, L, lat_scale=sc) for sc in self.cfg["backup_scales"]]   # backup drivers: reference law at 1 / 0.8 / 0.65 of its speed
        self.prof = self.profs[0]
        self.prof_env = RefProfile(self.p, kap, L, lat_scale=self.cfg["env_lat_scale"])   # geometry-only quasi-steady speed profile (a_lat ~ 12.5 m/s2)
        self.model = VM.ModelSim(P, self.p["width"], trk, sub=int(self.cfg["model_sub"]))
        self.ref = RefController(self.p, self.prof)         # the live backup driver (its profile is chosen when the backup is engaged)
        self.reset()
        self._warm()

    def reset(self):
        self.prev = None
        self.mode = "student"
        self.t_switch = -1e9
        self.k = 0
        self.ticks = 0
        self.overrides = 0
        self.backup_steps = 0
        self.steps = 0
        self.backup_idx = 0
        self.env_steps = 0
        self.fast_skips = 0
        self.s_prev = None
        self.dist = self.backup_dist = self.env_dist = 0.0
        self.last_source = "student"
        self.ref.t_last_shift = -1e9

    def _warm(self):
        """Compile the numba kernels before the first scored step, on a SYNTHETIC straight track (no geometry of the scored track is used
        before the run; SDD_v2 T.7.1)."""
        N, ds = 200, 5.0
        sx = np.arange(N) * ds
        dummy = VM.TrackArrays(sx, np.zeros(N), np.zeros(N), np.zeros(N), np.full(N, 6.0), np.full(N, 6.0), N * ds)
        m = VM.ModelSim(self.model.P, self.p["width"], dummy, sub=int(self.cfg["model_sub"]))
        g0 = int(self.p["gear0"])
        o = dict(t=0.0, X=0.0, Y=0.0, psi=0.0, vx=20.0, vy=0.0, r=0.0, s=1.0, n=0.0, dpsi=0.0, lap=0, delta_prev=0.0, Fx_prev=0.0, gear=g0,
                 gear_target=g0, shift_left_ms=0)
        m.set_from_obs(o)
        m.step(0.0, 0.0, g0)

    # ------------------------------------------------------------------ held accelerations (not observed) from consecutive observations
    def _acc(self, o):
        if self.prev is None or o["t"] - self.prev["t"] <= 1e-9:
            return 0.0, 0.0
        dt = o["t"] - self.prev["t"]
        return (o["vx"] - self.prev["vx"]) / dt - o["vy"] * o["r"], (o["vy"] - self.prev["vy"]) / dt + o["vx"] * o["r"]

    def _survive(self, m, ref, steps):
        """Run `ref` on model m for `steps` control steps.  Returns (time survived [s], min margin)."""
        mm = 1e9
        for k in range(steps):
            ob = m.obs()
            d, F, g = ref.act(ob)
            if m.step(d, F, int(g)) != VM.OK:
                return k * 0.02, mm
            mg = m.margin()
            if mg < mm:
                mm = mg
            if mg < self.cfg["margin_min"]:
                return k * 0.02, mm
        return steps * 0.02, mm

    def _fresh_ref(self, idx=0):
        r = (MinRescue if self.cfg["backup_kind"] == "min" else RefController)(self.p, self.profs[idx])
        r.slip_brake = bool(self.cfg["slip_brake"])
        r.t_last_shift = self.ref.t_last_shift
        return r

    def filter(self, o, cmd):
        """o: observation dict (protocol), cmd: the student's legal command (delta, Fx, gear).  Returns the command to send."""
        c = self.cfg
        self.steps += 1
        s_unw = o["lap"] * self.model.trk.length + o["s"]
        ds_ = 0.0 if self.s_prev is None else max(s_unw - self.s_prev, 0.0)
        self.s_prev = s_unw
        self.dist += ds_
        tick = (self.k % c["tick_steps"]) == 0
        self.k += 1
        ax, ay = self._acc(o)
        self.prev = {k: o[k] for k in ("t", "vx", "vy", "r")}
        if tick and c["fast_check"] and self.mode == "student" and self.ticks % c["full_every"] != 0 and self._obviously_safe(o):
            self.ticks += 1                      # cheap speed / lateral-offset / stability check passed: no rollout this tick
            self.fast_skips += 1
            tick = False
        if tick:
            self.ticks += 1
            H = int(round(c["horizon_s"] / 0.02))
            m = self.model
            m.set_from_obs(o, ax, ay)
            ok = m.step(cmd[0], cmd[1], cmd[2]) == VM.OK and m.margin() >= c["margin_min"]
            t_stu = 0.02
            if ok:
                for _ in range(c["tick_steps"] - 1):                 # the student command is held for the rest of the tick
                    ok = m.step(cmd[0], cmd[1], cmd[2]) == VM.OK and m.margin() >= c["margin_min"]
                    if not ok:
                        break
                if ok:
                    snap = m.clone()                                   # state after the student's tick; try the backup drivers in order
                    t_stu = 0.0
                    for idx in range(len(self.profs) if c["any_backup_ok"] else 1):
                        mm = snap.clone()
                        t_i, _ = self._survive(mm, self._fresh_ref(idx), H - c["tick_steps"])
                        t_stu = max(t_stu, t_i + c["tick_steps"] * 0.02)
                        if t_stu >= c["horizon_s"] - 1e-9:
                            break
                    ok = t_stu >= c["horizon_s"] - 1e-9
            else:
                t_stu = 0.0
            if self.mode == "student":
                if not ok:
                    best, t_best = None, -1.0
                    for idx in range(len(self.profs)):              # first backup that survives the whole horizon; else the longest survivor
                        m.set_from_obs(o, ax, ay)
                        t_ref, _ = self._survive(m, self._fresh_ref(idx), H)
                        if t_ref > t_best + 1e-9:
                            best, t_best = idx, t_ref
                        if t_ref >= c["horizon_s"] - 1e-9:
                            break
                    if t_best >= c["horizon_s"] - 1e-9 and t_stu < c["horizon_s"] - 1e-9:    # viability rule: act only when a backup can still save the car
                        self.ref = self._fresh_ref(best)
                        self.mode = "backup"
                        self.t_switch = o["t"]
                        self.overrides += 1
                        self.backup_idx = best
            else:
                w_free = (self.model.S[VM.S_WL] if o["n"] >= 0 else self.model.S[VM.S_WR]) - self.model.hw
                calm = c["calm_off"] or abs(o["vy"]) < c["calm_vy"] and abs(o["r"]) < c["calm_r"] and abs(o["n"]) < c["calm_n"] * max(w_free, 0.5)
                if ok and calm and o["t"] - self.t_switch >= c["hold_s"]:       # hand back only when the car is calm and the student check passes
                    self.mode = "student"
        if self.mode == "backup":
            self.backup_steps += 1
            self.backup_dist += ds_
            self.last_source = "backup"
            return self.ref.act(o)
        if c["speed_env"]:                      # speed envelope: never faster than env_k x the quasi-steady profile 0.3 s ahead -> use the reference's brake
            v_env = c["env_k"] * self.prof_env.interp(self.prof_env.v_ref, o["s"] + 0.3 * o["vx"])
            if o["vx"] > v_env:
                d_r, F_r, g_r = self._env_ref.act(o) if hasattr(self, "_env_ref") else self._mk_env_ref().act(o)
                self.env_steps += 1
                self.env_dist += ds_
                self.last_source = "env"
                return (cmd[0], min(cmd[1], F_r), cmd[2])
        self.last_source = "student"
        return cmd

    def _obviously_safe(self, o):
        """Cheap test (no rollout): slower than fast_v x the quasi-steady profile 0.3 s ahead, small slip / yaw rate / heading error,
        well inside the track.  A full rollout check still runs every `full_every` ticks."""
        c, P, T = self.cfg, self.prof_env, self.model.trk
        if o["vx"] > c["fast_v"] * P.interp(P.v_ref, o["s"] + 0.3 * o["vx"]):
            return False
        if abs(o["vy"]) > c["fast_vy"] or abs(o["r"]) > c["fast_r"] or abs(o["dpsi"]) > c["fast_dpsi"]:
            return False
        i = int(o["s"] / T.ds) % T.N
        w_free = (T.wL[i] if o["n"] >= 0 else T.wR[i]) - self.model.hw
        return abs(o["n"]) <= c["fast_n"] * w_free

    def _mk_env_ref(self):
        self._env_ref = RefController(self.p, self.profs[0])
        return self._env_ref

    def stats(self):
        return {"ticks": self.ticks, "overrides": self.overrides, "backup_frac": self.backup_steps / max(1, self.steps), "env_frac": self.env_steps / max(1, self.steps), "fast_skip_frac": self.fast_skips / max(1, self.ticks),
                "backup_dist_frac": self.backup_dist / max(self.dist, 1e-9), "env_dist_frac": self.env_dist / max(self.dist, 1e-9)}
