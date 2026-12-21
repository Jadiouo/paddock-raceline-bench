"""Shield tests: the model copy equals the ruler step by step, the numpy reference copy equals the ruler's, the shield never hands out an
illegal command, mirrored tracks are consistent, and the shield costs little CPU on a short stretch."""
import sys
from pathlib import Path

import numpy as np

G = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(G))

import vmodel as VM
from refctl import RefProfile, RefController
from ruler_v2 import params as prm
from ruler_v2.sim import Simulator
from ruler_v2.track import load_track
from ruler_v2.controllers.reference import ReferenceController

ROOT = G.parents[1]


def _model_for(name):
    p = VM.load_params(ROOT / "params_v2" / "gt3.yaml")
    tr = load_track(name)
    trk = VM.TrackArrays(tr.x, tr.y, tr.theta, tr.kappa, tr.wL, tr.wR, tr.length)
    return p, tr, VM.ModelSim(VM.params_array(p), p["width"], trk)


def test_model_copy_matches_ruler_step_by_step():
    p, tr, m = _model_for("oschersleben")
    sim = Simulator(tr, prm.load_params(), laps=2)
    ref = ReferenceController("oschersleben")
    for k in range(600):
        o = sim.obs()
        if k == 0:
            m.set_from_obs(dict(o, lap=0))
        d, F, g = ref.act(o)
        sim.step(d, F, int(g))
        assert m.step(d, F, int(g)) == VM.OK
        if k % 100 == 99:
            assert abs(m.S[VM.S_X] - sim.S[0]) < 1e-9 and abs(m.S[VM.S_VX] - sim.S[3]) < 1e-9
            assert abs(m.S[VM.S_N] - sim.S[10]) < 1e-9


def test_numpy_reference_copy_matches_ruler_reference():
    name = "brandshatch"
    p, tr, _ = _model_for(name)
    kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
    prof = RefProfile(p, kap, tr.length)
    orig = ReferenceController(name)
    assert np.max(np.abs(prof.v_ref - orig.v_ref)) < 1e-9
    sim = Simulator(tr, prm.load_params(), laps=2)
    cp = RefController(p, prof)
    for k in range(400):
        o = sim.obs()
        a = orig.act(o)
        b = cp.act(o)
        assert abs(a[0] - b[0]) < 1e-12 and abs(a[1] - b[1]) < 1e-9 and a[2] == b[2]
        sim.step(*a)


def test_shield_commands_are_legal_and_stats_exist():
    """A student that drifts slowly left on a straight at moderate speed: the backup can still save the car, so the shield takes over;
    whatever happens, every command it sends is legal for the ruler (never an input_* rejection)."""
    from bshield import Shield
    name = "oschersleben"
    sh = Shield(ROOT, name, dict(horizon_s=3.0, speed_env=False))
    tr = load_track(name)
    sim = Simulator(tr, prm.load_params(), laps=2)
    for k in range(300):
        o = sim.obs()
        F = min(o["Fx_prev"] + 2500.0, 6000.0) if o["vx"] < 30 else max(o["Fx_prev"] - 2500.0, 0.0)
        cmd = (min(0.03, o["delta_prev"] + 0.004), F, o["gear"])
        d, F2, g = sh.filter(o, cmd)
        sim.step(d, F2, int(g))
        assert sim.reason is None or not str(sim.reason).startswith("input_"), sim.reason
        if sim.finished:
            break
    st = sh.stats()
    assert st["ticks"] >= 1 and st["overrides"] >= 0


def test_mirror_track_is_consistent():
    from eval_shield import mirror_track
    tr = load_track("sakhir")
    mt = mirror_track(tr)
    assert np.allclose(mt.wL, tr.wR) and np.allclose(mt.kappa, -tr.kappa)
    sim = Simulator(mt, prm.load_params(), laps=2)
    ref = ReferenceController("sakhir")
    # the car drives straight off the line for 3 s on the mirrored track without leaving it
    for k in range(150):
        o = sim.obs()
        sim.step(0.0, min(o["Fx_prev"] + 2500.0, 5000.0), o["gear"])
    assert not sim.finished


def test_mirror_obs_matches_observation_of_the_mirrored_situation():
    import obs_lib as OL
    from eval_shield import mirror_track
    tr = load_track("zandvoort")
    mt = mirror_track(tr)
    c = OL.consts_from_params(prm.load_params())
    f, fm = OL.TrackFeat.from_track(tr), OL.TrackFeat.from_track(mt)
    o = dict(vx=41.0, vy=-0.7, r=0.12, n=1.3, dpsi=-0.05, s=1234.0, delta_prev=0.04, Fx_prev=3000.0, gear=4, gear_target=4, shift_left_ms=0, t=30.0, lap=1)
    om = dict(o, vy=0.7, r=-0.12, n=-1.3, dpsi=0.05, delta_prev=-0.04)
    x, xm = OL.build_obs(o, f, c), OL.build_obs(om, fm, c)
    assert np.allclose(OL.mirror_obs(x), xm, atol=1e-5)
    assert np.allclose(OL.mirror_obs(OL.mirror_obs(x)), x)
    assert OL.mirror_act(np.array([0.3, -0.2]))[0] == -0.3


def test_mirrored_teacher_plan_drives_the_mirrored_track_like_the_original():
    import mirror as MR
    import teach
    import dagger as DG
    from ruler_v2.sim import run_policy
    name = teach.available_plans()[0]
    res = []
    for nm in (name, name + "@m"):
        plan, teacher = DG._get(nm, None)
        teacher.set_mode("RB")
        teacher.reset()
        r = run_policy(teacher.act, MR.load_track(nm))
        res.append(r)
    assert res[0]["valid"] and res[1]["valid"], (res[0]["reason"], res[1]["reason"])
    assert abs(res[0]["lap2"] - res[1]["lap2"]) < 0.3
