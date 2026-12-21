"""Rollout jobs of arm B and arm C: the network is queried at every control step during the DAgger rounds.

Drop-in replacements for `methods/G/dagger.py: rollout_job` (same job dictionary, same return value).  The original job queries the network
once per block of `repeat` = 5 control steps (100 ms), holds its output for the block, and labels the block's first observation with the
teacher's command `repeat` steps later (`shadow_label(env, teacher, repeat)`).  Block = `repeat` control steps.  In both new jobs, at the start
of a block, in this order and with the random generator of the original job (`default_rng(seed + 17)`): the label of the block start is computed
(arm C), who drives is drawn (the teacher with probability beta, otherwise the network; no draw when there is no network), and the noise vector
is drawn (0 if noise is 0).  Environment, start distribution, teacher, episode length draw and statistics are those of `methods/G`.

Teacher block (both arms): as in the original job.  The target `shadow_label(env, teacher, repeat)` computed at the block start, plus the block's
noise vector, clipped to [-1, 1], held for the whole block.  The state distribution of a teacher-only run is therefore the original one.

Arm C (only the way the network drives changes; the labels are the original labels):
  - network block: the network is queried at every control step; the block's noise vector is added at every control step (the network output
    is an absolute target, so a repeated offset does not accumulate);
  - a sample is recorded at the first control step of every block (phase 0): the observation and the original label `shadow_label(.., repeat)`;
  - the early end of a start-line episode (second lap entered and 10 percent of the track passed) is checked after every block, as originally.
  The behaviour-cloning data (no network) are therefore identical to the original job's.

Arm B (query rate and label both change):
  - network block: the network is queried at every control step; the block's noise vector is added at the first control step of the block only
    ("kick"; `NET_NOISE = "step"` adds it at every step instead);
  - a sample is recorded when (k + phase) % repeat == 0 (k = control step from the episode start, one phase in {0..repeat-1} per episode from a
    separate generator, so that the main random stream is the original one): the observation and the teacher's command at that very step,
    `shadow_label(env, teacher, 1)`, whichever block it falls in;
  - the early end of a start-line episode is checked after every control step.

The episode length limit is `max_pol * repeat` control steps in both arms (the original limit in seconds).  Slow-corner loss weights are not
supported.  `TEACHER_BLOCK` ("held5" for the plan; "step" / "kick" only for the diagnostic `diag_teacher_noise.py`) selects other ways of
executing the teacher's block in arm B: the teacher's current command recomputed at every control step, with the noise added at every step
("step") or at the first step of the block ("kick").
"""
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G"))

import dagger as DG
import obs_lib as OL
from env import GenEnv, EnvCfg

NET_NOISE = "kick"          # arm B, network blocks: "kick" (plan) or "step"; set by train_consistent.py before the workers are forked
TEACHER_BLOCK = "held5"     # arm B, teacher blocks: "held5" (plan); "step" / "kick" only for the diagnostic


def _rollout(job, arm):
    track, plan_dir = job["track"], job.get("plan_dir")
    if job.get("launch_ramp_m") is not None:
        DG.LAUNCH_RAMP_M = float(job["launch_ramp_m"])      # the module that owns _get() reads this global
    if job.get("slow_w", 1.0) != 1.0:
        raise RuntimeError("slow_w is not supported by the stepwise rollout")
    plan, teacher = DG._get(track, plan_dir)
    cfg = EnvCfg(**{"ep_steps": 10 ** 9, "p_line": 0.2, "p_plan": 0.6, **job.get("cfg", {})})
    env = GenEnv(track, seed=job["seed"], cfg=cfg, plan=plan)
    rng = np.random.default_rng(job["seed"] + 17)
    prng = np.random.default_rng(job["seed"] + 4_000_037)      # arm B: episode phase (kept apart from the original random stream)
    st = job.get("student")
    net = OL.NumpyMLP.from_arrays(st) if st is not None else None
    beta, noise, rep = job["beta"], job["noise"], job["repeat"]
    X, Y = [], []
    n_ep = n_term = n_steps = 0
    prog = 0.0
    L = env.track.length
    for _ in range(job["n_episodes"]):
        obs = env.reset()
        teacher.reset()
        line = env.lap_off == 0
        max_pol = int((job["line_s"] if line else rng.uniform(job["ep_min_s"], job["ep_max_s"])) / (0.02 * rep))
        phase = int(prng.integers(0, rep)) if arm == "B" else 0
        term = False
        use_teacher, tgt, nz = True, None, np.zeros(2)
        for k in range(max_pol * rep):
            if k % rep == 0:                                  # block start
                tgt = DG.shadow_label(env, teacher, rep) if (arm == "C" or net is None) else None
                use_teacher = net is None or rng.random() < beta
                if tgt is None and use_teacher:
                    tgt = DG.shadow_label(env, teacher, rep)
                nz = noise * rng.normal(size=2) if noise > 0 else np.zeros(2)
            # ---- the action of this control step
            if use_teacher and (arm == "C" or TEACHER_BLOCK == "held5"):
                a_base, add = tgt, noise > 0
            elif use_teacher:                                 # diagnostic variants of arm B
                a_base, add = DG.shadow_label(env, teacher, 1), noise > 0 and (TEACHER_BLOCK == "step" or k % rep == 0)
            else:
                a_base = net(obs)
                add = noise > 0 and (arm == "C" or NET_NOISE == "step" or k % rep == 0)
            # ---- the sample
            if arm == "C":
                if k % rep == 0:
                    X.append(obs)
                    Y.append((tgt if tgt is not None else DG.shadow_label(env, teacher, rep)).astype(np.float32))
            elif (k + phase) % rep == 0:
                X.append(obs)
                Y.append(DG.shadow_label(env, teacher, 1).astype(np.float32))
            a = np.clip(a_base + nz, -1.0, 1.0) if add else a_base
            obs, r, term, trunc, info = env.step(a)
            prog += info.get("ds", 0.0)
            n_steps += 1
            if term or trunc:
                break
            if line and (arm == "B" or (k + 1) % rep == 0) and env.sim.obs()["lap"] >= 1 and env.sim.obs()["s"] > 0.1 * L:
                break
        n_ep += 1
        n_term += int(term)
    return {"X": np.array(X, dtype=np.float32), "Y": np.array(Y, dtype=np.float32), "W": None,
            "stats": {"track": track, "episodes": n_ep, "terminated": n_term, "ctrl_steps": n_steps, "progress_m": prog},
            "worker": {"pid": os.getpid(), "module_ramp": DG.LAUNCH_RAMP_M, "teacher_ramp": teacher.launch_ramp_m,
                       "x0_n_at_s0": float(teacher.pol.X0[0, 0]), "rss_mb": DG._rss_mb()}}


def rollout_job_B(job):
    return _rollout(job, "B")


def rollout_job_C(job):
    return _rollout(job, "C")
