"""V2-M1, M2, M3, M8, M9, M10 (SDD_v2 T.5.5): track data, preprocessing invariants, reproducibility, split, no hard-coded
track names, track-band overlap.  Pure CPU; every write goes to a pytest tmp directory."""
import ast
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

from ruler_v3 import track as trk
from ruler_v3.tests import pinned_tracks, tolerances

ROOT = Path(__file__).resolve().parents[2]
TRACKS = ROOT / "data_v3" / "tracks"
NAMES = list(pinned_tracks.NAMES)
PIN = pinned_tracks.BY_NAME
UPSTREAM_COMMIT = "e59595d1f3573b30d1ded6a08984935b957688e0"

# T.5.2 literal (the split is a rule of the ruler; written here independently of harness_v3/splits.py)
SPLIT_TEST = {"suzuka", "monza", "budapest", "spa"}
SPLIT_VAL = {"ims", "norisring", "silverstone", "moscowraceway"}
SPLIT_TRAIN = {"austin", "brandshatch", "catalunya", "hockenheim", "melbourne", "mexicocity", "montreal", "nuerburgring",
               "oschersleben", "sakhir", "saopaulo", "sepang", "shanghai", "sochi", "spielberg", "yasmarina", "zandvoort"}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------------------------------------------------- V2-M1
@pytest.mark.parametrize("name", NAMES)
def test_V2_M1_raw_data_intact(name):
    d = TRACKS / name
    full = _sha(d / "raw.csv")
    meta = json.loads((d / "meta.json").read_text())
    assert full[:16] == PIN[name]["sha16"]
    assert full == meta["raw_sha256"]
    assert meta["n_raw"] == PIN[name]["n_raw"]
    assert UPSTREAM_COMMIT in (d / "SOURCE.md").read_text()
    lic = d / "LICENSE"
    assert lic.is_file() and lic.stat().st_size > 0


# ---------------------------------------------------------------------------------------------------------- V2-M2
def _wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _gl(fun, a, b, n=16):
    """vectorised Gauss-Legendre integral of fun over [a_k, b_k] (rows), fun maps u -> values."""
    xg, wg = np.polynomial.legendre.leggauss(n)
    mid = 0.5 * (a + b)[:, None]
    half = 0.5 * (b - a)[:, None]
    uu = mid + half * xg[None, :]
    return (fun(uu.ravel()).reshape(uu.shape) * wg[None, :]).sum(axis=1) * half[:, 0]


