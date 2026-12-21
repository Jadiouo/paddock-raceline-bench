"""V3-W1 ... V3-W3 (SDD v3 s2.6, s3.8, D2; thresholds T-5, T-6).  The legal-width rule `margin = w_side - width/2 - |n| < 0 -> OFF_TRACK` is unchanged;
only the width DATA source can change (width_source).  No override exists in the P0 data (no independent width measurement was obtained)."""
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

import ruler_v3.params as p3
import ruler_v3.sim as s3
import ruler_v3.track as t3

ROOT = Path(__file__).resolve().parents[2]
T6 = json.load(open(ROOT / "docs" / "v3_thresholds.json"))["T-6"]


def stadium(wl=4.0, wr=3.0, L1=6000.0, R=200.0):
    """Closed 'stadium' centre line: two straights joined by semicircles; ds uniform; counter-clockwise (left-positive n)."""
    Ltot = 2 * L1 + 2 * math.pi * R
    N = int(round(Ltot))
    ds = Ltot / N
    s = np.arange(N) * ds
    x = np.empty(N)
    y = np.empty(N)
    th = np.empty(N)
    k = np.empty(N)
    for i, si in enumerate(s):
        if si < L1:
            x[i], y[i], th[i], k[i] = si, 0.0, 0.0, 0.0
        elif si < L1 + math.pi * R:
            a = (si - L1) / R
            x[i], y[i] = L1 + R * math.sin(a), R - R * math.cos(a)
            th[i], k[i] = a, 1.0 / R
        elif si < 2 * L1 + math.pi * R:
            u = si - L1 - math.pi * R
            x[i], y[i], th[i], k[i] = L1 - u, 2 * R, math.pi, 0.0
        else:
            a = (si - 2 * L1 - math.pi * R) / R
            x[i], y[i] = -R * math.sin(a), R + R * math.cos(a)
            th[i], k[i] = math.pi + a, 1.0 / R
    arrays = dict(s=s, x=x, y=y, theta=th, kappa=k, wL=np.full(N, wl), wR=np.full(N, wr))
    return t3.Track("stadium", arrays, {"length_m": Ltot}), ds


def first_step(track, n0, over=None):
    p = p3.load_params(dict({"flat": True}, **(over or {})))
    sim = s3.Simulator(track, p, disturb={"n_start": n0})
    sim.step(0.0, 0.0, sim.gear0)
    return sim


@pytest.mark.parametrize("side,n_sign", [("L", +1.0), ("R", -1.0)])
def test_V3_W2_margin_on_straight_matches_analytic(side, n_sign):
    tr, ds = stadium(wl=4.0, wr=3.0)
    hw = 0.5 * p3.load_params()["width"]
    w = 4.0 if side == "L" else 3.0
    inside = first_step(tr, n_sign * (w - hw - 0.25))
    assert inside.valid and not inside.finished
    mm = inside.result()["min_margin"]
    assert abs(mm - 0.25) <= T6["W2_tol_m"]
    # beyond the boundary: OFF_TRACK at the FIRST 1 ms sub-step (margin < 0)
    out = first_step(tr, n_sign * (w - hw + 0.001))
    r = out.result()
    assert out.valid is False and r["reason"] == "off_track" and r["t_violation"] == pytest.approx(0.001, abs=1e-12)
    assert abs(r["min_margin"] - (-0.001)) <= T6["W2_tol_m"]


def test_V3_W1_tumftm_source_is_the_v2_data_bytes():
    for name in ("austin", "zandvoort", "sochi"):
        tr = t3.load_track(name)
        sim = s3.Simulator(tr, p3.load_params({"width_source": "tumftm", "flat": True}))
        assert sim.track.wL.tobytes() == tr.wL.tobytes() and sim.track.wR.tobytes() == tr.wR.tobytes()
        pd = np.load(ROOT / "data_v3" / "tracks" / name / "processed.npz")
        assert sim.track.wL.tobytes() == pd["wL"].tobytes() and sim.track.wR.tobytes() == pd["wR"].tobytes()
        if (ROOT / "data_v2").is_dir():                                  # the frozen v2 data (not linked into the mutation copies)
            p2 = np.load(ROOT / "data_v2" / "tracks" / name / "processed.npz")
            assert sim.track.wL.tobytes() == p2["wL"].tobytes() and sim.track.wR.tobytes() == p2["wR"].tobytes()
        # no override in the P0 data: wL3/wR3 are byte copies of the TUMFTM widths, so 'override' is bit-identical too
        simo = s3.Simulator(tr, p3.load_params({"width_source": "override", "flat": True}))
        assert simo.track.wL.tobytes() == tr.wL.tobytes() and simo.track.wR.tobytes() == tr.wR.tobytes()


def test_V3_W1_override_without_data_raises_and_override_is_used():
    tr = t3.load_track("silverstone")
    tr.elev = None
    with pytest.raises(ValueError):
        s3.Simulator(tr, p3.load_params({"width_source": "override", "flat": True}))
    tr = t3.load_track("silverstone")
    tr.elev = dict(tr.elev)
    wl3 = tr.wL + 1.0
    tr.elev["wL3"] = wl3
    simt = s3.Simulator(tr, p3.load_params({"width_source": "tumftm", "flat": True}))
    simo = s3.Simulator(tr, p3.load_params({"width_source": "override", "flat": True}))
    assert simt.track.wL.tobytes() == tr.wL.tobytes() and simo.track.wL.tobytes() == wl3.tobytes()
    assert simo.track.wR.tobytes() == tr.wR.tobytes()                   # untouched side stays TUMFTM
    wr3 = tr.wR - 0.5
    tr.elev["wR3"] = wr3                                                 # the right side is overridden independently
    simo2 = s3.Simulator(tr, p3.load_params({"width_source": "override", "flat": True}))
    assert simo2.track.wR.tobytes() == wr3.tobytes() and simo2.track.wL.tobytes() == wl3.tobytes()
    simt2 = s3.Simulator(tr, p3.load_params({"width_source": "tumftm", "flat": True}))
    assert simt2.track.wR.tobytes() == tr.wR.tobytes()                  # tumftm source ignores wR3


def test_V3_W3_override_machinery_transition_rules():
    spec = importlib.util.spec_from_file_location("p0_width", ROOT / "scripts" / "v3" / "p0_width.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    r = m.selftest()
    assert r["ok"] is True and r["ramp_for_0p8_m"] >= 50.0 - 1e-9 and r["max_slope"] <= 0.04 + 1e-3
