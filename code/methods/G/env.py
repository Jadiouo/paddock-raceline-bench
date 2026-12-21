"""Training environment: the FROZEN ruler_v2 Simulator as dynamics (imported, never modified), wrapped for RL.

One env step = one 20 ms control step.  The agent outputs a in [-1, 1]^2 (steering target, longitudinal-force target);
obs_lib.shield turns it into a command that is always legal for the ruler, and the rule-based gearbox picks the gear.
The ruler REJECTS (never clips) illegal input and ends the run (s4.3.2) -- the shield removes that failure mode from the
learning problem (design decision D-4 in docs/SDD_v2_RG.md); everything that is physical stays with the ruler.

Episodes: random start position (and a matching conservative speed) on the track, or with probability `p_line` the real
start (s = 0, v0 = 20 m/s, gear0, exactly as in scoring).  Truncated after `ep_steps`; terminated when the ruler marks
the run invalid (off track, vx < 5, ...).  In-model disturbance (v1 ranges, params_v2/disturbance.yaml) is optional.
"""
import math
from dataclasses import dataclass, asdict

import numpy as np

from ruler_v2 import params as prm
from ruler_v2 import sim as simmod
from ruler_v2 import track as trk
from ruler_v2.disturb import load_disturbance_cfg, sample_disturbance
from ruler_v2.sim import S_VY, S_R, S_X, S_Y, S_PSI, S_VX, S_SUNW, S_SMAX, S_N, S_DPSI, S_WL, S_WR, S_AX, S_AY
from ruler_v2.sim import I_K, I_KS, I_TAU

from obs_lib import (OBS_DIM, TrackFeat, Gearbox, build_obs, shield, consts_from_params, PREVIEW_M)


@dataclass
class EnvCfg:
    ep_steps: int = 1000          # 20 s of driving per episode
    p_line: float = 0.25          # probability of the real start line start
    p_plan: float = 0.0           # probability of a start ON THE TEACHER TRAJECTORY (needs a plan), perturbed
    dn_max: float = 1.0
    dpsi_max: float = 0.04
    dv_lo: float = 0.85
    dv_hi: float = 1.03
    n0_max: float = 1.0           # random lateral offset at a random start [m]
    start_a_lat: float = 6.0      # start speed <= sqrt(a / max kappa over the next 150 m)
    r_prog: float = 1.0           # reward per metre of progress along the centre line
    r_margin: float = 0.3         # penalty weight, (1 - margin / margin0)^2 for margin < margin0
    margin0: float = 1.0          # m
    r_term: float = 60.0          # terminal penalty when the ruler marks the run invalid
    r_smooth: float = 0.02        # penalty on |a - a_prev|^2
    r_scale: float = 0.1          # global reward scale (keeps value targets O(10))
    dr_inmodel: bool = True       # in-model parameter / start disturbance (the K = 10 scoring distribution)

    def to_dict(self):
        return asdict(self)


