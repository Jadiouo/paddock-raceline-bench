"""GPU-resident RL environment on top of the batched torch dynamics (tdyn.py).

N cars (spread over the training tracks) step together; observation, rule-based gearbox, action shield, reward, truncation
and auto-reset are all tensor ops on `device`, so a PPO loop that also lives on the device never copies data per step.
The policy acts at 10 Hz (`action_repeat` = 5 control steps of 20 ms; the physics stays at 50 Hz / 1 kHz RK4).

Start states (short episodes): with probability `p_plan` the car is placed on the TEACHER's trajectory (OCP plan of that
track, when one exists) at a random arc length, perturbed (lateral offset, heading, speed); with `p_line` at the real start
line (v0, gear0, like scoring); otherwise on the centre line at a conservative speed.  Episode length is random between
`ep_min_s` and `ep_max_s`.  Same reward as env.py (progress, edge margin, smoothness, terminal penalty), scaled.
"""
import math
from dataclasses import dataclass, asdict

import numpy as np
import torch

import obs_lib as OL
from obs_lib import TrackFeat, consts_from_params
from tdyn import (TrackBank, BatchSim, wrap_pi, NSUB, FINISHED, REASONS_T)
from ruler_v2 import params as prm
from ruler_v2.disturb import load_disturbance_cfg


@dataclass
class TEnvCfg:
    action_repeat: int = 5        # 10 Hz policy over 50 Hz control
    ep_min_s: float = 4.0
    ep_max_s: float = 30.0
    p_plan: float = 0.6
    p_line: float = 0.15
    dn_max: float = 1.0           # perturbation of a plan start: lateral offset [m] (uniform +-)
    dpsi_max: float = 0.04        # rad
    dv_lo: float = 0.85           # speed factor range on the plan speed
    dv_hi: float = 1.03
    start_a_lat: float = 6.0
    r_prog: float = 1.0
    r_margin: float = 0.3
    margin0: float = 1.0
    r_term: float = 60.0
    r_smooth: float = 0.02
    r_scale: float = 0.1
    dr_inmodel: bool = True

    def to_dict(self):
        return asdict(self)


def interp(arr, bank, tid, s):
    """arr [T, Nmax] on each track's ds grid, linear, periodic (feat arrays; same as TrackFeat.interp)."""
    L, ds, N = bank.L[tid], bank.ds[tid], bank.N[tid]
    s = torch.remainder(s, L)
    i = torch.remainder(torch.floor(s / ds).long(), N)
    j = torch.remainder(i + 1, N)
    f = (s - i * ds) / ds
    a = arr[tid, i]
    return a + (arr[tid, j] - a) * f


