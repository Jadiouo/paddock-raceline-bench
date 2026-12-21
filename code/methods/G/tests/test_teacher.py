"""Phase-B tests: the recoverable teacher (teacher/recover.py), the teacher_eval benchmark, the thrust boost rule."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

G = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(G))

import teach
import dagger as DG
import obs_lib as OL
from env import GenEnv, EnvCfg
from ruler_v2 import params as prm
from ruler_v2.sim import Simulator
from ruler_v2.track import load_track

PLANS = teach.available_plans()


def test_teacher_plans_are_training_group_only_and_eight():
    from harness_v2 import splits
    assert len(PLANS) == 8, PLANS
    assert set(PLANS) <= set(splits.TRAIN)
    assert not (set(PLANS) & (set(splits.VAL) | set(splits.TEST)))


def test_teacher_modes_and_boost_flag():
    t = teach.Teacher(PLANS[0])
    assert t.mode == "RB" and t.pol.rc["boost"] == 1
    t.set_mode("E0")
    assert t.pol.rc["boost"] == 0
    with pytest.raises(ValueError):
        t.set_mode("nonsense")


def _obs_at(track, s, n, vx):
    sim = Simulator(load_track(track), prm.load_params())
    o = dict(sim.obs())
    o.update(s=float(s), n=float(n), vx=float(vx), lap=1, t=50.0, delta_prev=0.0, Fx_prev=0.0, vy=0.0, r=0.0, dpsi=0.0,
             shift_left_ms=0, gear=3, gear_target=3)
    return o


def test_boost_is_inactive_at_plan_speed_and_raises_thrust_when_slow():
    tr = PLANS[0]
    t = teach.Teacher(tr)
    P = t.pol
    i = 100
    s = i * P.ds
    vr = float(P.X[i, 2])
    o_fast = _obs_at(tr, s, float(P.X[i, 0]), vr)
    t.set_mode("RB"); d1, F1, g1 = t.act(dict(o_fast))
    t.set_mode("E0"); d0, F0, g0 = t.act(dict(o_fast))
    assert (d1, F1, g1) == (d0, F0, g0)                  # on the plan, at the plan speed: identical to the plain tracker
    o_slow = _obs_at(tr, s, float(P.X[i, 0]), 0.3 * vr)
    t.set_mode("RB"); d2, F2, _ = t.act(dict(o_slow))
    t.set_mode("E0"); d3, F3, _ = t.act(dict(o_slow))
    assert d2 == d3 and F2 >= F3                         # boost only raises the thrust, never touches the steering
    p = prm.load_params()
    rate = 0.995 * p["Fx_dot_max"] * 0.02
    assert F2 <= o_slow["Fx_prev"] + rate + 1e-9         # still inside the ruler's rate box
    assert F2 <= p["Fd_max"]


def test_teacher_command_is_always_ruler_legal_after_shield_on_perturbed_starts():
    tr = PLANS[1]
    plan, teacher = DG._get(tr, None)
    env = GenEnv(tr, seed=3, cfg=EnvCfg(ep_steps=10 ** 9, p_line=0.0, p_plan=1.0), plan=plan)
    for _ in range(3):
        env.reset(); teacher.reset()
        for k in range(30):
            a = DG.shadow_label(env, teacher, 5)
            assert np.all(np.isfinite(a)) and np.all(np.abs(a) <= 1.0)
            for _r in range(5):
                obs, r, term, trunc, info = env.step(a)
                assert not info.get("input_reject", False)           # the shield never lets an illegal input through
                if term or trunc:
                    break
            if term or trunc:
                break


def test_teacher_eval_smoke_counts_episodes():
    import teacher_eval as TE
    out = TE.run_category(PLANS[0], None, "plan", 2, 5, "RB", 0.0)
    assert len(out) == 2 and all(o[0] in (0, 1) for o in out)


def test_teacher_recovers_from_perturbed_starts_more_often_than_it_fails():
    """Regression guard for the acceptance criterion (not the full benchmark): plan + random starts, small sample."""
    import teacher_eval as TE
    tr = PLANS[0]
    n_bad = n = 0
    for cat in ("plan", "random"):
        r = TE.run_category(tr, None, cat, 12, 77, "RB", 0.03)
        n_bad += sum(x[0] for x in r); n += len(r)
    assert n_bad / n <= 0.25, (n_bad, n)
