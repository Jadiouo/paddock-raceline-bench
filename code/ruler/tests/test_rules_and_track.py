"""Additional checks (beyond T1-T9): track preprocessing, SDD §4.5 rules, disturbance sampling."""
import hashlib
import math

import numpy as np

from ruler import params as prm, sim as simmod, track as trk
from ruler.controllers.reference import ReferenceController
from ruler.tests.crossover import find_crossover


def test_track_preprocessing(suzuka, monza):
    for T in (suzuka, monza):
        d = np.hypot(np.diff(T.x, append=T.x[0]), np.diff(T.y, append=T.y[0]))
        assert d.max() <= 1.0 + 1e-9                       # spacing <= 1 m (incl. wrap segment)
        assert abs(T.length - T.N * T.ds) < 1e-9 and T.N * 1.0 >= T.length
        raw = (T.name and (trk.DATA_DIR / T.name / "raw.csv"))
        assert T.meta["raw_sha256"] == hashlib.sha256(raw.read_bytes()).hexdigest()
        assert np.all(T.wL > 2.0) and np.all(T.wR > 2.0)
        # curvature consistent with heading change
        dth = np.angle(np.exp(1j * np.diff(T.theta, append=T.theta[0])))
        assert np.max(np.abs(dth / T.ds - 0.5 * (T.kappa + np.roll(T.kappa, -1)))) < 5e-3
    assert find_crossover(suzuka) is not None
    assert find_crossover(monza) is None


def test_track_regeneration_is_reproducible(tmp_path, suzuka):
    import shutil
    d = tmp_path / "suzuka"
    d.mkdir()
    shutil.copy(trk.DATA_DIR / "suzuka" / "raw.csv", d / "raw.csv")
    trk.build_track("suzuka", data_dir=tmp_path)
    assert (d / "processed.npz").read_bytes() == (trk.DATA_DIR / "suzuka" / "processed.npz").read_bytes()
    assert (d / "meta.json").read_bytes() == (trk.DATA_DIR / "suzuka" / "meta.json").read_bytes()


def test_projection_wraps_at_start_line(suzuka):
    L = suzuka.length
    s_prev = L - 2.0
    x, y, th = suzuka.pose(L + 3.0)
    pr = suzuka.project(x, y, th, s_prev)
    assert abs(pr["s_unw"] - (L + 3.0)) < 0.05 and pr["edge"] == 0
    # n is left-positive, dpsi wrapped
    x, y, th = suzuka.pose(100.0)
    pr = suzuka.project(x - 2.0 * math.sin(th), y + 2.0 * math.cos(th), th + 0.3, 99.0)
    assert abs(pr["n"] - 2.0) < 0.01 and abs(pr["dpsi"] - 0.3) < 1e-3


def test_start_state_is_fixed(suzuka, p):
    sim = simmod.Simulator(suzuka, p)
    o = sim.obs()
    assert abs(o["s"]) < 1e-6 or abs(o["s"] - suzuka.length) < 1e-6
    assert abs(o["n"]) < 1e-6 and abs(o["dpsi"]) < 1e-6
    assert o["vx"] == p["v0"] and o["vy"] == 0.0 and o["r"] == 0.0 and o["lap"] == 0
    assert o["delta_prev"] == 0.0 and o["Fx_prev"] == 0.0 and o["t"] == 0.0


def test_first_step_rate_is_relative_to_zero(suzuka, p):
    sim = simmod.Simulator(suzuka, p)
    sim.step(0.0, p["Fx_dot_max"] * 0.02 * 1.01)
    assert sim.result()["reason"] == "input_fx_rate"


def test_rule_vx_below_5(suzuka, p):
    rate = 0.9 * p["Fx_dot_max"] * 0.02

    def brake(o):
        return 0.0, max(o["Fx_prev"] - rate, -p["Fb_max"])

    res = simmod.run_policy(brake, suzuka, p)
    assert res["valid"] is False and res["reason"] == "vx_below_5"


def test_rule_off_track(suzuka, p):
    res = simmod.run_policy(lambda o: (min(0.2, o["delta_prev"] + 0.01), 0.0), suzuka, p)
    assert res["valid"] is False and res["reason"] == "off_track"
    assert res["min_margin"] < 0.0


def test_rule_time_limit_400s(suzuka, p):
    c = ReferenceController("suzuka", p)
    c.v_ref = c.v_ref * 0.45                        # far too slow for two laps in 400 s
    c.a_ref = c.a_ref * 0.45 ** 2
    res = simmod.run_policy(c.act, suzuka, p)
    assert res["valid"] is False and res["reason"] == "time_limit_400s"
    assert res["t_violation"] > 400.0 and res["t_violation"] < 400.01


def test_two_lap_rule_and_interpolated_crossings(suzuka, p):
    c = ReferenceController("suzuka", p)
    res = simmod.run_policy(c.act, suzuka, p, record=True)
    assert res["valid"]
    t1, t2 = res["t_cross"]
    assert res["lap2"] == t2 - t1 and t1 > 100.0
    lg = res["log"]
    s = lg[:, 1]
    # crossing times lie inside the 20 ms step that straddles L and 2L
    for k, t in enumerate(res["t_cross"], start=1):
        i = int(np.searchsorted(s, k * suzuka.length))
        assert lg[i - 1, 0] - 1e-9 <= t <= lg[i, 0] + 1e-9
    assert lg[-1, 1] >= 2 * suzuka.length and lg[-2, 1] < 2 * suzuka.length


def test_disturbance_sampling_ranges_and_determinism():
    cfg = prm.load_disturbance_cfg()
    d1 = prm.sample_disturbance(12345, cfg)
    assert d1 == prm.sample_disturbance(12345, cfg)
    assert d1 != prm.sample_disturbance(12346, cfg)
    ds = [prm.sample_disturbance(s, cfg) for s in range(400)]
    for key, (lo, hi) in {"mu0_scale": (0.97, 1.03), "CdA_scale": (0.97, 1.03), "ClA_scale": (0.97, 1.03),
                          "n_start": (-0.5, 0.5), "v0_delta": (-1.0, 1.0)}.items():
        v = np.array([d[key] for d in ds])
        assert v.min() >= lo and v.max() <= hi
        assert v.max() - v.min() > 0.8 * (hi - lo)
    assert any(d["v0_delta"] < 0 for d in ds) and any(d["v0_delta"] > 0 for d in ds)


def test_disturbance_applied_to_simulator(suzuka, p):
    d = {"mu0_scale": 0.97, "CdA_scale": 1.03, "ClA_scale": 0.97, "n_start": 0.4, "v0_delta": -0.7}
    sim = simmod.Simulator(suzuka, p, d)
    o = sim.obs()
    assert abs(o["n"] - 0.4) < 1e-6 and abs(o["vx"] - (p["v0"] - 0.7)) < 1e-12
    names = prm.PARAM_NAMES
    assert sim.P[names.index("mu0")] == p["mu0"] * 0.97
    assert sim.P[names.index("CdA")] == p["CdA"] * 1.03
    assert sim.P[names.index("ClA")] == p["ClA"] * 0.97
