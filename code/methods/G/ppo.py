"""PPO (clipped, GAE) with a separate actor and critic MLP.  torch is used for training only; the exported actor is a
plain numpy file (obs_lib.NumpyMLP), so the scoring controller never imports torch.

Rollouts are always collected with a CPU copy of the actor (batch of n_envs observations per step: a GPU call would be
latency bound), the update runs on `device`; the CPU copy is refreshed after every update.
"""
import copy
from dataclasses import dataclass, asdict

import numpy as np
import torch
import torch.nn as nn


@dataclass
class PPOCfg:
    hidden: int = 256
    n_layers: int = 2
    lr: float = 3e-4
    gamma: float = 0.995
    lam: float = 0.95
    clip: float = 0.2
    epochs: int = 5
    n_minibatch: int = 8
    vf_coef: float = 0.5
    ent_coef: float = 0.0
    max_grad_norm: float = 0.5
    init_log_std: float = -0.7
    target_kl: float = 0.03
    # T4 options (all default off = the original code path)
    amp: bool = False            # fp16 autocast for the actor/critic forward + backward (GradScaler in update_fast)
    fast: bool = False           # no distribution objects (no host syncs from arg validation), device randperm, stats on device
    compile_net: bool = False    # torch.compile the PPO loss

    def to_dict(self):
        return asdict(self)


def mlp(n_in, n_out, hidden, n_layers, out_gain):
    layers, d = [], n_in
    for _ in range(n_layers):
        lin = nn.Linear(d, hidden)
        nn.init.orthogonal_(lin.weight, np.sqrt(2.0))
        nn.init.zeros_(lin.bias)
        layers += [lin, nn.Tanh()]
        d = hidden
    out = nn.Linear(d, n_out)
    nn.init.orthogonal_(out.weight, out_gain)
    nn.init.zeros_(out.bias)
    layers.append(out)
    return nn.Sequential(*layers)


class ActorCritic(nn.Module):
    def __init__(self, obs_dim, act_dim, cfg):
        super().__init__()
        self.actor = mlp(obs_dim, act_dim, cfg.hidden, cfg.n_layers, 0.01)
        self.critic = mlp(obs_dim, 1, cfg.hidden, cfg.n_layers, 1.0)
        self.log_std = nn.Parameter(torch.full((act_dim,), float(cfg.init_log_std)))
        self.amp = bool(getattr(cfg, "amp", False))
        self.fast = bool(getattr(cfg, "fast", False))

    def dist(self, obs):
        return torch.distributions.Normal(self.actor(obs), self.log_std.exp())

    def value(self, obs):
        if self.amp:
            with torch.autocast("cuda", dtype=torch.float16):
                return self.critic(obs).float().squeeze(-1)
        return self.critic(obs).squeeze(-1)

    def act(self, obs):
        """fast rollout step: (u, logp, value), no Distribution object."""
        if self.amp:
            with torch.autocast("cuda", dtype=torch.float16):
                mean, v = self.actor(obs).float(), self.critic(obs).float().squeeze(-1)
        else:
            mean, v = self.actor(obs), self.critic(obs).squeeze(-1)
        u = mean + self.log_std.exp() * torch.randn_like(mean)
        return u, gauss_logp(u, mean, self.log_std), v


HALF_LOG_2PI = 0.9189385332046727


def gauss_logp(u, mean, log_std):
    z = (u - mean) * torch.exp(-log_std)
    return (-0.5 * z * z - log_std - HALF_LOG_2PI).sum(-1)


def export_npz(ac, path, meta=None):
    """Actor -> numpy file read by obs_lib.NumpyMLP (tanh hidden layers, linear output)."""
    lin = [m for m in ac.actor if isinstance(m, nn.Linear)]
    d = {"n_layers": np.array(len(lin))}
    for i, m in enumerate(lin):
        d[f"W{i}"] = m.weight.detach().cpu().numpy().astype(np.float64)
        d[f"b{i}"] = m.bias.detach().cpu().numpy().astype(np.float64)
    for k, v in (meta or {}).items():
        d[f"meta_{k}"] = np.asarray(v)
    np.savez(path, **d)