class TorchEnv:
    def __init__(self, tracks, n_envs, cfg=None, device="cpu", dtype=torch.float32, seed=0, plans=None, params=None):
        """tracks: list of track names (env e runs on tracks[e % len]).  plans: {track: dict(s, X, ds, L)} teacher
        trajectories (numpy) used for the plan starts."""
        self.cfg = cfg or TEnvCfg()
        self.dev = torch.device(device)
        self.dt = dtype
        self.params = prm.load_params() if params is None else dict(params)
        self.c = consts_from_params(self.params)
        self.tracks = list(tracks)
        feats = None
        self.bank = TrackBank(self.tracks, self.dev)
        feats = [TrackFeat.from_track(t) for t in self.bank.tracks]
        self.fk = _pad(feats, "kappa", self.bank, self.dev)
        self.fwl = _pad(feats, "wL", self.bank, self.dev)
        self.fwr = _pad(feats, "wR", self.bank, self.dev)
        self.N = n_envs
        self.tid = torch.arange(n_envs, device=self.dev) % len(self.tracks)
        self.sim = BatchSim(self.bank, self.tid, self.params, self.dev, dtype)
        self.g = torch.Generator(device=self.dev).manual_seed(seed)
        self.dcfg = load_disturbance_cfg()
        self.gears = torch.as_tensor(self.c["gears"], dtype=torch.float64, device=self.dev)
        # teacher plan start tables: [T, Nmax] of (n, dpsi, vx) on the plan grid + validity
        T = len(self.tracks)
        Nmax = self.fk.shape[1]
        self.has_plan = torch.zeros(T, dtype=torch.bool, device=self.dev)
        self.pX = torch.zeros(T, Nmax, 7, dtype=torch.float64, device=self.dev)       # plan [n, dpsi, vx, vy, r, delta, Fx]
        self.pds = torch.ones(T, dtype=torch.float64, device=self.dev)
        self.pN = torch.ones(T, dtype=torch.long, device=self.dev)
        for ti, name in enumerate(self.tracks):
            pl = (plans or {}).get(name)
            if pl is None:
                continue
            n_ = len(pl["s"])
            self.has_plan[ti] = True
            self.pX[ti, :n_] = torch.as_tensor(pl["X"], device=self.dev)
            self.pds[ti] = float(pl["ds"])
            self.pN[ti] = n_
        self.max_steps = torch.zeros(n_envs, dtype=torch.long, device=self.dev)
        self.steps = torch.zeros(n_envs, dtype=torch.long, device=self.dev)
        self.a_prev = torch.zeros(n_envs, 2, dtype=dtype, device=self.dev)
        self.t_last = torch.full((n_envs,), -1e9, dtype=torch.float64, device=self.dev)
        self.a_hold = torch.zeros(n_envs, 2, dtype=dtype, device=self.dev)
        self.lap_off = torch.zeros(n_envs, dtype=torch.long, device=self.dev)       # 1 = flying start (not an out-lap)
        self._idx_all = torch.arange(n_envs, device=self.dev)
        self._graph = None
        self.syncfree = False          # T4 option: masked device-side reset (no nonzero / .any() host syncs)
        self.reset_idx(torch.arange(n_envs, device=self.dev))

    # ---------------------------------------------------------------- random numbers
    def _u(self, n, lo=0.0, hi=1.0, dtype=torch.float64):
        return lo + (hi - lo) * torch.rand(n, generator=self.g, device=self.dev, dtype=dtype)

    # ---------------------------------------------------------------- reset
    def pick_gear(self, vx):
        c = self.c
        w = self.gears[None, :] * c["i_f"] * vx[:, None] / c["R_w"]
        ok = w <= 0.85 * c["omega_max"]
        first = torch.argmax(ok.int(), dim=1) + 1
        return torch.where(ok.any(dim=1), first, torch.full_like(first, len(c["gears"])))

    def reset_idx(self, idx):
        cfg, b, n = self.cfg, self.bank, len(idx)
        if n == 0:
            return
        tid = self.tid[idx]
        L, ds = b.L[tid], b.ds[tid]
        r = self._u(n)
        use_line = r < cfg.p_line
        use_plan = (~use_line) & (r < cfg.p_line + cfg.p_plan) & self.has_plan[tid]
        s0 = self._u(n) * L
        # conservative centre-line start (also the fallback)
        ks = torch.stack([interp(self.fk, b, tid, s0 + d).abs() for d in np.arange(0.0, 150.0, 10.0)], dim=1).max(dim=1).values
        v_c = torch.sqrt(cfg.start_a_lat / ks.clamp(min=1e-4)) * self._u(n, 0.6, 1.0)
        v_c = v_c.clamp(10.0, 45.0)
        n0 = self._u(n, -1.0, 1.0)
        dp0 = self._u(n, -0.03, 0.03)
        v0 = v_c
        # plan start
        pi = torch.remainder(torch.floor(s0 / self.pds[tid] + 0.5).long(), self.pN[tid])
        px = self.pX[tid, pi]                                           # [n, 7]
        fv = self._u(n, cfg.dv_lo, cfg.dv_hi)
        n_pl = px[:, 0] + self._u(n, -cfg.dn_max, cfg.dn_max)
        dp_pl = px[:, 1] + self._u(n, -cfg.dpsi_max, cfg.dpsi_max)
        v_pl = px[:, 2] * fv
        lim_l = interp(self.fwl, b, tid, s0) - 0.5 * self.c["width"] - 0.5
        lim_r = interp(self.fwr, b, tid, s0) - 0.5 * self.c["width"] - 0.5
        n_pl = torch.maximum(torch.minimum(n_pl, lim_l), -lim_r)
        n0 = torch.where(use_plan, n_pl, n0)
        dp0 = torch.where(use_plan, dp_pl, dp0)
        v0 = torch.where(use_plan, v_pl.clamp(8.0, 85.0), v0)
        # in-model disturbance
        if cfg.dr_inmodel:
            d = self.dcfg
            mu = self._u(n, d["mu0_scale"]["low"], d["mu0_scale"]["high"])
            cda = self._u(n, d["CdA_scale"]["low"], d["CdA_scale"]["high"])
            cla = self._u(n, d["ClA_scale"]["low"], d["ClA_scale"]["high"])
            nst = self._u(n, d["n_start"]["low"], d["n_start"]["high"])
            vm = d["v0_delta"]
            vdel = self._u(n, vm["magnitude_low"], vm["magnitude_high"]) * torch.where(self._u(n) < 0.5, -1.0, 1.0)
        else:
            mu = cda = cla = None
            nst = torch.zeros(n, dtype=torch.float64, device=self.dev)
            vdel = nst
        gear = self.pick_gear(v0)
        sline = torch.zeros(n, dtype=torch.float64, device=self.dev)
        self.sim.place(idx, torch.where(use_line, sline, s0), torch.where(use_line, nst, n0),
                       torch.where(use_line, sline, dp0), torch.where(use_line, self.params["v0"] + vdel, v0),
                       torch.where(use_line, torch.full_like(gear, int(round(self.params["gear0"]))), gear),
                       mu, cda, cla, line=None)
        if bool(use_line.any()):                     # exact real start for these cars (sample 0, not interpolated)
            li = idx[use_line]
            z = torch.zeros(len(li), dtype=torch.float64, device=self.dev)
            self.sim.place(li, z, nst[use_line], z, self.params["v0"] + vdel[use_line],
                           int(round(self.params["gear0"])),
                           None if mu is None else mu[use_line], None if cda is None else cda[use_line],
                           None if cla is None else cla[use_line], line=True)
        if bool(use_plan.any()):
            pi_ = idx[use_plan]
            sim = self.sim
            sim.vy[pi_] = (px[use_plan, 3] * fv[use_plan]).to(self.dt)
            sim.r[pi_] = (px[use_plan, 4] * fv[use_plan]).to(self.dt)
            sim.delta_prev[pi_] = px[use_plan, 5].to(self.dt)
            sim.Fx_prev[pi_] = px[use_plan, 6].to(self.dt)
        tmin, tmax = cfg.ep_min_s, cfg.ep_max_s
        self.max_steps[idx] = (self._u(n, tmin, tmax) / (NSUB * 1e-3)).long() // cfg.action_repeat
        self.lap_off[idx] = (~use_line).long()
        self.steps[idx] = 0
        self.a_prev[idx] = 0.0
        self.a_hold[idx] = 0.0
        self.t_last[idx] = -1e9

    # ---------------------------------------------------------------- observation
    def obs(self):
        """float32 [N, OBS_DIM], torch twin of obs_lib.build_obs."""
        sim, b, c = self.sim, self.bank, self.c
        o = sim.obs_dict()
        tid, s = self.tid, o["s"]
        hw = 0.5 * c["width"]
        ml = interp(self.fwl, b, tid, s) - hw - o["n"]
        mr = interp(self.fwr, b, tid, s) - hw + o["n"]
        gear = o["gear"]
        w_raw = self.gears[gear - 1] * c["i_f"] * o["vx"].double().clamp(min=0.0) / c["R_w"]
        N = self.N
        v = torch.zeros(N, OL.OBS_DIM, dtype=torch.float64, device=self.dev)
        vx = o["vx"].double()
        v[:, 0] = vx / 50.0
        v[:, 1] = o["vy"].double() / 4.0
        v[:, 2] = o["r"].double() / 0.8
        v[:, 3] = o["n"] / 5.0
        v[:, 4] = o["dpsi"] / 0.5
        v[:, 5] = ml.clamp(max=10.0) / 5.0
        v[:, 6] = mr.clamp(max=10.0) / 5.0
        v[:, 7] = o["delta_prev"].double() / c["delta_max"]
        v[:, 8] = o["Fx_prev"].double() / 20000.0
        g0 = 9
        v[:, g0:g0 + OL.N_GEARS_MAX] = (gear[:, None] - 1 == torch.arange(OL.N_GEARS_MAX, device=self.dev)[None, :]).double()
        p0 = g0 + OL.N_GEARS_MAX
        for j, d in enumerate(OL.PREVIEW_M):
            v[:, p0 + j] = interp(self.fk, b, tid, s + d) * OL.KAPPA_SCALE
        q = p0 + len(OL.PREVIEW_M)
        v[:, q] = w_raw / c["omega_max"]
        v[:, q + 1] = (o["shift_left_ms"] > 0).double()
        v[:, q + 2] = (interp(self.fwl, b, tid, s + 40.0) + interp(self.fwr, b, tid, s + 40.0)) / 20.0
        v[:, q + 3] = vx * vx * v[:, p0 + 5].abs() / OL.KAPPA_SCALE / 100.0
        v[:, q + 4] = ((o["lap"] + self.lap_off) == 0).double()
        return v.clamp(-5.0, 5.0).float()

    # ---------------------------------------------------------------- command side
    def gearbox(self):
        c, sim = self.c, self.sim
        k, ks, tau, t = sim.k, sim.ks, sim.tau, sim.t
        vx = sim.vx.double().clamp(min=0.0)
        kr = c["i_f"] * vx / c["R_w"]
        ng = len(c["gears"])
        w = self.gears[k - 1] * kr
        wlow = self.gears[(k - 2).clamp(min=0)] * kr
        up = (k < ng) & (w > OL.W_UP * c["omega_max"])
        dn = (k > 1) & (w < OL.W_DN * c["omega_max"]) & (wlow <= OL.W_DN_MAX * c["omega_max"])
        hold = (t - self.t_last) < OL.SHIFT_HOLD_S
        cmd = torch.where(up, k + 1, torch.where(dn, k - 1, k))
        cmd = torch.where(hold, k, cmd)
        cmd = torch.where(tau > 0, ks, cmd)
        changed = (cmd != k) & (tau <= 0)
        self.t_last = torch.where(changed, t, self.t_last)
        return cmd

    def shield(self, a):
        c, sim = self.c, self.sim
        a = a.clamp(-1.0, 1.0)
        S = OL.SAFE
        d_t = a[:, 0] * S * c["delta_max"]
        f_t = a[:, 1] * S * torch.where(a[:, 1] >= 0.0, torch.full_like(a[:, 1], c["Fd_max"]), torch.full_like(a[:, 1], c["Fb_max"]))
        rd = S * c["delta_dot_max"] * OL.DT
        rf = S * c["Fx_dot_max"] * OL.DT
        d = torch.maximum(torch.minimum(d_t, sim.delta_prev + rd), sim.delta_prev - rd)
        f = torch.maximum(torch.minimum(f_t, sim.Fx_prev + rf), sim.Fx_prev - rf)
        d = d.clamp(-c["delta_max"] * S, c["delta_max"] * S)
        f = f.clamp(-c["Fb_max"] * S, c["Fd_max"] * S)
        return d, f

    # ---------------------------------------------------------------- step (one policy step = action_repeat control steps)
    def step(self, a):
        """a [N, 2] in [-1, 1].  Returns obs, reward, term, trunc, last_obs, info dict of tensors.  Default = eager path
        (the reset uses nonzero / any(), i.e. a few host syncs); syncfree / graph = the T4 paths below."""
        if self._graph is not None:
            self._ga.copy_(a.to(self.dt))
            self._graph.replay()
            o, r, te, tr, la, info = self._gout
            return o.clone(), r.clone(), te.clone(), tr.clone(), la.clone(), {k: v.clone() for k, v in info.items()}
        if self.syncfree:
            return self._step_core(a)
        return self._step_eager(a)

    def _step_eager(self, a):
        cfg, sim = self.cfg, self.sim
        a = a.to(self.dt).clamp(-1.0, 1.0)
        rew = torch.zeros(self.N, dtype=torch.float64, device=self.dev)
        prog = torch.zeros_like(rew)
        alive = sim.code == 0
        for _ in range(cfg.action_repeat):
            d, f = self.shield(a)
            g = self.gearbox()
            s_old = sim.s.clone()
            sim.step(d, f, g)
            ok = (sim.code == 0) & alive
            ds = sim.s - s_old
            margin = torch.where(sim.n >= 0.0, sim.wl, sim.wr) - sim.hw - sim.n.abs()
            pen_m = cfg.r_margin * (1.0 - margin / cfg.margin0).clamp(min=0.0) ** 2
            prog = prog + torch.where(ok, ds, torch.zeros_like(ds))
            rew = rew + torch.where(ok, cfg.r_prog * ds - pen_m, torch.zeros_like(rew))
        pen_a = cfg.r_smooth * ((a - self.a_prev) ** 2).sum(-1).double()
        failed = (sim.code != 0) & (sim.code != FINISHED)
        rew = torch.where(failed, torch.full_like(rew, -cfg.r_term), rew - pen_a)
        rew = rew * cfg.r_scale
        self.a_prev = a
        self.steps = self.steps + 1
        term = failed
        trunc = (~term) & ((sim.code == FINISHED) | (self.steps >= self.max_steps))
        last = self.obs()
        code = sim.code.clone()
        done = term | trunc
        di = torch.nonzero(done).squeeze(-1)
        self.reset_idx(di)
        obs = self.obs() if len(di) else last
        info = {"code": code, "done": done, "progress": prog}
        return obs, rew.float(), term, trunc, last, info

    # ---------------------------------------------------------------- T4 options: sync-free step, CUDA graph of the whole step
    ENV_STATE = ("steps", "max_steps", "a_prev", "t_last", "a_hold", "lap_off")

    def _reset_full(self):
        """reset_idx(all cars) without any host sync (masks instead of index subsets).  Same draws in the same order as
        reset_idx, but for all N cars; the caller merges with the done-mask (reset_masked)."""
        cfg, b, n, sim = self.cfg, self.bank, self.N, self.sim
        idx, tid = self._idx_all, self.tid
        L = b.L[tid]
        r = self._u(n)
        use_line = r < cfg.p_line
        use_plan = (~use_line) & (r < cfg.p_line + cfg.p_plan) & self.has_plan[tid]
        s0 = self._u(n) * L
        ks = torch.stack([interp(self.fk, b, tid, s0 + d).abs() for d in np.arange(0.0, 150.0, 10.0)], dim=1).max(dim=1).values
        v_c = (torch.sqrt(cfg.start_a_lat / ks.clamp(min=1e-4)) * self._u(n, 0.6, 1.0)).clamp(10.0, 45.0)
        n0 = self._u(n, -1.0, 1.0)
        dp0 = self._u(n, -0.03, 0.03)
        pi = torch.remainder(torch.floor(s0 / self.pds[tid] + 0.5).long(), self.pN[tid])
        px = self.pX[tid, pi]
        fv = self._u(n, cfg.dv_lo, cfg.dv_hi)
        n_pl = px[:, 0] + self._u(n, -cfg.dn_max, cfg.dn_max)
        dp_pl = px[:, 1] + self._u(n, -cfg.dpsi_max, cfg.dpsi_max)
        v_pl = px[:, 2] * fv
        lim_l = interp(self.fwl, b, tid, s0) - 0.5 * self.c["width"] - 0.5
        lim_r = interp(self.fwr, b, tid, s0) - 0.5 * self.c["width"] - 0.5
        n_pl = torch.maximum(torch.minimum(n_pl, lim_l), -lim_r)
        n0 = torch.where(use_plan, n_pl, n0)
        dp0 = torch.where(use_plan, dp_pl, dp0)
        v0 = torch.where(use_plan, v_pl.clamp(8.0, 85.0), v_c)
        if cfg.dr_inmodel:
            d = self.dcfg
            mu = self._u(n, d["mu0_scale"]["low"], d["mu0_scale"]["high"])
            cda = self._u(n, d["CdA_scale"]["low"], d["CdA_scale"]["high"])
            cla = self._u(n, d["ClA_scale"]["low"], d["ClA_scale"]["high"])
            nst = self._u(n, d["n_start"]["low"], d["n_start"]["high"])
            vm = d["v0_delta"]
            vdel = self._u(n, vm["magnitude_low"], vm["magnitude_high"]) * torch.where(self._u(n) < 0.5, -1.0, 1.0)
        else:
            mu = cda = cla = None
            nst = torch.zeros(n, dtype=torch.float64, device=self.dev)
            vdel = nst
        gear = self.pick_gear(v0)
        sline = torch.zeros(n, dtype=torch.float64, device=self.dev)
        gear0 = torch.full_like(gear, int(round(self.params["gear0"])))
        # a line start has s0 = 0, i.e. grid sample 0 exactly (interpolation weight 0): the same as reset_idx's second place()
        sim.place(idx, torch.where(use_line, sline, s0), torch.where(use_line, nst, n0), torch.where(use_line, sline, dp0),
                  torch.where(use_line, self.params["v0"] + vdel, v0), torch.where(use_line, gear0, gear), mu, cda, cla, line=None)
        dt = self.dt
        sim.vy = torch.where(use_plan, (px[:, 3] * fv).to(dt), sim.vy)
        sim.r = torch.where(use_plan, (px[:, 4] * fv).to(dt), sim.r)
        sim.delta_prev = torch.where(use_plan, px[:, 5].to(dt), sim.delta_prev)
        sim.Fx_prev = torch.where(use_plan, px[:, 6].to(dt), sim.Fx_prev)
        self.max_steps = (self._u(n, cfg.ep_min_s, cfg.ep_max_s) / (NSUB * 1e-3)).long() // cfg.action_repeat
        self.lap_off = (~use_line).long()
        self.steps = torch.zeros_like(self.steps)
        self.a_prev = torch.zeros_like(self.a_prev)
        self.a_hold = torch.zeros_like(self.a_hold)
        self.t_last = torch.full_like(self.t_last, -1e9)

    def _state_refs(self):
        return [(self.sim, n) for n in BatchSim.STATE] + [(self, n) for n in self.ENV_STATE]

    def reset_masked(self, mask):
        refs = self._state_refs()
        old = [getattr(o, n).clone() for o, n in refs]      # clone: place() writes in place
        self._reset_full()
        for (o, n), ov in zip(refs, old):
            nv = getattr(o, n)
            setattr(o, n, torch.where(mask.view(-1, *([1] * (nv.dim() - 1))), nv, ov))

    def _step_core(self, a):
        cfg, sim = self.cfg, self.sim
        a = a.to(self.dt).clamp(-1.0, 1.0)
        rew = torch.zeros(self.N, dtype=torch.float64, device=self.dev)
        prog = torch.zeros_like(rew)
        alive = sim.code == 0
        for _ in range(cfg.action_repeat):
            d, f = self.shield(a)
            g = self.gearbox()
            s_old = sim.s.clone()
            sim.step(d, f, g)
            ok = (sim.code == 0) & alive
            ds = sim.s - s_old
            margin = torch.where(sim.n >= 0.0, sim.wl, sim.wr) - sim.hw - sim.n.abs()
            pen_m = cfg.r_margin * (1.0 - margin / cfg.margin0).clamp(min=0.0) ** 2
            prog = prog + torch.where(ok, ds, torch.zeros_like(ds))
            rew = rew + torch.where(ok, cfg.r_prog * ds - pen_m, torch.zeros_like(rew))
        pen_a = cfg.r_smooth * ((a - self.a_prev) ** 2).sum(-1).double()
        failed = (sim.code != 0) & (sim.code != FINISHED)
        rew = torch.where(failed, torch.full_like(rew, -cfg.r_term), rew - pen_a)
        rew = rew * cfg.r_scale
        self.a_prev = a
        self.steps = self.steps + 1
        term = failed
        trunc = (~term) & ((sim.code == FINISHED) | (self.steps >= self.max_steps))
        last = self.obs()
        code = sim.code.clone()
        done = term | trunc
        self.reset_masked(done)
        obs = self.obs()
        return obs, rew.float(), term, trunc, last, {"code": code, "done": done, "progress": prog}

    def enable_syncfree(self, compile_sim=False, proj32=False, fastrig=False, projrel=False):
        """Pure-function sub-steps (optionally compiled) + masked reset.  No CUDA graph yet."""
        self.sim.proj32 = proj32
        self.sim.fastrig = fastrig
        self.sim.projrel = projrel
        if projrel:
            self.bank.build_rel()
        self.sim.set_functional(compile_sim)
        self.syncfree = True

    def enable_graph(self):
        """Capture the whole policy step (5 x [shield, gearbox, 20 sub-steps], reward, obs, masked reset, obs) in ONE CUDA graph.
        Needs enable_syncfree() first and a sim without its own graph.  Static state tensors are written back at the end of the
        capture, the graph replays from them.  The RNG: the env generator is registered with the graph (torch >= 2.4), else the
        default CUDA generator is used."""
        assert self.dev.type == "cuda" and self.syncfree and self.sim._graph is None
        refs = self._state_refs()
        static = [getattr(o, n) for o, n in refs]
        saved = [t.clone() for t in static]
        self._ga = torch.zeros(self.N, 2, dtype=self.dt, device=self.dev)
        g = torch.cuda.CUDAGraph()
        if hasattr(g, "register_generator_state"):
            g.register_generator_state(self.g)
        else:
            self.g = None
        s = torch.cuda.Stream()
        s.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(s):                       # warm-up (compiles, allocator, cudnn) on a side stream
            for _ in range(2):
                self._step_core(self._ga)
        torch.cuda.current_stream().wait_stream(s)
        torch.cuda.synchronize()
        for (o, n), t, sv in zip(refs, static, saved):
            setattr(o, n, t)
            t.copy_(sv)
        with torch.cuda.graph(g):
            out = self._step_core(self._ga)
            for (o, n), t in zip(refs, static):
                t.copy_(getattr(o, n))
        for (o, n), t in zip(refs, static):
            setattr(o, n, t)
        self._gout = out
        self._graph = g


def _pad(feats, attr, bank, device):
    Nmax = bank.x.shape[1]
    a = np.zeros((len(feats), Nmax))
    for i, f in enumerate(feats):
        v = getattr(f, attr)
        a[i, :len(v)] = v
    return torch.as_tensor(a, dtype=torch.float64, device=device)


def load_plan(path):
    z = np.load(path)
    return {"s": z["s"], "X": z["X"], "ds": float(z["ds"]), "L": float(z["L"])}
