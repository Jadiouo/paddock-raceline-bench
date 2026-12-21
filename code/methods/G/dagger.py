"""Teacher -> student imitation: behaviour cloning (BC) and DAgger on the numpy ruler simulator, CPU-parallel by fork+os.pipe.

Student  = the tanh actor MLP (local observation only).   Teacher = teacher.Teacher (LQR tracker of the OCP plan) which sees
the same state and labels what it would command.  Round 0 (BC): the TEACHER drives (with DART-style action noise so the data
covers recoverable deviations); the label is always the clean teacher action.  Round k >= 1 (DAgger): the STUDENT drives (mixed
with the teacher with probability beta_k), the teacher labels the states the student reaches, data are aggregated, the student
is retrained.  Validation tracks are never used here (model selection happens in train.py); test tracks cannot be named
(train.check_tracks).
"""
import copy
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import obs_lib as OL
from env import GenEnv, EnvCfg
from teach import Teacher, load_plan, to_action


# ---------------------------------------------------------------- tiny fork pool (no sockets, no /dev/shm)
def pmap(fn, jobs, n_workers):
    """[fn(job) for job in jobs] computed in up to n_workers forked processes (results pickled through os.pipe)."""
    n_workers = max(1, min(n_workers, len(jobs)))
    chunks = [jobs[i::n_workers] for i in range(n_workers)]
    procs = []
    for ch in chunks:
        r, w = os.pipe()
        pid = os.fork()
        if pid == 0:
            code = 0
            try:
                os.close(r)
                res = [fn(j) for j in ch]
                with os.fdopen(w, "wb") as f:
                    pickle.dump(res, f, protocol=4)
            except BaseException:
                import traceback
                traceback.print_exc()
                code = 1
            os._exit(code)
        os.close(w)
        procs.append((pid, r))
    out = [None] * len(chunks)
    for i, (pid, r) in enumerate(procs):
        with os.fdopen(r, "rb") as f:
            try:
                out[i] = pickle.load(f)
            except EOFError:
                out[i] = None
        _, st = os.waitpid(pid, 0)
        if out[i] is None or st != 0:
            raise RuntimeError(f"pool worker {i} failed (status {st})")
    res = [None] * len(jobs)
    for i, ch in enumerate(out):
        for j, r in enumerate(ch):
            res[i + j * n_workers] = r
    return res


# ---------------------------------------------------------------- teacher label at a 10 Hz decision point
def clone_sim(sim):
    """Independent copy of a Simulator state (arrays copied; track / params shared read-only)."""
    c = sim.__class__.__new__(sim.__class__)
    c.__dict__.update(sim.__dict__)
    c.S, c.I, c.tcx = sim.S.copy(), sim.I.copy(), sim.tcx.copy()
    c._buf, c._rec = np.zeros_like(sim._buf), np.zeros_like(sim._rec)
    c.log = []
    c.record = False
    return c


def shadow_label(env, teacher, rep):
    """What the teacher commands `rep` control steps from now, when it drives from the CURRENT state (a copy of the
    simulator is advanced with the teacher's own commands; gear by the same rule-based gearbox the student uses).  The
    student holds its target for `rep` steps, so this is the target that makes the held command reach the teacher's."""
    sim = clone_sim(env.sim)
    gb = copy.deepcopy(env.gearbox)
    saved = teacher.pol.t_last_shift
    off = env.lap_off
    d = F = None
    for j in range(rep):
        o = dict(sim.obs())
        o["lap"] = o["lap"] + off
        d, F, _g = teacher.act(o)
        if sim.finished:
            break
        sim.step(d, F, int(gb(o)))
    teacher.pol.t_last_shift = saved
    return to_action(d, F, env.c)


# ---------------------------------------------------------------- one rollout job
_CACHE = {}


LAUNCH_RAMP_M = 0.0     # R-G2 option: >0 ramps the teacher's launch-lap lateral reference over this many metres (0 = R-G behaviour)


def _get(track, plan_dir):
    key = (track, plan_dir) if not LAUNCH_RAMP_M else (track, plan_dir, LAUNCH_RAMP_M)
    if key not in _CACHE:
        _CACHE[key] = (load_plan(track, plan_dir), Teacher(track, plan_dir, launch_ramp_m=LAUNCH_RAMP_M))
    return _CACHE[key]


