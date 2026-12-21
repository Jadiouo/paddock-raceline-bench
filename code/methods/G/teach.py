"""The teacher: R-B2 time-varying LQR tracker of the min-time OCP plan (teacher/bpolicy.py, a copy of
studies/B_study/policy.py in mode E0), one plan per TRAINING-group track in teacher/plans/<track>.npz.

Plans exist only for tracks the method may train on (the offline builder refuses validation / test tracks).  The teacher
reads the same protocol observation as a controller (with the lap number as the driver sees it) and returns the
ruler-legal command (delta, Fx, gear); `to_action` maps (delta, Fx) into the student's [-1, 1]^2 action space (the inverse of
obs_lib.shield's target mapping).
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PLAN_DIR = HERE / "teacher" / "plans"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import obs_lib as OL


def available_plans(plan_dir=None):
    """Plans in `plan_dir` PLUS the R-G plans in methods/G/teacher/plans (R-G2: both sources are readable; `plan_dir` wins on a name clash)."""
    names = {p.stem for p in PLAN_DIR.glob("*.npz")}
    if plan_dir:
        names |= {p.stem for p in Path(plan_dir).glob("*.npz")}
    return sorted(names)


def plan_path(track, plan_dir=None):
    import mirror as MR
    fn = f"{MR.base_name(track)}.npz"
    base = Path(plan_dir) / fn if plan_dir else PLAN_DIR / fn
    if not base.exists():
        base = PLAN_DIR / fn
    return MR.mirrored_plan_path(base, track) if MR.is_mirror(track) else base


def load_plan(track, plan_dir=None):
    z = np.load(plan_path(track, plan_dir))
    return {"s": z["s"], "X": z["X"], "ds": float(z["ds"]), "L": float(z["L"])}


class Teacher:
    """mode "RB" (default): recoverable teacher = LQR tracker of the conservative plan + thrust boost + far-from-plan fallback
    (teacher/recover.py).
    mode "E0": the plain tracker of whatever plan is loaded (smoke-test teacher; used as the baseline of teacher_eval.py)."""

    def __init__(self, track, plan_dir=None, mode="RB", cfg=None, pcfg=None, launch_ramp_m=0.0):
        from teacher.recover import RecPolicy  # package methods/G/teacher
        self.pol = RecPolicy(track, plan_path=plan_path(track, plan_dir), rcfg=cfg, pcfg=pcfg)
        self.track = track
        self.launch_ramp_m = float(launch_ramp_m or 0.0)
        self.set_mode(mode)
        if launch_ramp_m and launch_ramp_m > 0:
            self.ramp_launch(launch_ramp_m)

    def ramp_launch(self, length_m):
        """R-G2 option (off by default = R-G behaviour bit-for-bit).  The launch lap (lap 0) starts on the centre line (n = 0) but the
        plan may ask |n| = 3-5 m (and a heading offset of ~0.1 rad) at s = 0; ramp the lateral and heading references of the LAUNCH lap
        only (pol.X0[:, 0] = n, pol.X0[:, 1] = heading error) from 0 to the plan value with a smoothstep over `length_m` metres.
        The timed-lap plan (pol.X), the plan files, the speed profile and all other columns are untouched."""
        pol = self.pol
        s = np.arange(pol.N + 1) * pol.ds
        w = np.clip(s / float(length_m), 0.0, 1.0)
        w = w * w * (3.0 - 2.0 * w)
        X0 = np.array(pol.X0, dtype=float, copy=True)
        X0[:, :2] = X0[:, :2] * w[:, None]
        pol.X0 = X0

    def set_mode(self, mode, cfg=None):
        if mode not in ("E0", "RB"):
            raise ValueError(mode)
        self.mode = mode
        self.pol.rc["boost"] = self.pol.rc["ref_blend"] = 1 if mode == "RB" else 0
        if cfg:
            self.pol.rc.update(cfg)

    def reset(self):
        self.pol.reset_state()

    def act(self, obs):
        return self.pol.act(obs)


def to_action(delta, Fx, c):
    a0 = delta / (OL.SAFE * c["delta_max"])
    a1 = Fx / (OL.SAFE * (c["Fd_max"] if Fx >= 0.0 else c["Fb_max"]))
    return np.clip(np.array([a0, a1]), -1.0, 1.0)
