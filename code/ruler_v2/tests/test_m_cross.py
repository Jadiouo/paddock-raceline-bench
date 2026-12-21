"""V2-M4 (crossing detection) and V2-M5 (windowed projection never jumps) on the 25 real tracks and the four
synthetic tracks of T.5.4.  Synthetic tracks are written and built in a pytest tmp directory."""
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial import cKDTree

from ruler_v2 import params as prm
from ruler_v2 import track as trk
from ruler_v2.tests import pinned_tracks, synth_tracks, tolerances

NAMES = list(pinned_tracks.NAMES)
PIN = pinned_tracks.BY_NAME
SYNTH_COUNT = {"FIG8": 1, "TREFOIL": 3, "LIMACON": 1, "OVAL": 0}      # T.5.4 table
SUZUKA_S = (2545.8, 4923.5)                                           # T.5.1 finding 1
_TRACKS = {}


def _kappa_kin():
    p = prm.load_params()
    return trk.kappa_kin_from_params(float(p["delta_max"]), float(p["lf"]) + float(p["lr"]))


@pytest.fixture(scope="session")
def synth(tmp_path_factory):
    d = tmp_path_factory.mktemp("synth_tracks")
    out = {}
    for name in synth_tracks.NAMES:
        synth_tracks.write_raw(name, d)
        trk.build_track(name, d, _kappa_kin())
        out[name] = trk.load_track(name, d)
    return out


def _real(name):
    if name not in _TRACKS:
        _TRACKS[name] = trk.load_track(name)
    return _TRACKS[name]


# ------------------------------------------------------------------------------------------- independent brute force
def brute_crossings(t):
    """True crossings of the closed centerline polyline between segments whose arc gap is >= 100 m (cyclic).
    Independent of track.crossings_xy: candidate pairs from a KD-tree on segment midpoints, orientation test
    (strict on one end), intersection point from the parametric solution, greedy clustering of neighbours."""
    N = t.N
    ds = t.length / N
    P = np.stack([t.x, t.y], axis=1)
    Q = np.roll(P, -1, axis=0)
    mid = 0.5 * (P + Q)
    tree = cKDTree(mid)
    pairs = tree.query_pairs(2.0 * ds + 1e-6, output_type="ndarray")
    out = []
    hits = []
    for i, j in pairs:
        i, j = (int(i), int(j)) if i < j else (int(j), int(i))
        gap = min(j - i, N - (j - i))
        if gap * ds < 100:
            continue
        a, b, c, d = P[i], Q[i], P[j], Q[j]
        r = b - a
        q = d - c
        den = r[0] * q[1] - r[1] * q[0]
        if den == 0.0:
            continue
        w = c - a
        tt = (w[0] * q[1] - w[1] * q[0]) / den
        uu = (w[0] * r[1] - w[1] * r[0]) / den
        if 0.0 <= tt < 1.0 and 0.0 <= uu < 1.0:
            hits.append((i, j, tt, uu))
    hits.sort()
    for h in hits:
        for c in out:
            di = min(abs(h[0] - c[0][0]), N - abs(h[0] - c[0][0]))
            dj = min(abs(h[1] - c[0][1]), N - abs(h[1] - c[0][1]))
            if di < 10 and dj < 10:
                c.append(h)
                break
        else:
            out.append([h])
    res = []
    for c in out:
        i, j, tt, uu = c[0]
        sa, sb = (i + tt) * ds, (j + uu) * ds
        res.append((min(sa, sb), max(sa, sb)))
    return sorted(res)


# ---------------------------------------------------------------------------------------------------------- V2-M4
@pytest.mark.parametrize("name", NAMES)
def test_V2_M4_real_track_crossings(name):
    t = _real(name)
    found = trk.crossings(t)
    brute = brute_crossings(t)
    assert len(found) == PIN[name]["crossings"]
    assert len(brute) == len(found)
    for c, (sa, sb) in zip(found, brute):
        assert abs(c["s_a"] - sa) <= tolerances.TOL_M_X
        assert abs(c["s_b"] - sb) <= tolerances.TOL_M_X


