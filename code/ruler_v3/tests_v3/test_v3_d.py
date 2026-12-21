"""V3-D1, V3-D2, V3-D4 (SDD v3 s6.1, s3.4a).  Byte-level comparisons (tobytes), never ==/allclose (they equate -0.0 and +0.0).
Reference = the frozen ruler_v2 tree imported in the same process (same interpreter, same numba, same CPU: s3.4a item 4).
Run: python3 -I -B -m pytest -q ruler_v3/tests_v3/test_v3_d.py   (single process)
"""
import math
import sys

import numpy as np
import pytest

import ruler_v2.params as p2
import ruler_v2.sim as s2
import ruler_v2.track as t2
import ruler_v2.vehicle as v2
from ruler_v2.controllers.reference import ReferenceController
import ruler_v3.params as p3
import ruler_v3.sim as s3
import ruler_v3.track as t3
import ruler_v3.vehicle as v3

TRACKS = ["austin", "brandshatch", "budapest", "catalunya", "hockenheim", "ims", "melbourne", "mexicocity", "montreal", "monza",
          "moscowraceway", "norisring", "nuerburgring", "oschersleben", "sakhir", "saopaulo", "sepang", "shanghai", "silverstone",
          "sochi", "spa", "spielberg", "suzuka", "yasmarina", "zandvoort"]


def _pack(res):
    return np.array([float(x) for x in res], dtype=np.float64).tobytes()


def _cases(rng, n):
    cs = []
    for _ in range(n):
        vx = rng.uniform(5.0, 80.0)
        vy = rng.uniform(-6.0, 6.0)
        r = rng.uniform(-1.2, 1.2)
        psi = rng.uniform(-7.0, 7.0)
        delta = rng.uniform(-0.3, 0.3)
        Fx = rng.uniform(-35000.0, 14000.0)
        ax = rng.uniform(-15.0, 15.0)
        ay = rng.uniform(-15.0, 15.0)
        k = int(rng.integers(1, 7))
        tau = int(rng.choice([0, 0, 0, 50, 150]))
        cs.append(dict(vx=vx, vy=vy, r=r, psi=psi, delta=delta, Fx=Fx, ax=ax, ay=ay, k=k, tau=tau,
                       kh=rng.uniform(-0.1, 0.1), th=rng.uniform(-7, 7), n=rng.uniform(-7, 7)))
    # extreme scripts: signed zeros and rest-like states (s3.4a item 2)
    for r_, vy_, dl_, fx_ in [(-0.0, -0.0, -0.0, -0.0), (0.0, -0.0, 0.0, -0.0), (-0.0, 0.0, -0.0, 0.0)]:
        cs.append(dict(vx=5.0, vy=vy_, r=r_, psi=-0.0, delta=dl_, Fx=fx_, ax=-0.0, ay=-0.0, k=1, tau=0, kh=0.0, th=-0.0, n=-0.0))
    return cs


@pytest.fixture(scope="module")
def params():
    P2 = p2.params_array(p2.load_params())
    P3 = p3.params_array(p3.load_params({"force_3d": True, "flat": True}))
    P3_v2path = p3.params_array(p3.load_params({"flat": True}))
    assert P3[p3.P_USE3D] == 1.0 and P3_v2path[p3.P_USE3D] == 0.0
    return P2, P3, P3_v2path