def _rss_mb():
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmRSS"):
                    return int(ln.split()[1]) / 1024.0
    except OSError:
        pass
    return -1.0


SLOW_W = 1.0            # E2 option: loss weight of samples in/near slow corners (R < 50 m, +-60 m); 1.0 = unchanged behaviour
LAST_WEIGHTS = None      # E2: per-sample weights of the last collect() (None when SLOW_W == 1)


def slow_zone_mask(tr, margin_m=60.0, r_slow=50.0, gap_m=30.0):
    """bool array over the track grid: inside a slow corner (|kappa| > 1/400 segments, gaps < gap_m merged, peak R < r_slow) or within margin_m of it (circular)."""
    k = np.abs(tr.kappa_clean if getattr(tr, "kappa_clean", None) is not None else tr.kappa)
    ds, N = tr.ds, len(k)
    idx = np.where(k > 1 / 400.)[0]
    gap = int(round(gap_m / ds)); seg = []
    for i in idx:
        if seg and i - seg[-1][1] <= gap:
            seg[-1][1] = i
        else:
            seg.append([i, i])
    m = np.zeros(N, bool); mg = int(round(margin_m / ds))
    for a, b in seg:
        if 1.0 / k[a:b + 1].max() < r_slow:
            for i in range(a - mg, b + mg + 1):
                m[i % N] = True
    return m


LAST_WORKERS = []        # per-worker facts of the last collect() (ramp seen by the worker, RSS), logged by train.py


def rollout_job(job):
    """job: dict(track, n_episodes, seed, beta, noise, student (list of (W,b) | None), ep_min_s, ep_max_s, repeat,
    line_s, cfg (dict EnvCfg overrides), plan_dir).  Returns dict(X, Y, stats)."""
    global LAUNCH_RAMP_M
    track, plan_dir = job["track"], job.get("plan_dir")
    if job.get("launch_ramp_m") is not None:         # R-G2: passed in the job itself, so a worker never depends on inherited module state
        LAUNCH_RAMP_M = float(job["launch_ramp_m"])
    plan, teacher = _get(track, plan_dir)
    cfg = EnvCfg(**{"ep_steps": 10 ** 9, "p_line": 0.2, "p_plan": 0.6, **job.get("cfg", {})})
    env = GenEnv(track, seed=job["seed"], cfg=cfg, plan=plan)
    rng = np.random.default_rng(job["seed"] + 17)
    st = job.get("student")
    net = None
    if st is not None:
        net = OL.NumpyMLP.from_arrays(st)
    beta, noise, rep = job["beta"], job["noise"], job["repeat"]
    X, Y = [], []
    Wt = []
    zone = slow_zone_mask(env.track) if job.get("slow_w", 1.0) != 1.0 else None
    n_ep = n_term = n_steps = 0
    prog = 0.0
    t_drive = 0.0
    L = env.track.length
    for _ in range(job["n_episodes"]):
        obs = env.reset()
        teacher.reset()
        line = env.lap_off == 0
        max_pol = int((job["line_s"] if line else rng.uniform(job["ep_min_s"], job["ep_max_s"])) / (0.02 * rep))
        term = False
        for k in range(max_pol):
            a_t = shadow_label(env, teacher, rep)
            X.append(obs)
            Y.append(a_t.astype(np.float32))
            if zone is not None:
                Wt.append(job["slow_w"] if zone[int(env.sim.obs()["s"] / env.track.ds) % len(zone)] else 1.0)
            a = a_t if (net is None or rng.random() < beta) else net(obs)
            if noise > 0:
                a = np.clip(a + noise * rng.normal(size=2), -1.0, 1.0)
            for _r in range(rep):
                obs, r, term, trunc, info = env.step(a)
                prog += info.get("ds", 0.0)
                n_steps += 1
                if term or trunc:
                    break
            if term or trunc:
                break
            if line and env.sim.obs()["lap"] >= 1 and env.sim.obs()["s"] > 0.1 * L:
                break
        n_ep += 1
        n_term += int(term)
    return {"X": np.array(X, dtype=np.float32), "Y": np.array(Y, dtype=np.float32), "W": np.array(Wt, dtype=np.float32) if zone is not None else None,
            "stats": {"track": track, "episodes": n_ep, "terminated": n_term, "ctrl_steps": n_steps, "progress_m": prog},
            "worker": {"pid": os.getpid(), "module_ramp": LAUNCH_RAMP_M, "teacher_ramp": teacher.launch_ramp_m,
                       "x0_n_at_s0": float(teacher.pol.X0[0, 0]), "rss_mb": _rss_mb()}}