def test_V2_M4_suzuka_crossing_position():
    c = trk.crossings(_real("suzuka"))
    assert len(c) == 1
    assert abs(c[0]["s_a"] - SUZUKA_S[0]) <= tolerances.TOL_M_X
    assert abs(c[0]["s_b"] - SUZUKA_S[1]) <= tolerances.TOL_M_X


@pytest.mark.parametrize("name", list(synth_tracks.NAMES))
def test_V2_M4_synthetic_crossings(name, synth):
    t = synth[name]
    found = trk.crossings(t)
    analytic = np.array(synth_tracks.CROSSINGS[name]).reshape(-1, 2)
    assert len(found) == SYNTH_COUNT[name]
    assert len(analytic) == SYNTH_COUNT[name]
    assert len(brute_crossings(t)) == SYNTH_COUNT[name]
    used = set()
    for c in found:
        xa, ya, _ = t.pose(c["s_a"])
        xb, yb, _ = t.pose(c["s_b"])
        assert math.hypot(xa - xb, ya - yb) <= tolerances.TOL_M_X
        da = np.hypot(analytic[:, 0] - xa, analytic[:, 1] - ya)
        db = np.hypot(analytic[:, 0] - xb, analytic[:, 1] - yb)
        k = int(np.argmin(da))
        assert da[k] <= tolerances.TOL_M_X
        assert db[k] <= tolerances.TOL_M_X
        used.add(k)
    assert len(used) == SYNTH_COUNT[name]          # every analytic crossing detected exactly once
    if name == "FIG8":
        # (e) the analytic crossing lies 0.7 m before the start line: the second branch is the closing segment
        assert t.length - found[0]["s_b"] <= tolerances.TOL_M_X
        assert found[0]["s_a"] > t.length / 4


# ---------------------------------------------------------------------------------------------------------- V2-M5
def walk_errors(t, s_true, offset):
    """Walk the windowed projection along the centerline (+ lateral offset); returns (max |s_unw - s_true|,
    max |n - offset|, number of edge flags)."""
    ds_err = 0.0
    n_err = 0.0
    edges = 0
    s_prev = float(s_true[0])
    for s in s_true:
        x, y, th = t.pose(float(s))
        X = x - offset * math.sin(th)
        Y = y + offset * math.cos(th)
        r = t.project(X, Y, th, s_prev)
        s_prev = r["s_unw"]
        ds_err = max(ds_err, abs(r["s_unw"] - float(s)))
        n_err = max(n_err, abs(r["n"] - offset))
        edges += int(r["edge"] != 0)
    return ds_err, n_err, edges


@pytest.mark.parametrize("name", NAMES)
def test_V2_M5_projection_does_not_jump(name, synth):
    t = _real(name)
    s_true = np.arange(0.0, 2.0 * t.length, 0.5)
    for off in (-1, 0, 1):
        ds_err, n_err, edges = walk_errors(t, s_true, float(off))
        print(f"M5 {name} n={off:+d}: max|ds|={ds_err:.2e} m max|dn|={n_err:.2e} m edge={edges}")
        assert ds_err < tolerances.TOL_M_S
        assert n_err < tolerances.TOL_M_S
        assert edges == 0
    if name == "suzuka":
        # (b) crossing neighbourhoods of Suzuka and the three synthetic tracks with crossings, both branches,
        # lateral offsets -3, 0, +3 m, 120 m around each crossing (the V2-T4a walk)
        cases = [(t, trk.crossings(t))] + [(synth[k], trk.crossings(synth[k])) for k in ("FIG8", "TREFOIL", "LIMACON")]
        for tr, crs in cases:
            assert len(crs) >= 1
            for c in crs:
                for s_c in (c["s_a"], c["s_b"]):
                    seg = np.arange(s_c - 60.0, s_c + 60.0 + 1e-9, 0.5)
                    for off in (-3, 0, 3):
                        ds_err, n_err, edges = walk_errors(tr, seg, float(off))
                        assert ds_err < tolerances.TOL_M_S
                        assert n_err < tolerances.TOL_M_S
                        assert edges == 0