def _spline_u_of_s(raw_path, s):
    """Independent rebuild of the periodic cubic spline r(u) (u = cumulative chord) of §4.1.1 and Newton inversion
    s_i -> u_i.  Returns (cs, knots u, u_i, L)."""
    raw = np.loadtxt(raw_path, delimiter=",", comments="#")
    pts = raw[:, :2]
    chord = np.hypot(*(np.roll(pts, -1, axis=0) - pts).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    cs = CubicSpline(u, np.vstack([pts, pts[:1]]), bc_type="periodic")
    speed = lambda uu: np.hypot(*cs(uu, 1).T)
    seg = _gl(speed, u[:-1], u[1:])
    S = np.concatenate([[0.0], np.cumsum(seg)])
    k = np.clip(np.searchsorted(S, s, side="right") - 1, 0, len(pts) - 1)
    uk = u[k]
    uq = uk + (s - S[k]) * (chord[k] / seg[k])
    for _ in range(8):
        a = S[k] + _gl(speed, uk, uq)
        uq = uq - (a - s) / speed(uq)
    return cs, u, uq, float(S[-1])


@pytest.mark.parametrize("name", NAMES)
def test_V2_M2_preprocessing_invariants(name):
    t = trk.load_track(name)
    pin = PIN[name]
    N = t.N
    ds = float(t.s[1] - t.s[0])
    # (i) spacing incl. the closing segment
    gap = np.hypot(np.roll(t.x, -1) - t.x, np.roll(t.y, -1) - t.y)
    assert np.max(gap) - 1 <= tolerances.TOL_ALG
    # (ii) uniform arc spacing, closed
    assert abs(t.length - N * ds) < tolerances.TOL_ALG
    assert N >= t.length
    assert np.max(np.abs(np.diff(t.s) - ds)) <= tolerances.TOL_ALG
    # (iii) (iv) pinned values (table resolution = tolerance)
    assert abs(t.length - pin["L"]) <= tolerances.TOL_M_L
    assert abs(float(np.min(t.wL + t.wR)) - pin["min_w"]) <= tolerances.TOL_M_W
    # (v) half the vehicle width + margin
    assert np.min(t.wL) > 2 and np.min(t.wR) > 2
    # (vii) finite
    for key in ("s", "x", "y", "theta", "kappa", "wL", "wR"):
        assert np.all(np.isfinite(getattr(t, key))), key
    # (vi) curvature vs heading change: independent rebuild of the spline from raw.csv
    cs, knots, ui, L_ind = _spline_u_of_s(TRACKS / name / "raw.csv", t.s)
    assert L_ind == pytest.approx(t.length, rel=tolerances.TOL_ALG)
    # (vi)(a) per sampling interval: integral of kappa(u)|r'(u)| du over the spline between u_i and u_{i+1}
    u_end = knots[-1]
    bounds = np.concatenate([ui, [u_end]])
    pieces = np.unique(np.concatenate([bounds, knots[1:-1]]))
    a, b = pieces[:-1], pieces[1:]
    dtheta_du = lambda uu: (lambda d1, d2: (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / (d1[:, 0] ** 2 + d1[:, 1] ** 2))(cs(uu, 1), cs(uu, 2))
    part = _gl(dtheta_du, a, b)
    which = np.clip(np.searchsorted(bounds, 0.5 * (a + b), side="right") - 1, 0, N - 1)
    integ = np.zeros(N)
    np.add.at(integ, which, part)
    dth = _wrap(np.roll(t.theta, -1) - t.theta)
    assert np.max(np.abs(dth - integ)) / ds < tolerances.TOL_M_HDG
    # (vi)(b) stored kappa, theta are the spline's values at u_i
    d1, d2 = cs(ui, 1), cs(ui, 2)
    k_ref = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(d1[:, 0], d1[:, 1]) ** 3
    th_ref = np.arctan2(d1[:, 1], d1[:, 0])
    assert np.max(np.abs(t.kappa - k_ref)) / np.max(np.abs(k_ref)) <= tolerances.TOL_ALG
    assert np.max(np.abs(_wrap(t.theta - th_ref))) <= tolerances.TOL_ALG


# ---------------------------------------------------------------------------------------------------------- V2-M3
def _kappa_kin():
    from ruler_v3 import params as prm
    p = prm.load_params()
    return trk.kappa_kin_from_params(float(p["delta_max"]), float(p["lf"]) + float(p["lr"]))


@pytest.mark.parametrize("name", NAMES)
def test_V2_M3_regeneration_is_bit_identical(name, tmp_path):
    work = tmp_path / "tracks"
    (work / name).mkdir(parents=True)
    (work / name / "raw.csv").write_bytes((TRACKS / name / "raw.csv").read_bytes())
    trk.build_track(name, work, _kappa_kin())
    for fn in ("processed.npz", "meta.json", "curvature_clean.npz"):
        assert (work / name / fn).read_bytes() == (TRACKS / name / fn).read_bytes(), fn
    if name in ("suzuka", "monza"):
        v1 = ROOT / "data" / "tracks" / name
        assert (v1 / "processed.npz").read_bytes() == (TRACKS / name / "processed.npz").read_bytes()
        assert (v1 / "raw.csv").read_bytes() == (TRACKS / name / "raw.csv").read_bytes()
    else:
        assert not (ROOT / "data" / "tracks" / name).exists()      # no v1 twin: the v1 clause applies to the two tracks only


# ---------------------------------------------------------------------------------------------------------- V2-M8
def test_V2_M8_split_is_the_specified_one():
    from harness_v3 import splits
    assert set(splits.TEST) == SPLIT_TEST
    assert set(splits.VAL) == SPLIT_VAL
    assert set(splits.TRAIN) == SPLIT_TRAIN
    groups = (set(splits.TRAIN), set(splits.VAL), set(splits.TEST))
    assert not (groups[0] & groups[1]) and not (groups[0] & groups[2]) and not (groups[1] & groups[2])
    dirs = {p.name for p in TRACKS.iterdir() if p.is_dir()}
    assert groups[0] | groups[1] | groups[2] == dirs == set(NAMES)
    assert len(dirs) == 25
    assert (len(groups[0]), len(groups[1]), len(groups[2])) == (17, 4, 4)
    assert {"suzuka", "monza"} <= set(splits.TEST)
    assert set(splits.TEST_PUBLIC) == {"suzuka", "monza"} and set(splits.TEST_FRESH) == {"budapest", "spa"}
    assert not (set(splits.TEST_PUBLIC) & set(splits.TEST_FRESH))
    assert set(splits.TEST_PUBLIC) | set(splits.TEST_FRESH) == set(splits.TEST)
    # (e) diversity of the test group (T.5.1 table)
    rows = [PIN[n] for n in sorted(splits.TEST)]
    assert any(r["crossings"] >= 1 for r in rows)
    assert any(r["vbar"] >= 50 for r in rows)
    assert any(r["min_w"] * 10 <= 77 for r in rows)
    assert any(r["L"] >= 6500 for r in rows)
    assert any(r["L"] <= 4400 and r["vbar"] <= 36 for r in rows)


# ---------------------------------------------------------------------------------------------------------- V2-M9
def _string_constants_outside_docstrings(tree):
    doc_ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                    and isinstance(first.value.value, str):
                doc_ids.add(id(first.value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_ids:
            yield n.lineno, n.value


def test_V2_M9_no_hard_coded_track_names():
    files = [f for f in (ROOT / "ruler_v3").rglob("*.py") if not ({"tests", "tests_v3"} & set(f.relative_to(ROOT / "ruler_v3").parts))]   # v3: tests_v3 is test code too
    files += [f for f in (ROOT / "harness_v3").rglob("*.py") if f.name != "splits.py"]
    mdir = ROOT / "methods_v2"
    if mdir.is_dir():
        files += [f for f in mdir.glob("*/*.py") if f.name in ("train.py", "policy.py")]
    assert len(files) >= 10
    hits = []
    for f in sorted(files):
        for lineno, val in _string_constants_outside_docstrings(ast.parse(f.read_text())):
            low = val.lower()
            hits += [f"{f.relative_to(ROOT)}:{lineno} contains {nm!r}" for nm in NAMES if nm in low]
    assert not hits, "; ".join(hits)


# ---------------------------------------------------------------------------------------------------------- V2-M10
def test_V2_M10_only_suzuka_has_overlapping_bands(loops):
    loops(len(NAMES))
    overlapping = set()
    for name in NAMES:
        t = trk.load_track(name)
        w = t.wL + t.wR
        pts = np.stack([t.x, t.y], axis=1)
        tree = cKDTree(pts)
        pairs = tree.query_pairs(float(np.max(w)), output_type="ndarray")
        i, j = pairs[:, 0], pairs[:, 1]
        sep = np.abs(t.s[i] - t.s[j])
        sep = np.minimum(sep, t.length - sep)
        d = np.hypot(t.x[i] - t.x[j], t.y[i] - t.y[j])
        bad = (sep >= 100) & (d < (w[i] + w[j]) / 2)
        if bad.any():
            overlapping.add(name)
        assert (name in overlapping) == (name == "suzuka")
    assert overlapping == {"suzuka"}
