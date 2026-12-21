"""V2-V1 ... V2-V11: v1 rule / track tests carried over to v2 (SDD_v2 section T.2, "V2-V").

Fork D (platform tests).  Every assertion is in this file; tolerances come only from `tolerances`.
Writes only into pytest tmp dirs (the real results_v3/ and the real tree are never touched).
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from scipy.interpolate import CubicSpline
from scipy.optimize import brentq

from ruler_v3.tests import tolerances

CTRL = Path(__file__).resolve().parent / "controllers"
EDGE = 0.05             # displacement from the track edge in the asymmetric-width test (not a tolerance)
KINDS = ("austin", "brandshatch", "budapest", "catalunya", "hockenheim", "ims", "melbourne", "mexicocity", "montreal",
         "monza", "moscowraceway", "norisring", "nuerburgring", "oschersleben", "sakhir", "saopaulo", "sepang",
         "shanghai", "silverstone", "sochi", "spa", "spielberg", "suzuka", "yasmarina", "zandvoort")


@pytest.fixture(scope="module")
def tree(tmp_path_factory, repo_root):
    """A private copy of the trusted tree (ruler_v3 without tests/, harness_v3, params_v3, data_v3): scoring runs in it
    so that concurrent edits of the real tree cannot flip the before/after integrity comparison, and nothing in the
    real tree or the real results_v3/ is written."""
    import shutil
    dst = tmp_path_factory.mktemp("tree")
    ign = shutil.ignore_patterns("__pycache__", "*.pyc", "tests")
    for d in ("ruler_v3", "harness_v3", "params_v3", "data_v3"):
        shutil.copytree(repo_root / d, dst / d, ignore=ign if d == "ruler_v3" else shutil.ignore_patterns("__pycache__", "*.pyc"))
    return dst


def _imports():
    from ruler_v3 import params as prm, sim as simmod, track as trk
    return prm, simmod, trk


class TeleSim:
    """Factory for a test-only Simulator subclass that can teleport the CG / poke state fields."""

    @staticmethod
    def make(track, p, disturb=None):
        prm, simmod, trk = _imports()

        class _T(simmod.Simulator):
            def set_pose(self, X, Y, psi):
                self.S[simmod.S_X] = X
                self.S[simmod.S_Y] = Y
                self.S[simmod.S_PSI] = psi

            def poke(self, idx, value):
                self.S[idx] = value

        return _T(track, p, disturb)


def _all_tracks():
    from harness_v3 import splits
    return sorted(splits.ALL)


def _exact_heading_errors(name, T):
    """max_i |wrap(theta_{i+1}-theta_i) - int kappa |r'| du| / ds on the periodic cubic spline rebuilt from raw.csv
    (SDD V2-M2(vi) construction, independent code), and the max normalised kappa difference at the samples."""
    from ruler_v3 import DATA_DIR
    raw = np.loadtxt(DATA_DIR / name / "raw.csv", delimiter=",", comments="#")
    pts = raw[:, :2]
    chord = np.hypot(*(np.roll(pts, -1, axis=0) - pts).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    cs = CubicSpline(u, np.vstack([pts, pts[:1]]), bc_type="periodic")
    # u_i of every sample: Newton on d/du |r(u) - p_i|^2 = 0, start from the chord-length scaling
    uq = np.interp(T.s, u / u[-1] * T.length, u)
    P = np.stack([T.x, T.y], axis=1)
    for _ in range(12):
        d0, d1, d2 = cs(uq) - P, cs(uq, 1), cs(uq, 2)
        f = (d0 * d1).sum(axis=1)
        fp = (d1 * d1).sum(axis=1) + (d0 * d2).sum(axis=1)
        uq = uq - f / fp
    miss = float(np.max(np.hypot(*(cs(uq) - P).T)))
    # integrate kappa |r'| = (x'y'' - y'x'')/|r'|^2 between consecutive u_i, 16-point Gauss-Legendre per piece
    bp = np.unique(np.concatenate([u, uq, [u[-1]]]))
    xg, wg = np.polynomial.legendre.leggauss(16)
    a, b = bp[:-1], bp[1:]
    mid, half = 0.5 * (a + b)[:, None], 0.5 * (b - a)[:, None]
    uu = mid + half * xg[None, :]
    d1 = cs(uu.ravel(), 1).reshape(uu.shape + (2,))
    d2 = cs(uu.ravel(), 2).reshape(uu.shape + (2,))
    g = (d1[..., 0] * d2[..., 1] - d1[..., 1] * d2[..., 0]) / (d1[..., 0] ** 2 + d1[..., 1] ** 2)
    piece = (g * wg[None, :]).sum(axis=1) * half[:, 0]
    cum = np.concatenate([[0.0], np.cumsum(piece)])
    ia = np.searchsorted(bp, uq)
    ib = np.concatenate([ia[1:], [len(bp) - 1]])
    integ = cum[ib] - cum[ia]
    dth = np.angle(np.exp(1j * np.diff(T.theta, append=T.theta[0])))
    herr = float(np.max(np.abs(dth - integ)) / T.ds)
    d1s, d2s = cs(uq, 1), cs(uq, 2)
    kap = (d1s[:, 0] * d2s[:, 1] - d1s[:, 1] * d2s[:, 0]) / np.hypot(d1s[:, 0], d1s[:, 1]) ** 3
    kerr = float(np.max(np.abs(kap - T.kappa)) / np.max(np.abs(T.kappa)))
    return miss, herr, kerr


def _gear0(p):
    return int(round(p["gear0"]))


# ------------------------------------------------------------------------------------------------
# V2-V1 / V2-V2: preprocessing and regeneration on all 25 tracks
# ------------------------------------------------------------------------------------------------
def test_V2_V1_track_preprocessing_25(loops):
    from ruler_v3 import DATA_DIR, track as trk
    names = _all_tracks()
    loops(len(names))
    assert len(names) == 25 and sorted(names) == sorted(KINDS)
    for name in names:
        T = trk.load_track(name)
        d = np.hypot(np.diff(T.x, append=T.x[0]), np.diff(T.y, append=T.y[0]))
        assert d.max() - 1.0 <= tolerances.TOL_ALG, name                     # spacing <= 1 m incl. the wrap segment
        assert abs(T.length - T.N * T.ds) <= tolerances.TOL_ALG and T.N * 1.0 >= T.length
        raw = DATA_DIR / name / "raw.csv"
        assert T.meta["raw_sha256"] == hashlib.sha256(raw.read_bytes()).hexdigest()
        assert np.all(T.wL > 2.0) and np.all(T.wR > 2.0)                    # half the car width is 1.025 m
        for arr in (T.s, T.x, T.y, T.theta, T.kappa, T.wL, T.wR):
            assert np.all(np.isfinite(arr))
        miss, herr, kerr = _exact_heading_errors(name, T)
        assert miss <= tolerances.TOL_ALG, (name, miss)                      # u_i found: samples lie on the spline
        assert herr < tolerances.TOL_M_HDG, (name, herr)                     # curvature consistent with heading change
        assert kerr <= tolerances.TOL_ALG, (name, kerr)
        # closed polyline: the wrap segment is as short as every other one, and s is monotone from 0
        assert T.s[0] == 0 and np.all(np.diff(T.s) > 0)
    assert len(trk.crossings(trk.load_track("suzuka"))) == 1
    assert len(trk.crossings(trk.load_track("monza"))) == 0


def test_V2_V2_track_regeneration_is_reproducible_25(tmp_path, p, loops):
    from ruler_v3 import DATA_DIR, track as trk
    kin = trk.kappa_kin_from_params(p["delta_max"], p["lf"] + p["lr"])
    names = _all_tracks()
    loops(len(names))
    for name in names:
        d = tmp_path / name
        d.mkdir()
        (d / "raw.csv").write_bytes((DATA_DIR / name / "raw.csv").read_bytes())
        trk.build_track(name, tmp_path, kin)
        for fn in ("processed.npz", "meta.json", "curvature_clean.npz"):
            assert (d / fn).read_bytes() == (DATA_DIR / name / fn).read_bytes(), (name, fn)


# ------------------------------------------------------------------------------------------------
# V2-V3: projection wraps at the start line; start state (incl. gear fields) fixed; obs gear fields
# ------------------------------------------------------------------------------------------------
def test_V2_V3_projection_wraps_at_start_line(suzuka):
    L = suzuka.length
    x, y, th = suzuka.pose(L + 3.0)
    pr = suzuka.project(x, y, th, L - 2.0)
    assert abs(pr["s_unw"] - (L + 3.0)) < tolerances.TOL_M_S and pr["edge"] == 0
    # n is left-positive, dpsi is wrapped
    x, y, th = suzuka.pose(100.0)
    pr = suzuka.project(x - 2.0 * math.sin(th), y + 2.0 * math.cos(th), th + 0.3, 99.0)
    assert abs(pr["n"] - 2.0) < tolerances.TOL_M_S
    assert abs(pr["dpsi"] - 0.3) < tolerances.TOL_M_HDG
    pr = suzuka.project(x + 2.0 * math.sin(th), y - 2.0 * math.cos(th), th - 0.3, 99.0)
    assert abs(pr["n"] + 2.0) < tolerances.TOL_M_S and abs(pr["dpsi"] + 0.3) < tolerances.TOL_M_HDG


def test_V2_V3_start_state_and_gear_observation_fields(suzuka, p, loops):
    prm, simmod, trk = _imports()
    sim = simmod.Simulator(suzuka, p)
    o = sim.obs()
    assert abs(o["s"]) < tolerances.TOL_ALG or abs(o["s"] - suzuka.length) < tolerances.TOL_ALG
    assert abs(o["n"]) < tolerances.TOL_ALG and abs(o["dpsi"]) < tolerances.TOL_ALG
    assert o["vx"] == p["v0"] and o["vy"] == 0.0 and o["r"] == 0.0 and o["lap"] == 0
    assert o["delta_prev"] == 0.0 and o["Fx_prev"] == 0.0 and o["t"] == 0.0
    g0 = _gear0(p)
    t_shift_ms = int(round(p["t_shift"] * 1000))
    assert o["gear"] == g0 and o["gear_target"] == g0 and o["shift_left_ms"] == 0
    for key in ("gear", "gear_target", "shift_left_ms"):
        assert type(o[key]) is int
    # a legal up-shift command: the next observation shows the target and t_shift*1000 - 20 ms left
    n_gears = len(p["gears"])
    assert g0 < n_gears and t_shift_ms >= 40
    sim.step(0.0, 0.0, g0 + 1)
    o = sim.obs()
    assert not sim.finished
    assert o["gear"] == g0 and o["gear_target"] == g0 + 1 and o["shift_left_ms"] == t_shift_ms - 20
    assert o["shift_left_ms"] > 0
    # monotone decreasing to 0, then the gear becomes the target
    seen = [o["shift_left_ms"]]
    nsteps = t_shift_ms // 20 + 3
    loops(nsteps)
    for _ in range(nsteps):
        o = sim.obs()
        assert set(("gear", "gear_target", "shift_left_ms")) <= set(o)
        assert all(type(o[k]) is int for k in ("gear", "gear_target", "shift_left_ms"))
        assert 1 <= o["gear"] <= n_gears and 1 <= o["gear_target"] <= n_gears
        sim.step(0.0, 0.0, o["gear_target"])
        assert not sim.finished
        seen.append(sim.obs()["shift_left_ms"])
    assert all(b <= a for a, b in zip(seen, seen[1:])) and seen[-1] == 0
    o = sim.obs()
    assert o["gear"] == g0 + 1 == o["gear_target"] and o["shift_left_ms"] == 0
    # while the shift ran, `gear` was the old gear until the countdown reached 0
    sim2 = simmod.Simulator(suzuka, p)
    sim2.step(0.0, 0.0, g0 + 1)
    while sim2.obs()["shift_left_ms"] > 0:
        o2 = sim2.obs()
        assert o2["gear"] == g0
        sim2.step(0.0, 0.0, g0 + 1)
    assert sim2.obs()["gear"] == g0 + 1


# ------------------------------------------------------------------------------------------------
# V2-V4: first-step rate checks relative to zero and gear0
# ------------------------------------------------------------------------------------------------
def test_V2_V4_first_step_rates_relative_to_zero_and_gear0(suzuka, p):
    prm, simmod, trk = _imports()
    g0 = _gear0(p)
    dt = 0.02
    fx_step = p["Fx_dot_max"] * dt
    d_step = p["delta_dot_max"] * dt
    sim = simmod.Simulator(suzuka, p)
    sim.step(0.0, fx_step * 1.01, g0)
    assert sim.result()["reason"] == "input_fx_rate"
    sim = simmod.Simulator(suzuka, p)
    sim.step(d_step * 1.01, 0.0, g0)
    assert sim.result()["reason"] == "input_delta_rate"
    # exactly at the limit is legal (rate is relative to 0, not to some default value)
    sim = simmod.Simulator(suzuka, p)
    sim.step(d_step, fx_step, g0)
    assert not sim.finished and sim.result()["reason"] is None
    # the gear command is relative to gear0 (first step)
    sim = simmod.Simulator(suzuka, p)
    sim.step(0.0, 0.0, g0 + 2)
    assert sim.result()["reason"] == "input_gear_skip"
    sim = simmod.Simulator(suzuka, p)
    sim.step(0.0, 0.0, g0 + 1)
    assert not sim.finished and sim.result()["reason"] is None
    sim = simmod.Simulator(suzuka, p)
    sim.step(0.0, 0.0, len(p["gears"]) + 1)
    assert sim.result()["reason"] == "input_gear_range"


# ------------------------------------------------------------------------------------------------
# V2-V5: section 4.5 rules (21 cells = the 21 v1 cells; aux a_x / a_y poisoning and the gear column added)
# ------------------------------------------------------------------------------------------------
def test_V2_V5_rule_vx_below_5(suzuka, p):
    prm, simmod, trk = _imports()
    rate = p["Fx_dot_max"] * 0.02 * 0.9

    def brake(o):
        return 0.0, max(o["Fx_prev"] - rate, -p["Fb_max"]), o["gear_target"] if o["shift_left_ms"] > 0 else o["gear"]

    res = simmod.run_policy(brake, suzuka, p)
    assert res["valid"] is False and res["reason"] == "vx_below_5"
    assert res["lap2"] is None and res["t_violation"] is not None


def test_V2_V5_rule_off_track_left_steering(suzuka, p):
    prm, simmod, trk = _imports()
    g = _gear0(p)
    res = simmod.run_policy(lambda o: (min(0.2, o["delta_prev"] + 0.01), 0.0, g), suzuka, p)
    assert res["valid"] is False and res["reason"] == "off_track"
    assert res["min_margin"] < 0


def test_V2_V5_right_hand_off_track(suzuka, p):
    prm, simmod, trk = _imports()
    sim = TeleSim.make(suzuka, p)
    g = _gear0(p)
    while not sim.finished:
        o = sim.obs()
        sim.step(max(-0.25, o["delta_prev"] - 0.01), 0.0, g)
    res = sim.result()
    assert res["reason"] == "off_track" and sim.S[simmod.S_N] < 0 and res["min_margin"] < 0


def _circle_track(wL, wR, R=300.0):
    prm, simmod, trk = _imports()
    N = int(math.ceil(2 * math.pi * R))
    ds = 2 * math.pi * R / N
    ang = np.arange(N) * ds / R
    arrays = dict(s=np.arange(N) * ds, x=R * np.sin(ang), y=R * (1 - np.cos(ang)), theta=ang.copy(),
                  kappa=np.full(N, 1.0 / R), wL=np.full(N, wL), wR=np.full(N, wR))
    return trk.Track("circle", arrays, {"length_m": 2 * math.pi * R})


def test_V2_V5_asymmetric_widths_left_vs_right(p, loops):
    prm, simmod, trk = _imports()
    T = _circle_track(wL=10.0, wR=3.0)
    hw = 0.5 * p["width"]
    g = _gear0(p)
    # right of the line by 2.5 m: allowed |n| <= 3 - hw = 1.975 -> off track
    s = simmod.Simulator(T, p, {"n_start": -2.5})
    s.step(0.0, 0.0, g)
    assert s.result()["reason"] == "off_track"
    assert s.result()["min_margin"] == pytest.approx(3.0 - hw - 2.5, abs=tolerances.TOL_M_S)
    # left of the line by 2.5 m: allowed 10 - hw -> fine
    s = simmod.Simulator(T, p, {"n_start": 2.5})
    s.step(0.0, 0.0, g)
    assert s.finished is False and s.result()["min_margin"] == pytest.approx(10.0 - hw - 2.5, abs=tolerances.TOL_M_S)
    cases = ((-(3.0 - hw) + EDGE, True), (-(3.0 - hw) - EDGE, False),
             ((10.0 - hw) - EDGE, True), ((10.0 - hw) + EDGE, False))
    loops(len(cases))
    for n0, ok in cases:
        s = simmod.Simulator(T, p, {"n_start": n0})
        s.step(0.0, 0.0, g)
        assert (not s.finished) is ok, n0


def test_V2_V5_backward_progress_rule(suzuka, p):
    prm, simmod, trk = _imports()
    sim = TeleSim.make(suzuka, p)
    sim.set_pose(sim.S[simmod.S_X], sim.S[simmod.S_Y], sim.S[simmod.S_PSI] + math.pi)   # drive backwards
    g = _gear0(p)
    while not sim.finished:
        sim.step(0.0, 0.0, g)
    res = sim.result()
    assert res["reason"] == "progress_backward_gt_5m", res["reason"]
    back = sim.S[simmod.S_SMAX] - sim.S[simmod.S_SUNW]
    assert back > 5 and back < 5 + p["v0"] / 50         # tripped within one control step of crossing 5 m


@pytest.mark.parametrize("s_target", [150.0, -80.0])
def test_V2_V5_window_edge_rule_alone(suzuka, p, s_target):
    """A teleport along the centreline (n ~ 0, so the off-track rule cannot fire) outside the [-5, +50] m window
    is rejected by the window rule alone."""
    prm, simmod, trk = _imports()
    sim = TeleSim.make(suzuka, p)
    g = _gear0(p)
    sim.step(0.0, 0.0, g)
    x, y, th = suzuka.pose(s_target)
    sim.set_pose(x, y, th)
    sim.step(0.0, 0.0, g)
    assert sim.result()["reason"] == "progress_outside_window"


@pytest.mark.parametrize("idx_name", ["S_X", "S_Y", "S_PSI", "S_VX", "S_VY", "S_R"])
def test_V2_V5_non_finite_state_rejected(suzuka, p, idx_name):
    """Every state component, NaN and inf; also the auxiliaries a_x and a_y (poisoned in each cell)."""
    prm, simmod, trk = _imports()
    g = _gear0(p)
    targets = [getattr(simmod, idx_name), simmod.S_AX, simmod.S_AY]
    for idx in targets:
        for bad in (np.nan, np.inf, -np.inf):
            sim = TeleSim.make(suzuka, p)
            sim.poke(idx, bad)
            sim.step(0.0, 0.0, g)
            assert sim.result()["reason"] == "non_finite_state", (idx_name, idx, bad)


@pytest.mark.parametrize("bad", [True, False, "0.1", None, [0.0], 10 ** 400, float("nan"), float("inf")])
def test_V2_V5_in_process_input_check_rejects_non_numbers(suzuka, p, bad):
    prm, simmod, trk = _imports()
    g = _gear0(p)
    for pos in (0, 1, 2):                      # delta, Fx and (v2) the gear column
        sim = simmod.Simulator(suzuka, p)
        args = [0.0, 0.0, g]
        args[pos] = bad
        sim.step(*args)
        if pos == 2 and bad == 10 ** 400 and not isinstance(bad, bool):
            assert sim.result()["reason"] == "input_gear_range"        # a huge Python int IS an integer gear
        else:
            assert sim.result()["reason"] == "malformed_output", (pos, bad)
    for badg in (float(g), np.float64(g), str(g), True):                     # gear must be a real integer
        sim = simmod.Simulator(suzuka, p)
        sim.step(0.0, 0.0, badg)
        assert sim.result()["reason"] == "malformed_output", badg


# ------------------------------------------------------------------------------------------------
# V2-V6: time limit T_lim(track) = max(THR-TLIM-MIN, L/10)
# ------------------------------------------------------------------------------------------------
def test_V2_V6_rule_time_limit_by_track_length(suzuka, p):
    prm, simmod, trk = _imports()
    from ruler_v3.controllers.reference import ReferenceController
    t_lim = max(tolerances.THR_TLIM_MIN, suzuka.length / 10.0)
    assert trk.time_limit_s(suzuka) == pytest.approx(t_lim, rel=tolerances.TOL_ALG)
    assert trk.time_limit_s(suzuka) > tolerances.THR_TLIM_MIN                 # longer than the v1 400 s
    c = ReferenceController("suzuka", p)
    c.v_ref = np.maximum(c.v_ref * 0.45, tolerances.THR_M7_VFLOOR)      # r6: v_cmd = max(0.45 v_ref, THR-M7-VFLOOR); far too slow for two laps within T_lim
    c.a_ref = c.a_ref * 0.45 ** 2
    res = simmod.run_policy(c.act, suzuka, p)
    assert res["valid"] is False and res["reason"] == "time_limit"
    assert res["t_violation"] > t_lim and res["t_violation"] < t_lim + tolerances.THR_TLIM_WIN


# ------------------------------------------------------------------------------------------------
# V2-V7: two-lap rule and interpolated crossings
# ------------------------------------------------------------------------------------------------
def test_V2_V7_two_lap_rule_and_interpolated_crossings(suzuka, p, loops):
    prm, simmod, trk = _imports()
    from ruler_v3.controllers.reference import ReferenceController
    c = ReferenceController("suzuka", p)
    res = simmod.run_policy(c.act, suzuka, p, record=True)
    assert res["valid"]
    t1, t2 = res["t_cross"]
    assert res["lap2"] == t2 - t1 and t1 > 100
    cols = res["log_cols"]
    lg = res["log"]
    s = lg[:, cols.index("s_unw")]
    tt = lg[:, cols.index("t")]
    loops(2)
    for k, t in enumerate(res["t_cross"], start=1):
        i = int(np.searchsorted(s, k * suzuka.length))
        assert t - tt[i] <= tolerances.TOL_ALG and tt[i - 1] - t <= tolerances.TOL_ALG   # inside the straddling step
        assert abs(t * 1000 - round(t * 1000)) > 0                                       # interpolated, not on the 1 ms grid
    assert s[-1] >= 2 * suzuka.length and s[-2] < 2 * suzuka.length                      # the run ends at the 2nd crossing
    # the first crossing is latched once: lap 1 time is the first time s_unw reaches L
    assert tt[int(np.searchsorted(s, suzuka.length)) - 1] - t1 <= tolerances.TOL_ALG


# ------------------------------------------------------------------------------------------------
# V2-V8: disturbance sampling and application
# ------------------------------------------------------------------------------------------------
def test_V2_V8_disturbance_sampling_ranges_and_determinism(loops):
    from ruler_v3 import disturb as dst
    cfg = dst.load_disturbance_cfg()
    d1 = dst.sample_disturbance(12345, cfg)
    assert d1 == dst.sample_disturbance(12345, cfg)
    assert d1 != dst.sample_disturbance(12346, cfg)
    ds = [dst.sample_disturbance(sd, cfg) for sd in range(400)]
    ranges = {"mu0_scale": (0.97, 1.03), "CdA_scale": (0.97, 1.03), "ClA_scale": (0.97, 1.03),
              "n_start": (-0.5, 0.5), "v0_delta": (-1.0, 1.0)}
    loops(len(ranges))
    for key, (lo, hi) in ranges.items():
        v = np.array([d[key] for d in ds])
        assert v.min() >= lo and v.max() <= hi, key
        assert (v.max() - v.min()) / (hi - lo) > tolerances.TOL_R_COV, key
    assert any(d["v0_delta"] < 0 for d in ds) and any(d["v0_delta"] > 0 for d in ds)
    # independent oracle of the draw order (v1 sample_disturbance, word for word)
    rng = np.random.default_rng(777)
    exp = {"mu0_scale": rng.uniform(0.97, 1.03), "CdA_scale": rng.uniform(0.97, 1.03),
           "ClA_scale": rng.uniform(0.97, 1.03), "n_start": rng.uniform(-0.5, 0.5)}
    mag = rng.uniform(0.0, 1.0)
    exp["v0_delta"] = (1.0 if int(rng.integers(0, 2)) == 1 else -1.0) * mag
    got = dst.sample_disturbance(777, cfg)
    for k2, v2 in exp.items():
        assert got[k2] == v2, k2


def test_V2_V8_disturbance_applied_to_simulator(suzuka, p):
    prm, simmod, trk = _imports()
    d = {"mu0_scale": 0.97, "CdA_scale": 1.03, "ClA_scale": 0.97, "n_start": 0.4, "v0_delta": -0.7}
    sim = simmod.Simulator(suzuka, p, d)
    o = sim.obs()
    assert abs(o["n"] - 0.4) < tolerances.TOL_M_S and o["vx"] == pytest.approx(p["v0"] - 0.7, rel=tolerances.TOL_ALG)
    ix = prm.IDX
    # ONE mu0_scale multiplies BOTH axles
    assert sim.P[ix["mu0_f"]] == pytest.approx(p["mu0_f"] * 0.97, rel=tolerances.TOL_ALG)
    assert sim.P[ix["mu0_r"]] == pytest.approx(p["mu0_r"] * 0.97, rel=tolerances.TOL_ALG)
    assert sim.P[ix["mu0_f"]] / p["mu0_f"] == pytest.approx(sim.P[ix["mu0_r"]] / p["mu0_r"], rel=tolerances.TOL_ALG)
    assert sim.P[ix["CdA"]] == pytest.approx(p["CdA"] * 1.03, rel=tolerances.TOL_ALG)
    assert sim.P[ix["ClA"]] == pytest.approx(p["ClA"] * 0.97, rel=tolerances.TOL_ALG)
    for key in ("lf", "lr", "m", "b_aero", "roll_dist_f"):                 # everything else nominal
        assert sim.P[ix[key]] == p[key], key
    base = simmod.Simulator(suzuka, p)
    assert base.P[ix["mu0_f"]] == p["mu0_f"] and base.P[ix["mu0_r"]] == p["mu0_r"]


# ------------------------------------------------------------------------------------------------
# V2-V9: invalid standard scoring is recorded (library, CLI, bad names, gear skip)
# ------------------------------------------------------------------------------------------------
def _check_line_and_files(line, rec_path, std_path, reason, at):
    import re
    assert line.startswith("RULER2 sha256=")
    assert "| valid=False |" in line and f"reason={reason}" in line
    m = re.search(rf"reason={reason} t=(\d+\.\d{{3}}) s s=(\d+\.\d) m", line)
    assert m, line
    assert float(m.group(1)) >= at
    rec = json.loads(Path(rec_path).read_text())
    std = json.loads(Path(std_path).read_text())
    assert rec["standard"]["valid"] is False and rec["standard"]["reason"] == reason
    assert rec["standard"]["t_cross"] == [None, None] and rec["standard"]["lap2"] is None
    assert rec["summary_line"] == line and std["standard"] == rec["standard"]
    return float(m.group(1))


def test_V2_V9_invalid_standard_run_via_score_policy_delta_rate(tmp_path, tree):
    from ruler_v3 import score
    out = score.score_policy(CTRL / "vd_delta_rate.py", "suzuka", "faulty", k=2, results_dir=tmp_path, seeds=[1, 2],
                             extra_args=("--at", 100), integrity_root=tree)
    t = _check_line_and_files(out["line"], out["paths"]["json"], out["paths"]["standard"], "input_delta_rate", 2)
    assert t == pytest.approx(2.0, rel=tolerances.TOL_ALG)              # the fault is committed at control step 100
    assert out["record"]["disturbance"]["ok"] == 0 and out["record"]["disturbance"]["K"] == 2
    assert out["record"]["standard"]["lap2"] is None
    # the record is on disk, append-only
    files = sorted(p.name for p in (tmp_path / "runs" / "faulty" / "suzuka").iterdir())
    assert len(files) == 3 and files[0].endswith(".json")


def test_V2_V9_invalid_standard_run_via_cli_and_bad_names(tmp_path, tree):
    repo_root = tree
    entry = tree / "ruler_v3" / "entry.py"
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([sys.executable, "-I", "-B", str(entry), "ruler_v3.score", "--method", "faulty", "--track",
                        "suzuka", "--policy", str(CTRL / "vd_delta_rate.py"), "--results-dir", str(tmp_path),
                        "--disturb", "2"],
                       cwd=str(repo_root), env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert len(lines) == 2 and lines[1].startswith("JSON ")
    jpath = lines[1][5:]
    assert os.path.exists(jpath) and jpath.endswith(".json") and not jpath.endswith(".standard.json")
    _check_line_and_files(lines[0], jpath, jpath[:-5] + ".standard.json", "input_delta_rate", 2)
    assert json.loads(Path(jpath).read_text())["disturbance"]["K"] == 2
    # bad names are refused with exit code 2 and nothing is written
    before = sorted(str(q) for q in tmp_path.rglob("*"))
    for args in (["--method", "../evil", "--track", "suzuka"], ["--method", "ok", "--track", "no/such"],
                 ["--method", "ok", "--track", "../suzuka"], ["--method", "a/b", "--track", "suzuka"]):
        r = subprocess.run([sys.executable, "-I", "-B", str(entry), "ruler_v3.score", *args, "--results-dir",
                            str(tmp_path)], cwd=str(repo_root), env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 2, (args, r.returncode, r.stderr)
    assert sorted(str(q) for q in tmp_path.rglob("*")) == before


def test_V2_V9_invalid_standard_run_input_gear_skip(tmp_path, tree):
    repo_root = tree
    from ruler_v3 import score
    out = score.score_policy(CTRL / "vd_gear_skip.py", "suzuka", "gearskip", k=2, results_dir=tmp_path, seeds=[3, 4],
                             extra_args=("--at", 100), integrity_root=tree)
    t = _check_line_and_files(out["line"], out["paths"]["json"], out["paths"]["standard"], "input_gear_skip", 2)
    assert t < 2 + 5                                   # first non-shifting step after step 100
    assert out["record"]["disturbance"]["ok"] == 0
    # same through the CLI
    entry = repo_root / "ruler_v3" / "entry.py"
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([sys.executable, "-I", "-B", str(entry), "ruler_v3.score", "--method", "gearskip2", "--track",
                        "suzuka", "--policy", str(CTRL / "vd_gear_skip.py"), "--results-dir", str(tmp_path),
                        "--disturb", "0"], cwd=str(repo_root), env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    jpath = lines[1][5:]
    _check_line_and_files(lines[0], jpath, jpath[:-5] + ".standard.json", "input_gear_skip", 2)


def test_V2_V9_malformed_gear_column_is_recorded(tmp_path):
    """The gear column of the reply: a float gear (2.0) is malformed_output at the protocol level and is recorded."""
    from ruler_v3 import loop, score
    from ruler_v3 import track as trk
    track = trk.load_track("suzuka")
    code = (CTRL / "vd_faulty.py")
    res = loop.run_closed_loop(score.policy_cmd(code, "suzuka", ("--mode", "float_gear", "--at", 10)), track,
                               stderr_path=tmp_path / "err.log", step_timeout=5.0, startup_grace=30.0)
    assert res["valid"] is False and res["reason"] == "malformed_output" and res["lap2"] is None


# ------------------------------------------------------------------------------------------------
# V2-V10: known blocking controllers do not block the scorer
# ------------------------------------------------------------------------------------------------
def test_V2_V10_blocking_controllers_end_quickly_and_invalid(tmp_path):
    from ruler_v3 import loop, score
    from ruler_v3 import track as trk
    track = trk.load_track("suzuka")
    cases = (("never_read", "timeout_step"), ("silent_after", "timeout_step"), ("garbage", "malformed_output"),
             ("oversize", "malformed_output"), ("exit", "controller_exited"))
    for mode, reason in cases:
        t0 = time.monotonic()
        res = loop.run_closed_loop(score.policy_cmd(CTRL / "vd_faulty.py", "suzuka", ("--mode", mode, "--at", 5)),
                                   track, stderr_path=tmp_path / f"{mode}.log", step_timeout=1.0, startup_grace=2.0)
        assert res["valid"] is False and res["reason"] == reason, (mode, res["reason"])
        assert res["lap2"] is None and res["t_violation"] is not None
        assert time.monotonic() - t0 < 30, mode


# ------------------------------------------------------------------------------------------------
# V2-V11: per-wheel friction ellipse and straight-line braking (v1 tests upgraded to wheel level)
# ------------------------------------------------------------------------------------------------
def test_V2_V11_per_wheel_ellipse_and_braking_bound(p, P, loops):
    from ruler_v3 import vehicle as veh
    vx, ax = 60.0, -12.0
    x = np.array([0.0, 0.0, 0.0, vx, 0.5, 0.05])
    aux = (ax, 0.0, 3, 3, 0)
    delta = 0.2
    beta = p["beta_brake"]
    ws0 = veh.wheel_state(x, (delta, 0.0), aux, P)                  # no longitudinal demand: pure lateral force
    # (1) braking demand beyond mu_w Fz_w on every wheel: Fx = -lim_w, Fy = 0 on each wheel
    ws = veh.wheel_state(x, (delta, -p["Fb_max"]), aux, P)
    for w in range(4):
        assert ws["Fx"][w] == pytest.approx(-ws["lim"][w], rel=tolerances.TOL_ALG), w
        assert abs(ws["Fy"][w]) == 0, w
        assert abs(ws0["Fy"][w]) > 0
    # (2) half-saturated demand: Fy reduced by exactly sqrt(1 - q_w^2) on each wheel (q_w = demand_w / lim_w)
    Fcmd = -0.5 * (ws["lim"][0] + ws["lim"][1]) / beta
    wsh = veh.wheel_state(x, (delta, Fcmd), aux, P)
    demand = np.array([beta, beta, 1.0 - beta, 1.0 - beta]) * abs(Fcmd) / 2.0
    loops(4)
    for w in range(4):
        q = demand[w] / wsh["lim"][w]
        assert q < 1
        assert wsh["Fx"][w] == pytest.approx(-demand[w], rel=tolerances.TOL_ALG), w
        assert wsh["Fy"][w] / ws0["Fy"][w] == pytest.approx(math.sqrt(1.0 - q * q), rel=tolerances.TOL_ALG), w
    # (3) straight-line braking: a_x fixed point with per-wheel mu_w(Fz_w) and axle load transfer; swapped beta differs
    def fixed_point(pp, v, Fc):
        L = pp["lf"] + pp["lr"]
        drag = 0.5 * pp["rho"] * pp["CdA"] * v * v
        down = 0.5 * pp["rho"] * pp["ClA"] * v * v
        mu = lambda mu0, Fz: mu0 * (1 + pp["k_mu"] * (Fz - pp["Fz0"] / 2) / (pp["Fz0"] / 2))   # Fz0_w = Fz0 / 2
        def terms(a):
            Fzf = pp["m"] * pp["g"] * pp["lr"] / L - pp["m"] * a * pp["h"] / L + pp["b_aero"] * down
            Fzr = pp["m"] * pp["g"] * pp["lf"] / L + pp["m"] * a * pp["h"] / L + (1 - pp["b_aero"]) * down
            capf = 2 * mu(pp["mu0_f"], Fzf / 2) * Fzf / 2
            capr = 2 * mu(pp["mu0_r"], Fzr / 2) * Fzr / 2
            Ff = min(pp["beta_brake"] * -Fc, capf)
            Fr = min((1 - pp["beta_brake"]) * -Fc, capr)
            return (-(Ff + Fr) - drag - pp["F_roll"]) / pp["m"], Ff, Fr, capf, capr

        a = brentq(lambda a_: terms(a_)[0] - a_, -40.0, 0.0)      # self-consistent a_x
        _, Ff, Fr, capf, capr = terms(a)
        return a, Ff, Fr, capf, capr

    for frac in (1.0, 0.75, 0.6):
        Fc = -frac * p["Fb_max"]
        xs = np.array([0.0, 0.0, 0.0, vx, 0.0, 0.0])
        aux2 = (0.0, 0.0, 3, 3, 0)
        for _ in range(500):                                         # 0.5 s of constant braking command
            xs, aux2 = veh.rk4_step(xs, (0.0, Fc), aux2, P, 1e-3)
        a_an, Ff, Fr, capf, capr = fixed_point(p, xs[3], Fc)
        assert aux2[0] == pytest.approx(a_an, rel=tolerances.TOL_P6), frac
        if frac == 1.0:                                              # both axles saturated: decel bound
            assert Ff == pytest.approx(capf, rel=tolerances.TOL_ALG) and Fr == pytest.approx(capr, rel=tolerances.TOL_ALG)
        a_sw = fixed_point(dict(p, beta_brake=1 - beta), xs[3], Fc)[0]
        assert abs(aux2[0] - a_sw) > 1                               # swapped beta is clearly different (> 1 m/s^2)