class GenEnv:
    def __init__(self, track_name, seed=0, cfg=None, params=None, plan=None):
        self.name = track_name
        self.cfg = cfg or EnvCfg()
        self.params = prm.load_params() if params is None else dict(params)
        import mirror as MR
        self.track = MR.load_track(track_name)               # "<name>@m" = left-right mirrored twin
        self.feat = TrackFeat.from_track(self.track)
        self.c = consts_from_params(self.params)
        self.hw = 0.5 * self.c["width"]
        self.rng = np.random.default_rng(seed)
        self.dcfg = load_disturbance_cfg()
        self.gearbox = Gearbox(self.c)
        self.sim = None
        self.obs_raw = None
        self.n_ep = 0
        self.steps = 0
        self.a_prev = np.zeros(2)
        self.plan = plan                  # dict(s, X, ds, L) or None
        self.lap_off = 1

    # ---------------------------------------------------------------- reset
    def _pick_gear(self, vx):
        c = self.c
        kr = c["i_f"] * vx / c["R_w"]
        for k in range(1, len(c["gears"]) + 1):
            if c["gears"][k - 1] * kr <= 0.85 * c["omega_max"]:
                return k
        return len(c["gears"])

    def _start_speed(self, s0):
        f = self.feat
        ks = [abs(f.interp(f.kappa, s0 + d)) for d in np.arange(0.0, 150.0, 10.0)]
        v = math.sqrt(self.cfg.start_a_lat / max(max(ks), 1e-4))
        return float(np.clip(v * self.rng.uniform(0.6, 1.0), 10.0, 45.0))

    def reset(self):
        cfg = self.cfg
        dist = sample_disturbance(int(self.rng.integers(0, 2 ** 62)), self.dcfg) if cfg.dr_inmodel else None
        sim = simmod.Simulator(self.track, self.params, dist)
        r = self.rng.random()
        self.lap_off = 0 if r < cfg.p_line else 1
        if r >= cfg.p_line:                                      # flying start: random or on the teacher trajectory
            T = self.track
            s0 = float(self.rng.uniform(0.0, T.length))
            n0 = float(self.rng.uniform(-cfg.n0_max, cfg.n0_max))
            dp0 = float(self.rng.uniform(-0.03, 0.03))
            v0 = self._start_speed(s0)
            plan_dyn = None
            if self.plan is not None and r < cfg.p_line + cfg.p_plan:
                pl = self.plan
                i = int(round(s0 / pl["ds"])) % len(pl["s"])
                n0 = float(pl["X"][i, 0] + self.rng.uniform(-cfg.dn_max, cfg.dn_max))
                n0 = min(max(n0, -(self.feat.interp(self.feat.wR, s0) - self.hw - 0.5)), self.feat.interp(self.feat.wL, s0) - self.hw - 0.5)
                dp0 = float(pl["X"][i, 1] + self.rng.uniform(-cfg.dpsi_max, cfg.dpsi_max))
                fv = self.rng.uniform(cfg.dv_lo, cfg.dv_hi)
                v0 = float(np.clip(pl["X"][i, 2] * fv, 8.0, 85.0))
                plan_dyn = (pl["X"][i, 3] * fv, pl["X"][i, 4] * fv, pl["X"][i, 5], pl["X"][i, 6])     # vy, r, delta, Fx
            x, y, th = T.pose(s0)
            S, I = sim.S, sim.I
            S[S_X] = x - n0 * math.sin(th)
            S[S_Y] = y + n0 * math.cos(th)
            S[S_PSI] = th + dp0
            S[S_VX] = v0
            k = self._pick_gear(v0)
            I[I_K] = I[I_KS] = k
            I[I_TAU] = 0
            pr = T.project(S[S_X], S[S_Y], S[S_PSI], s0)
            S[S_SUNW] = S[S_SMAX] = pr["s_unw"]
            S[S_N], S[S_DPSI], S[S_WL], S[S_WR] = pr["n"], pr["dpsi"], pr["wL"], pr["wR"]
            if plan_dyn is not None:
                S[S_VY], S[S_R] = plan_dyn[0], plan_dyn[1]
                sim.delta_prev, sim.Fx_prev = float(plan_dyn[2]), float(plan_dyn[3])
        self.sim = sim
        self.gearbox.reset()
        self.steps = 0
        self.a_prev[:] = 0.0
        self.n_ep += 1
        self.obs_raw = sim.obs()
        return self.build()

    def teacher_obs(self):
        """Protocol observation with the lap number as the DRIVER sees it (flying starts count as lap >= 1)."""
        return dict(self.obs_raw, lap=self.obs_raw["lap"] + self.lap_off)

    def build(self):
        return build_obs(self.teacher_obs(), self.feat, self.c)

    # ---------------------------------------------------------------- step
    def step(self, a):
        """-> (obs, reward, terminated, truncated, info).  Does NOT auto-reset (see vec.py)."""
        cfg, sim, o = self.cfg, self.sim, self.obs_raw
        a = np.clip(np.asarray(a, dtype=np.float64), -1.0, 1.0)
        delta, Fx = shield(a, o, self.c)
        gear = self.gearbox(o)
        s_old = float(sim.S[S_SUNW])
        sim.step(delta, Fx, int(gear))
        self.steps += 1
        info = {}
        if sim.finished and not sim.valid:
            reward = -cfg.r_term
            term = True
            info["reason"] = sim.reason
            info["input_reject"] = bool(sim.reason and sim.reason.startswith(("input_", "malformed")))
        else:
            ds = float(sim.S[S_SUNW]) - s_old
            n = float(sim.S[S_N])
            w = sim.S[S_WL] if n >= 0.0 else sim.S[S_WR]
            margin = float(w) - self.hw - abs(n)
            pen_m = cfg.r_margin * max(0.0, 1.0 - margin / cfg.margin0) ** 2
            pen_a = cfg.r_smooth * float(np.sum((a - self.a_prev) ** 2))
            reward = cfg.r_prog * ds - pen_m - pen_a
            term = False
            info["ds"] = ds
        reward *= cfg.r_scale
        self.a_prev = a
        trunc = (not term) and (sim.finished or self.steps >= cfg.ep_steps)
        if not sim.finished:
            self.obs_raw = sim.obs()
        obs = self.build()
        info["speed"] = float(sim.S[S_VX])
        return obs, float(reward), bool(term), bool(trunc), info


# ---------------------------------------------------------------- evaluation of a deterministic policy
def lap_eval(track_name, act_fn, params=None, laps=2, max_steps=None):
    """Run the deterministic policy `act_fn(obs_vector) -> a` for the real scoring start (2 laps by default) in the
    in-process Simulator.  Returns the ruler result dict plus 'steps'.  Used for model selection and fine-tune curves;
    NOT the official score (that is harness_v2 through policy.py)."""
    p = prm.load_params() if params is None else dict(params)
    tr = trk.load_track(track_name)
    feat = TrackFeat.from_track(tr)
    c = consts_from_params(p)
    gb = Gearbox(c)
    sim = simmod.Simulator(tr, p, laps=laps)
    k = 0
    while not sim.finished:
        o = sim.obs()
        a = act_fn(build_obs(o, feat, c))
        d, F = shield(a, o, c)
        sim.step(d, F, int(gb(o)))
        k += 1
        if max_steps is not None and k >= max_steps and not sim.finished:
            sim.invalidate("max_steps")
    r = sim.result()
    r["log"] = None
    r["steps"] = k
    r["s_end"] = float(sim.S[S_SUNW])
    return r