def compute_gae(rew, val, done, next_val, gamma, lam):
    """rew, val, done: [T, N]; next_val [N] = V(obs after the last step).  `done` cuts the bootstrap (terminal or
    truncated; for truncation the caller already added gamma * V(last obs) to `rew`)."""
    T = rew.shape[0]
    adv = np.zeros_like(rew)
    last = np.zeros(rew.shape[1])
    for t in range(T - 1, -1, -1):
        nv = next_val if t == T - 1 else val[t + 1]
        nd = 1.0 - done[t]
        delta = rew[t] + gamma * nv * nd - val[t]
        last = delta + gamma * lam * nd * last
        adv[t] = last
    return adv, adv + val


def collect(venv, ac_cpu, T, cfg, gen):
    """Roll the vector env for T steps with the stochastic policy.  Returns a dict of arrays + episode statistics."""
    N, D = venv.obs.shape
    obs_b = np.zeros((T, N, D), np.float32)
    u_b = np.zeros((T, N, 2), np.float32)
    lp_b = np.zeros((T, N), np.float32)
    val_b = np.zeros((T, N), np.float32)
    rew_b = np.zeros((T, N))
    done_b = np.zeros((T, N))
    eps = []
    prog = 0.0
    with torch.no_grad():
        for t in range(T):
            o = torch.as_tensor(venv.obs)
            d = ac_cpu.dist(o)
            u = d.sample()
            lp = d.log_prob(u).sum(-1)
            v = ac_cpu.value(o)
            obs_b[t], u_b[t], lp_b[t], val_b[t] = venv.obs, u.numpy(), lp.numpy(), v.numpy()
            o2, r, term, trunc, last, infos = venv.step(np.clip(u.numpy(), -1.0, 1.0))
            if trunc.any():                                  # truncated, not failed: bootstrap with V(last obs)
                lv = ac_cpu.value(torch.as_tensor(last)).numpy()
                r = r + np.where(trunc, cfg.gamma * lv, 0.0)
            rew_b[t] = r
            done_b[t] = (term | trunc).astype(np.float64)
            for inf in infos:
                prog += inf.get("ds", 0.0)
                if "episode" in inf:
                    eps.append(inf["episode"])
        next_val = ac_cpu.value(torch.as_tensor(venv.obs)).numpy()
    adv, ret = compute_gae(rew_b, val_b, done_b, next_val, cfg.gamma, cfg.lam)
    return {"obs": obs_b, "u": u_b, "logp": lp_b, "adv": adv.astype(np.float32), "ret": ret.astype(np.float32),
            "rew": rew_b, "episodes": eps, "n_steps": T * N, "progress": prog}


def update(ac, opt, batch, cfg, device, gen, train_actor=True):
    """One PPO update on `batch`.  Raises FloatingPointError on a non-finite loss (the smoke test relies on it)."""
    if getattr(cfg, "fast", False):
        return update_fast(ac, opt, batch, cfg, device, gen, train_actor)
    B = batch["obs"].shape[0] * batch["obs"].shape[1]
    f = lambda k, shape=None: torch.as_tensor(batch[k].reshape(B, *batch[k].shape[2:]), device=device)
    obs, u, lp_old, adv, ret = f("obs"), f("u"), f("logp"), f("adv"), f("ret")
    stats = {"pg": 0.0, "vf": 0.0, "ent": 0.0, "kl": 0.0, "clipfrac": 0.0}
    n_mb = 0
    mb = B // cfg.n_minibatch
    stop = False
    for ep in range(cfg.epochs):
        perm = torch.randperm(B, generator=gen).to(device)
        for k in range(cfg.n_minibatch):
            idx = perm[k * mb:(k + 1) * mb]
            a = adv[idx]
            a = (a - a.mean()) / (a.std() + 1e-8)
            d = ac.dist(obs[idx])
            lp = d.log_prob(u[idx]).sum(-1)
            ratio = (lp - lp_old[idx]).exp()
            pg = -torch.min(ratio * a, ratio.clamp(1 - cfg.clip, 1 + cfg.clip) * a).mean()
            vf = 0.5 * (ac.value(obs[idx]) - ret[idx]).pow(2).mean()
            ent = d.entropy().sum(-1).mean()
            loss = (pg - cfg.ent_coef * ent if train_actor else 0.0 * pg) + cfg.vf_coef * vf
            if not torch.isfinite(loss):
                raise FloatingPointError(f"non-finite loss: pg={pg.item()} vf={vf.item()} ent={ent.item()}")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(list(ac.actor.parameters()) + [ac.log_std], cfg.max_grad_norm)
            nn.utils.clip_grad_norm_(ac.critic.parameters(), cfg.max_grad_norm)     # separate: a large critic gradient must not shrink the actor step
            opt.step()
            with torch.no_grad():
                kl = (lp_old[idx] - lp).mean().item()
                stats["pg"] += pg.item()
                stats["vf"] += vf.item()
                stats["ent"] += ent.item()
                stats["kl"] += kl
                stats["clipfrac"] += ((ratio - 1).abs() > cfg.clip).float().mean().item()
            n_mb += 1
        if stats["kl"] / n_mb > cfg.target_kl:
            break
    return {k: v / n_mb for k, v in stats.items()}