def test_V3_D1_step_core_bytes_force_3d(params):
    """force_3d path (full 3D code, mu = phi = kappa_n = 0, psi_rel arbitrary) vs v2 step_core: 1-ms RK4 step, bytes."""
    P2, P3, _ = params
    rng = np.random.default_rng(20261020)
    cases = _cases(rng, 3000)
    out2 = np.zeros(v2.N_OUT)
    out3 = np.zeros(v3.N_OUT)
    for c in cases:
        a = v2.step_core(0.0, 0.0, c["psi"], c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["k"],
                         c["tau"], P2, 1e-3, out2)
        T3 = v3.t3_flat(c["kh"], c["th"], c["n"])           # psi_rel = psi - theta arbitrary through psi/theta
        E, ds_, N_, L_ = v3.flat_road(c["kh"])
        RS = np.array([0.0, c["n"], c["th"], 0.0, 0.0])
        b = v3.step_core(0.0, 0.0, c["psi"], c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["k"],
                         c["tau"], P3, E, ds_, N_, L_, RS, np.zeros(v3.N_T3), 1e-3, out3)
        assert _pack(a) == _pack(b), c
        # wheel-level outputs too (forces, loads) from the first stage evaluation
        v2.wheel_core(c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["tau"], P2, out2)
        v3.wheel_core(c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["tau"], P3, T3, out3)
        assert out2.tobytes() == out3.tobytes()
        # single derivative evaluation (the 3D kinematics live here): all 8 outputs, including signed zeros
        d2 = v2._derivs(c["psi"], c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["tau"], P2, out2)
        d3 = v3._derivs(c["psi"], c["vx"], c["vy"], c["r"], c["delta"], c["Fx"], c["ax"], c["ay"], c["k"], c["tau"], P3, T3, out3)
        assert _pack(d2) == _pack(d3[:8]), c


def test_V3_D1_anti_vacuity_nonzero_profile_differs(params):
    """The same comparison must FAIL when the profile is not flat (the test can see a difference)."""
    P2, P3, _ = params
    out2 = np.zeros(v2.N_OUT)
    out3 = np.zeros(v3.N_OUT)
    E, ds_, N_, L_ = v3.flat_road(0.01)
    E[0, :] = math.sin(0.05)
    E[1, :] = math.cos(0.05)
    E[4, :] = 1.0e-3
    RS = np.array([0.0, 1.0, 0.3, 0.0, 0.0])
    a = v2.step_core(0.0, 0.0, 0.4, 40.0, 0.5, 0.1, 0.05, 3000.0, 1.0, 5.0, 3, 3, 0, P2, 1e-3, out2)
    b = v3.step_core(0.0, 0.0, 0.4, 40.0, 0.5, 0.1, 0.05, 3000.0, 1.0, 5.0, 3, 3, 0, P3, E, ds_, N_, L_, RS, np.zeros(v3.N_T3), 1e-3, out3)
    assert _pack(a) != _pack(b)


def _ref_run(sim_mod, trk_mod, prm_mod, name, over):
    tr = trk_mod.load_track(name)
    p = prm_mod.load_params(over) if over else prm_mod.load_params()
    ctrl = ReferenceController(name)                       # the v2 reference controller drives both rulers
    return sim_mod.run_policy(ctrl.act, tr, p, record=True)


TEST_GROUP = {"suzuka", "monza", "spa", "budapest"}


def _digest(r):
    import hashlib
    h = hashlib.sha256()
    h.update(repr((bool(r["valid"]), r["reason"], r["log"].shape)).encode())
    h.update(np.array([r["lap2"]], dtype=np.float64).tobytes())
    h.update(r["log"].tobytes())
    return h.hexdigest()


def _same(r2, r3, name=""):
    """Bytes identical (valid, reason, lap2, shape, whole log).  For test-group tracks only digests are compared and a failure prints no
    values (no lap time / log content may leak through assertion messages)."""
    same = _digest(r2) == _digest(r3)
    if name in TEST_GROUP:
        assert same, "test-group track: v3 differs from v2 (values hidden)"
    else:
        assert r2["valid"] == r3["valid"] and r2["reason"] == r3["reason"]
        assert np.array([r2["lap2"]], dtype=np.float64).tobytes() == np.array([r3["lap2"]], dtype=np.float64).tobytes()
        assert r2["log"].shape == r3["log"].shape
        assert r2["log"].tobytes() == r3["log"].tobytes()


