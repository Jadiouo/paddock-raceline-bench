"""Teacher recovery benchmark (R-G phase B).  The teacher drives through the shield at 10 Hz (action repeat 5) from START
STATES THAT ARE PERTURBED THE WAY THE TRAINING ENV PERTURBS THEM, and we count terminations (the ruler marks the run invalid).

Three start categories, as in env.py / tenv.py defaults used for imitation data:
  plan   : on the OCP trajectory, perturbed (lateral +-dn_max m, heading +-dpsi_max rad, speed x U(dv_lo, dv_hi))   p = 0.6
  random : centre line +- n0_max, random heading, conservative speed (no plan information)                          p = 0.2
  line   : the real start line (v0, gear 0, out-lap), as in scoring                                                  p = 0.2
Episode length U(4, 30) s (line: until lap 1 is over or 140 s).  In-model disturbance on (K = 10 distribution).

    python methods/G/teacher_eval.py --tracks sakhir oschersleben --episodes 48 --mode E0      # baseline
    python methods/G/teacher_eval.py ... --mode RB                                               # recoverable teacher (conservative plan + boost)
Results: JSON with per-category termination counts.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import obs_lib as OL
import dagger as DG
from env import GenEnv, EnvCfg


def run_category(track, plan_dir, cat, n_eps, seed, mode, noise, rep=5, dist=True, pert=1.0):
    plan, teacher = DG._get(track, plan_dir)
    if hasattr(teacher, "set_mode"):
        teacher.set_mode(mode.split(':')[0], json.loads(mode.split(':', 1)[1]) if ':' in mode else None)
    probs = {"plan": (0.0, 1.0), "random": (0.0, 0.0), "line": (1.0, 0.0)}[cat]
    cfg = EnvCfg(ep_steps=10 ** 9, p_line=probs[0], p_plan=probs[1], dr_inmodel=dist, dn_max=1.0 * pert, dpsi_max=0.04 * pert,
                 dv_lo=1.0 - 0.15 * pert, dv_hi=1.0 + 0.03 * pert)
    env = GenEnv(track, seed=seed, cfg=cfg, plan=plan)
    rng = np.random.default_rng(seed + 17)
    L = env.track.length
    out = []
    for e in range(n_eps):
        obs = env.reset()
        teacher.reset()
        line = env.lap_off == 0
        T = 140.0 if line else rng.uniform(4.0, 30.0)
        term = False
        reason = None
        for k in range(int(T / (0.02 * rep))):
            a = DG.shadow_label(env, teacher, rep)
            if noise > 0:
                a = np.clip(a + noise * rng.normal(size=2), -1.0, 1.0)
            for _r in range(rep):
                obs, r, term, trunc, info = env.step(a)
                if term or trunc:
                    break
            if term:
                reason = info.get("reason")
                break
            if trunc:
                break
            if line and env.sim.obs()["lap"] >= 1 and env.sim.obs()["s"] > 0.1 * L:
                break
        out.append((int(term), reason, float(env.sim.S[0]) if False else None))
    return out


def job(j):
    return j, run_category(j["track"], j["plan_dir"], j["cat"], j["n"], j["seed"], j["mode"], j["noise"], j["rep"], j["dist"], j["pert"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracks", nargs="+", required=True)
    ap.add_argument("--episodes", type=int, default=48, help="per track and category")
    ap.add_argument("--mode", default="E0")
    ap.add_argument("--noise", type=float, default=0.03)
    ap.add_argument("--plan-dir", default=None)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--rep", type=int, default=5)
    ap.add_argument("--no-dist", action="store_true")
    ap.add_argument("--pert", type=float, default=1.0)
    ap.add_argument("--cats", nargs="+", default=["plan", "random", "line"])
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--launch-ramp-m", type=float, default=0.0, help="R-G2: ramp the launch-lap lateral reference (0 = R-G)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    DG.LAUNCH_RAMP_M = a.launch_ramp_m
    jobs = [dict(track=t, plan_dir=a.plan_dir, cat=c, n=a.episodes, seed=a.seed + 7 * i + 100 * k, mode=a.mode, noise=a.noise, rep=a.rep, dist=not a.no_dist, pert=a.pert)
            for i, t in enumerate(a.tracks) for k, c in enumerate(a.cats)]
    t0 = time.time()
    res = DG.pmap(job, jobs, a.workers)
    summ = {}
    for j, r in res:
        s = summ.setdefault(j["cat"], {"episodes": 0, "terminated": 0, "per_track": {}, "reasons": {}})
        n_t = sum(x[0] for x in r)
        s["episodes"] += len(r); s["terminated"] += n_t
        s["per_track"][j["track"]] = f"{n_t}/{len(r)}"
        for x in r:
            if x[0]:
                s["reasons"][str(x[1])] = s["reasons"].get(str(x[1]), 0) + 1
    tot_e = sum(s["episodes"] for s in summ.values()); tot_t = sum(s["terminated"] for s in summ.values())
    # mixture as the imitation data are drawn: 0.6 plan / 0.2 random / 0.2 line
    wmix = {"plan": 0.6, "random": 0.2, "line": 0.2}
    mix = sum(wmix[c] * summ[c]["terminated"] / summ[c]["episodes"] for c in summ) / sum(wmix[c] for c in summ)
    out = {"rep": a.rep, "dist": not a.no_dist, "pert": a.pert, "mode": a.mode, "noise": a.noise, "tracks": a.tracks, "episodes_per_cell": a.episodes, "categories": summ,
           "mixture_termination_fraction": mix, "wall_s": time.time() - t0}
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