def sync_cpu_copy(ac, ac_cpu):
    if ac_cpu is not ac:
        ac_cpu.load_state_dict({k: v.detach().cpu() for k, v in ac.state_dict().items()})


# ---------------------------------------------------------------- GPU-resident rollout (TorchEnv): no host copies per step
def compute_gae_t(rew, val, done, next_val, gamma, lam):
    T = rew.shape[0]
    adv = torch.zeros_like(rew)
    last = torch.zeros_like(next_val)
    for t in range(T - 1, -1, -1):
        nv = next_val if t == T - 1 else val[t + 1]
        nd = 1.0 - done[t]
        delta = rew[t] + gamma * nv * nd - val[t]
        last = delta + gamma * lam * nd * last
        adv[t] = last
    return adv, adv + val


@torch.no_grad()
def collect_t(env, ac, T, cfg, obs=None, bufs=None):
    """Roll the TorchEnv for T policy steps (10 Hz) with the stochastic policy; everything stays on env.dev.
    `obs` = current observation (pass the one returned last time to continue a rollout).  Returns (batch, next_obs)."""
    dev, N = env.dev, env.N
    obs = env.obs() if obs is None else obs
    D = obs.shape[1]
    if bufs is not None:                                       # preallocated rollout storage (RolloutBufs), reused every iteration
        obs_b, u_b, lp_b, val_b, rew_b, done_b = bufs.get(T, N, D)
    else:
        obs_b = torch.zeros(T, N, D, device=dev)
        u_b = torch.zeros(T, N, 2, device=dev)
        lp_b = torch.zeros(T, N, device=dev)
        val_b = torch.zeros(T, N, device=dev)
        rew_b = torch.zeros(T, N, device=dev)
        done_b = torch.zeros(T, N, device=dev)
    fast = getattr(ac, "fast", False)
    n_term = torch.zeros((), device=dev)
    n_done = torch.zeros((), device=dev)
    prog = torch.zeros((), device=dev, dtype=torch.float64)
    for t in range(T):
        if fast:
            u, lp, v = ac.act(obs)
            obs_b[t], u_b[t], lp_b[t], val_b[t] = obs, u, lp, v
        else:
            d = ac.dist(obs)
            u = d.sample()
            obs_b[t], u_b[t], lp_b[t], val_b[t] = obs, u, d.log_prob(u).sum(-1), ac.value(obs)
        obs, r, term, trunc, last, info = env.step(u.clamp(-1.0, 1.0))
        lv = ac.value(last)                                        # bootstrap through truncation (device-side, no sync)
        r = r + torch.where(trunc, cfg.gamma * lv, torch.zeros_like(lv))
        rew_b[t] = r
        done_b[t] = (term | trunc).float()
        n_term += term.sum()
        n_done += (term | trunc).sum()
        prog += info["progress"].sum()
    next_val = ac.value(obs)
    adv, ret = compute_gae_t(rew_b, val_b, done_b, next_val, cfg.gamma, cfg.lam)
    return {"obs": obs_b, "u": u_b, "logp": lp_b, "adv": adv, "ret": ret, "rew": rew_b, "n_steps": T * N,
            "n_term": n_term, "n_done": n_done, "progress": prog}, obs


class RolloutBufs:
    """Rollout tensors allocated once and reused by every collect_t call (no per-iteration allocation)."""

    def __init__(self, device):
        self.dev, self.key, self.t = device, None, None

    def get(self, T, N, D):
        if self.key != (T, N, D):
            d = self.dev
            self.t = (torch.zeros(T, N, D, device=d), torch.zeros(T, N, 2, device=d), torch.zeros(T, N, device=d),
                      torch.zeros(T, N, device=d), torch.zeros(T, N, device=d), torch.zeros(T, N, device=d))
            self.key = (T, N, D)
        return self.t