def collect(tracks, n_episodes, seed0, beta, noise, student_arrays, workers, plan_dir=None, ep_min_s=4.0, ep_max_s=30.0,
            repeat=5, line_s=140.0, cfg=None, jobs_per_track=None):
    """Roll `n_episodes` per track (split in jobs so that the pool stays busy).  Returns X, Y, per-track stats.
    R-G2: `n_episodes` may also be a dict {track: episodes} (per-track counts; tracks with 0 are skipped)."""
    jpt = jobs_per_track or max(1, int(np.ceil(workers * 2 / max(1, len(tracks)))))
    jobs = []
    for ti, t in enumerate(tracks):
        n_t = n_episodes.get(t, 0) if isinstance(n_episodes, dict) else n_episodes
        for j in range(jpt):
            n = n_t // jpt + (1 if j < n_t % jpt else 0)
            if n:
                jobs.append(dict(track=t, n_episodes=n, seed=seed0 + 1000 * ti + j, beta=beta, noise=noise,
                                 student=student_arrays, ep_min_s=ep_min_s, ep_max_s=ep_max_s, repeat=repeat,
                                 line_s=line_s, cfg=cfg or {}, plan_dir=plan_dir, launch_ramp_m=LAUNCH_RAMP_M, slow_w=SLOW_W))
    t0 = time.time()
    res = pmap(rollout_job, jobs, workers)
    LAST_WORKERS[:] = [r["worker"] for r in res]
    X = np.concatenate([r["X"] for r in res]) if res else np.zeros((0, OL.OBS_DIM), np.float32)
    Y = np.concatenate([r["Y"] for r in res]) if res else np.zeros((0, 2), np.float32)
    global LAST_WEIGHTS
    LAST_WEIGHTS = np.concatenate([r["W"] for r in res]) if (res and SLOW_W != 1.0) else None
    stats = {}
    for r in res:
        s = stats.setdefault(r["stats"]["track"], {"episodes": 0, "terminated": 0, "ctrl_steps": 0, "progress_m": 0.0})
        for k in s:
            s[k] += r["stats"][k]
    return X, Y, stats, time.time() - t0


# ---------------------------------------------------------------- supervised fit (BC / DAgger retraining)
def fit(actor, X, Y, epochs, lr=1e-3, batch=2048, device="cpu", seed=0, wd=0.0, mirror=False, weights=None):
    """MSE regression of the actor mean onto the teacher action.  Returns the list of epoch losses."""
    g = torch.Generator().manual_seed(seed)
    if mirror:                                   # left-right mirror augmentation (obs_lib.mirror_obs / mirror_act): twice the data, symmetric student
        X, Y = np.concatenate([X, OL.mirror_obs(X)]), np.concatenate([Y, OL.mirror_act(Y)])
    Xt = torch.as_tensor(X, device=device)
    Yt = torch.as_tensor(Y, device=device)
    Wt_ = None
    if weights is not None:                      # E2: per-sample loss weight (not normalised)
        w_ = np.concatenate([weights, weights]) if mirror else weights
        Wt_ = torch.as_tensor(w_, device=device)
    opt = torch.optim.Adam(actor.parameters(), lr=lr, weight_decay=wd)
    n = Xt.shape[0]
    hist = []
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs))
    for ep in range(epochs):
        perm = torch.randperm(n, generator=g).to(device)
        tot = 0.0
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            if Wt_ is None:
                loss = torch.nn.functional.mse_loss(actor(Xt[idx]), Yt[idx])
            else:
                loss = (Wt_[idx] * ((actor(Xt[idx]) - Yt[idx]) ** 2).mean(1)).mean()
            if not torch.isfinite(loss):
                raise FloatingPointError("non-finite BC loss")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            tot += loss.item() * len(idx)
        sched.step()
        hist.append(tot / n)
    return hist
