"""Pre-run diagnostic of the rollout jobs (PLAN.md, "Action noise"): teacher-only rollouts (no network) on the 8 heavily trained real tracks,
6 episodes per track, at three noise levels: the original job, arm B with the teacher block executed as in the original ("held5", the plan),
arm C, and two other ways of executing the teacher block in arm B (the teacher's current command at every step with the noise added at every
step, "step", or at the first step of the block, "kick").  The last two are shown for comparison only.  No network, no validation track and
no test track is involved.  Run from the repository root:

    python -B studies/consistent_rate/diag_teacher_noise.py > studies/consistent_rate/run/noise_diagnostic.txt

The columns episodes, terminated, control_steps and distance_km of "original", "B held5" and "C" are expected to be equal, except for
control_steps and distance of arm B in the start-line episodes (arm B checks the early end of a start-line episode at every control step, the
original after every block).
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "methods" / "G"), str(ROOT / "studies" / "consistent_rate"), str(ROOT)]
import dagger as DG
import rollout_stepwise as RS

TRACKS = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]


def run(fn, noise, n=6, cfg=None):
    tot = dict(ep=0, term=0, steps=0, samples=0, prog=0.0)
    for i, t in enumerate(TRACKS):
        job = dict(track=t, n_episodes=n, seed=5000 + i, beta=1.0, noise=noise, student=None, ep_min_s=4.0, ep_max_s=30.0, repeat=5,
                   line_s=140.0, cfg=cfg or {}, plan_dir="data_aux/teacher_plans", launch_ramp_m=150.0, slow_w=1.0)
        r = fn(job)
        s = r["stats"]
        tot["ep"] += s["episodes"]; tot["term"] += s["terminated"]; tot["steps"] += s["ctrl_steps"]; tot["samples"] += len(r["X"]); tot["prog"] += s["progress_m"]
    return tot


VARIANTS = (("original", DG.rollout_job, None), ("B held5", RS.rollout_job_B, "held5"), ("C", RS.rollout_job_C, "held5"),
            ("B step", RS.rollout_job_B, "step"), ("B kick", RS.rollout_job_B, "kick"))
for title, cfg in (("all episodes", None), ("flying starts only (no start-line episode)", {"p_line": 0.0})):
    print(f"teacher-only rollouts, 8 tracks x 6 episodes, {title}")
    for noise in (0.0, 0.02, 0.05):
        for name, fn, mode in VARIANTS:
            RS.TEACHER_BLOCK = mode or "held5"
            t0 = time.time()
            t = run(fn, noise, cfg=cfg)
            print(f"noise {noise:.2f} {name:9s} episodes {t['ep']} terminated {t['term']} control_steps {t['steps']} samples {t['samples']} "
                  f"samples/(control_steps/5) {t['samples'] / (t['steps'] / 5):.3f} distance_km {t['prog'] / 1000:.1f} seconds {time.time() - t0:.0f}", flush=True)