@pytest.mark.parametrize("name", TRACKS)
def test_V3_D2_flat_full_sim_bytes(name):
    """flat=on, 2 laps, v2 reference controller, full record log: bytes identical to ruler_v2 (only pre-processing + wiring)."""
    r2 = _ref_run(s2, t2, p2, name, None)
    r3 = _ref_run(s3, t3, p3, name, {"flat": True})
    ok_valid = r2["valid"] is True
    assert ok_valid, "reference run invalid"
    _same(r2, r3, name)


@pytest.mark.parametrize("name", TRACKS)
def test_V3_D1_full_sim_force_3d_bytes(name):
    """Full 3D code path through the whole simulator with a zero profile (force_3d + flat data), all 25 tracks: bytes identical to ruler_v2."""
    r2 = _ref_run(s2, t2, p2, name, None)
    r3 = _ref_run(s3, t3, p3, name, {"flat": True, "force_3d": True})
    _same(r2, r3, name)


def test_V3_sochi_unflat_zero_profile_bytes():
    """sochi has a zero profile (georef failed, SDD v3 s2.4a): flat=off, dyn_body=off must also reproduce ruler_v2 (with dyn_body=on the
    body-roll transient changes the load transfer even on a flat road: that is the R7b effect, not a defect)."""
    r2 = _ref_run(s2, t2, p2, "sochi", None)
    r3 = _ref_run(s3, t3, p3, "sochi", {"dyn_body": False})
    _same(r2, r3, "sochi")


def _tier(name):
    from pathlib import Path
    f = Path(__file__).resolve().parents[2] / "data_v3" / "tracks" / name / "elevation.npz"
    return str(np.load(f)["source_tier"]) if f.is_file() else None


C_TRACKS = [n for n in TRACKS if n not in TEST_GROUP and _tier(n) not in ("A", "B")]        # derived from the data, never a typed list
AB_TRACKS = [n for n in TRACKS if _tier(n) in ("A", "B")]


def test_V3_tier_sets_nonempty_and_match_scope():
    """Anti-vacuity for the parametrised tests below; scope read from the data (S0 addendum 3): A/B = austin, silverstone, zandvoort, suzuka."""
    assert len(C_TRACKS) >= 15 and not set(C_TRACKS) & set(AB_TRACKS)
    assert set(AB_TRACKS) == {"austin", "silverstone", "zandvoort", "suzuka"}


@pytest.mark.parametrize("name", C_TRACKS)
def test_V3_addendum3_C_tier_default_params_is_flat_and_v2_bytes(name):
    """S0 addendum 3 item 5: DEFAULT params (flat not requested, dyn_body on) on a C-tier / no-elevation track must run flat and be bytes identical
    to ruler_v2 (full record log, 2 laps)."""
    tr = t3.load_track(name)
    sim = s3.Simulator(tr, p3.load_params())
    road = sim.result()["road"]
    assert sim.p["flat"] is True and road["flat_reason"] == "tier_flat" and road["flat_requested"] is False and road["elevation_used"] is False
    r2 = _ref_run(s2, t2, p2, name, None)
    r3 = _ref_run(s3, t3, p3, name, None)
    assert r2["valid"] is True
    _same(r2, r3, name)


@pytest.mark.parametrize("name", AB_TRACKS)
def test_V3_addendum3_AB_tier_default_params_is_3d(name):
    sim = s3.Simulator(t3.load_track(name), p3.load_params())
    road = sim.result()["road"]
    assert sim.p["flat"] is False and road["flat_reason"] == "3d" and road["elevation_used"] is True
    assert sim.result()["road"]["source_tier"] in ("A", "B")


def test_V3_addendum3_tier_is_3d_unit():
    ok = dict(source_tier=np.str_("A"), valid=np.array([False, True]))
    assert s3.tier_is_3d(ok) and s3.tier_is_3d(dict(ok, source_tier=np.str_("B")))
    assert not s3.tier_is_3d(dict(ok, source_tier=np.str_("C")))
    assert not s3.tier_is_3d(dict(ok, valid=np.zeros(2, bool)))
    assert not s3.tier_is_3d(None) and not s3.tier_is_3d({})
    # explicit requests still win: flat=True on an A track is flat; force_3d on a C track with data is 3D
    assert s3.Simulator(t3.load_track("silverstone"), p3.load_params({"flat": True})).result()["road"]["flat_reason"] == "param"
    sim = s3.Simulator(t3.load_track("brandshatch"), p3.load_params({"force_3d": True}))
    assert sim.result()["road"]["flat_reason"] == "3d"