# ---------------------------------------------------------------- fast PPO update (T4 options: fp16 autocast + GradScaler, no per-minibatch host syncs)
_DEVGEN, _SCALER, _LOSS = {}, {}, {}


def _ppo_loss(ac, obs, u, lp_old, a, ret, clip, vf_coef, ent_coef, train_actor):
    mean = ac.actor(obs).float()
    lp = gauss_logp(u, mean, ac.log_std)
    ratio = (lp - lp_old).exp()
    a = (a - a.mean()) / (a.std() + 1e-8)
    pg = -torch.min(ratio * a, ratio.clamp(1 - clip, 1 + clip) * a).mean()
    vf = 0.5 * (ac.critic(obs).float().squeeze(-1) - ret).pow(2).mean()
    ent = (ac.log_std + 0.5 + HALF_LOG_2PI).sum()
    loss = (pg - ent_coef * ent if train_actor else 0.0 * pg) + vf_coef * vf
    kl = (lp_old - lp).detach().mean()
    cf = ((ratio.detach() - 1).abs() > clip).float().mean()
    return loss, torch.stack([pg.detach(), vf.detach(), ent.detach(), kl, cf])


def update_fast(ac, opt, batch, cfg, device, gen, train_actor=True):
    """Same algorithm as `update` (clipped PPO, per-minibatch advantage normalisation, separate actor / critic clipping, KL early
    stop per epoch).  Differences: closed-form Gaussian (no Distribution), randperm on the device, statistics accumulated on the
    device (one sync per epoch for the KL stop, one at the end), optional fp16 autocast + GradScaler (loss scaling; a skipped
    inf-step is normal), optional torch.compile of the loss."""
    B = batch["obs"].shape[0] * batch["obs"].shape[1]
    f = lambda k: batch[k].reshape(B, *batch[k].shape[2:])
    obs, u, lp_old, adv, ret = f("obs"), f("u"), f("logp"), f("adv"), f("ret")
    key = str(device)
    if key not in _DEVGEN:
        _DEVGEN[key] = torch.Generator(device=device).manual_seed(int(gen.initial_seed()))
    gd = _DEVGEN[key]
    amp = bool(ac.amp)
    if amp and key not in _SCALER:
        _SCALER[key] = torch.amp.GradScaler("cuda")
    scaler = _SCALER.get(key) if amp else None
    lossfn = _ppo_loss
    if cfg.compile_net:
        if "fn" not in _LOSS:
            _LOSS["fn"] = torch.compile(_ppo_loss, dynamic=False)
        lossfn = _LOSS["fn"]
    stats = torch.zeros(5, device=device)
    n_mb = 0
    mb = B // cfg.n_minibatch
    for ep in range(cfg.epochs):
        perm = torch.randperm(B, device=device, generator=gd)
        for k in range(cfg.n_minibatch):
            idx = perm[k * mb:(k + 1) * mb]
            with torch.autocast("cuda", dtype=torch.float16, enabled=amp):
                loss, st = lossfn(ac, obs[idx], u[idx], lp_old[idx], adv[idx], ret[idx], cfg.clip, cfg.vf_coef, cfg.ent_coef, train_actor)
            opt.zero_grad(set_to_none=True)
            if scaler is not None:
                scaler.scale(loss).backward()
                scaler.unscale_(opt)
            else:
                loss.backward()
            nn.utils.clip_grad_norm_(list(ac.actor.parameters()) + [ac.log_std], cfg.max_grad_norm)
            nn.utils.clip_grad_norm_(ac.critic.parameters(), cfg.max_grad_norm)
            if scaler is not None:
                scaler.step(opt)
                scaler.update()
            else:
                opt.step()
            stats += st
            n_mb += 1
        if float(stats[3]) / n_mb > cfg.target_kl:
            break
    v = (stats / n_mb).tolist()
    out = dict(zip(("pg", "vf", "ent", "kl", "clipfrac"), v))
    if not all(np.isfinite(x) for x in v):
        raise FloatingPointError(f"non-finite PPO statistics: {out}")
    return out