def test_V3_D4_anti_vacuity_real_profile_differs():
    """flat=off on a track with a real profile must differ from v2 (new physics has an effect)."""
    r2 = _ref_run(s2, t2, p2, "austin", None)
    r3 = _ref_run(s3, t3, p3, "austin", {"dyn_body": False})
    assert r3["valid"] is True
    assert r2["log"].tobytes() != r3["log"].tobytes()
    assert r2["lap2"] != r3["lap2"]


def test_V3_D1_vxd_negative_zero_guard():
    """A case where v2's vx_dot is really -0.0 (underflow: -F_drag/m with m = 1e300, vy = -0.0): the 3D path must keep the sign
    (additive gravity term applied only if != 0.0).  Anti-vacuity: the v2 value is asserted to be -0.0, and the guard-less
    arithmetic (-0.0 + 0.0) would give +0.0."""
    over = {"m": 1e300, "CdA": 1e-40, "ClA": 0.0, "F_roll": 0.0, "Iz": 1e300}
    P2 = p2.params_array(p2.load_params(over))
    P3 = p3.params_array(p3.load_params(dict(over, force_3d=True, flat=True)))
    out2 = np.zeros(v2.N_OUT)
    out3 = np.zeros(v3.N_OUT)
    T3 = v3.t3_flat(0.0, 0.0, 0.0)                         # psi = 0.3, theta = 0  =>  psi_rel = 0.3: cos > 0, sin > 0
    d2 = v2._derivs(0.3, 5.0, -0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1, 0, P2, out2)
    d3 = v3._derivs(0.3, 5.0, -0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1, 0, P3, T3, out3)
    assert math.copysign(1.0, d2[3]) == -1.0 and d2[3] == 0.0          # v2 really produces -0.0
    assert _pack(d2) == _pack(d3[:8])


def test_V3_D1_vyd_cannot_be_negative_zero():
    """Evidence for the equivalence of the vy_dot guard: in v2 arithmetic (SFY/m - vx*r) the value -0.0 never occurs (sumFyb starts at
    +0.0 and 0.0 + (-0.0) = +0.0; -0.0 would need an underflowing negative SFY/m with vx*r = +0.0).  Fuzz of edge states, including
    tiny and huge masses and tiny friction coefficients."""
    rng = np.random.default_rng(99)
    out2 = np.zeros(v2.N_OUT)
    seen_neg_zero = 0
    for _ in range(5000):
        over = {"m": float(10.0 ** rng.integers(-5, 300)), "mu0_f": float(10.0 ** rng.integers(-320, 1)), "mu0_r": float(10.0 ** rng.integers(-320, 1)),
                "CdA": float(10.0 ** rng.integers(-60, 1)), "F_roll": 0.0}
        P2 = p2.params_array(p2.load_params(over))
        vx = float(rng.choice([0.0, -0.0, 5.0, 1e-300, 40.0]))
        vy = float(rng.choice([0.0, -0.0, 1e-300, -1e-300, 1.0]))
        r = float(rng.choice([0.0, -0.0, 1e-300, -1e-300, 0.5]))
        d = v2._derivs(float(rng.uniform(-3, 3)), vx, vy, r, float(rng.choice([0.0, -0.0, 1e-300, -1e-300, 0.1])), float(rng.choice([0.0, -0.0, -1e-300, 1e3])),
                       0.0, 0.0, 1, 0, P2, out2)
        if d[4] == 0.0 and math.copysign(1.0, d[4]) < 0.0:
            seen_neg_zero += 1
    assert seen_neg_zero == 0
