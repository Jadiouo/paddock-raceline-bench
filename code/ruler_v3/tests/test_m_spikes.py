"""V2-M11 (SDD_v2 T.5.5, T.5.6): curvature-spike detection and cleaning.  The detection of T.5.6 steps 1-5 is
re-implemented here independently of `ruler_v3.track` and compared with the pinned region table of T.5.1 finding 2
(r4) and with the implementation; the cleaned file `curvature_clean.npz` is checked against the T.5.6 step-6
properties.  Synthetic stadium tracks are built in a pytest tmp directory."""
import math
from pathlib import Path

import numpy as np
import pytest

from ruler_v3 import params as prm
from ruler_v3 import track as trk
from ruler_v3.tests import pinned_tracks, tolerances

ROOT = Path(__file__).resolve().parents[2]
TRACKS = ROOT / "data_v3" / "tracks"
NAMES = list(pinned_tracks.NAMES)

# T.5.1 finding 2 (r4): per track, regions in position order: (length in samples, ratio*100 or *1000, is_spike, ~s [m] or None)
#   ratio entries are (value, scale) with value = round(ratio * scale)
EXPECTED = {
    "melbourne": [(4, (125, 100), True, None)],
    "mexicocity": [(3, (126, 100), True, None)],
    "sochi": [(4, (126, 100), True, None)],
    "spa": [(3, (141, 100), True, None)],
    "spielberg": [(4, (131, 100), True, None)],
    "shanghai": [(1, (136, 100), True, 1579), (12, (1128, 1000), False, 4802), (2, (122, 100), True, 5181)],
    "yasmarina": [(3, None, True, None), (4, None, True, None), (3, None, True, None), (2, (1177, 1000), False, 3909),
                  (4, None, True, None), (3, None, True, None), (1, None, True, None)],
    "sakhir": [(1, (116, 100), False, None)],
}
SPIKE_TRACKS = {"melbourne", "mexicocity", "shanghai", "sochi", "spa", "spielberg", "yasmarina"}


def kappa_kin():
    p = prm.load_params()
    return math.tan(float(p["delta_max"])) / (float(p["lf"]) + float(p["lr"]))


# ---------------------------------------------------------------------------------- independent T.5.6 detection
def raw_kappa(raw_csv, length):
    P = np.loadtxt(raw_csv, delimiter=",", comments="#")[:, :2]
    A, B = P - np.roll(P, 1, axis=0), np.roll(P, -1, axis=0) - P
    C = A + B
    cross = np.abs(A[:, 0] * C[:, 1] - A[:, 1] * C[:, 0])
    kr = 2.0 * cross / (np.hypot(*A.T) * np.hypot(*B.T) * np.hypot(*C.T))
    chord = np.hypot(*B.T)
    pos = np.concatenate([[0.0], np.cumsum(chord)])[:-1] * (length / chord.sum())
    return kr, pos


def detect(kappa, s, kr, rpos, kin, length):
    """Regions of T.5.6 steps 3-5.  Returns list of dict(n, ratio, spike, s_peak, env, runs=[(first, n)])."""
    N = len(kappa)
    ds = length / N
    hit = np.abs(kappa) >= kin
    if not hit.any():
        return []
    off = int(np.argmin(hit))                      # rotate so that sample 0 is not a hit
    idx = np.flatnonzero(np.roll(hit, -off))
    groups = [[int(idx[0])]]
    for i in idx[1:]:
        if int(i) - groups[-1][-1] - 1 <= 2:
            groups[-1].append(int(i))
        else:
            groups.append([int(i)])
    if len(groups) > 1 and groups[0][0] + N - groups[-1][-1] - 1 <= 2:        # gap across the cut: one run
        groups[0] = [g - N for g in groups.pop()] + groups[0]
    runs = []
    for g in groups:
        first, last = g[0], g[-1]
        ii = (np.arange(first, last + 1) + off) % N
        k = int(ii[np.argmax(np.abs(kappa[ii]))])
        sp = float(s[k])
        d = np.abs((rpos - sp + length / 2) % length - length / 2)
        env = float(kr[d <= 6].max())
        runs.append(dict(first=int(ii[0]), n=last - first + 1, peak=float(abs(kappa[k])), s_peak=sp, env=env))
    runs.sort(key=lambda r: r["s_peak"])
    regs = [[runs[0]]]
    for r in runs[1:]:
        if r["s_peak"] - regs[-1][-1]["s_peak"] <= 15:
            regs[-1].append(r)
        else:
            regs.append([r])
    if len(regs) > 1 and regs[0][0]["s_peak"] + length - regs[-1][-1]["s_peak"] <= 15:
        regs[0] = regs.pop() + regs[0]
    out = []
    for g in regs:
        n = sum(r["n"] for r in g)
        ratio = max(r["peak"] / r["env"] for r in g)
        out.append(dict(n=n, ratio=ratio, spike=bool(n * ds <= 6 and ratio * 5 > 6), s_peak=g[0]["s_peak"],
                        env=max(r["env"] for r in g), runs=g))
    out.sort(key=lambda r: r["s_peak"])
    return out


def regions_of(dir_, name):
    t = trk.load_track(name, dir_)
    kr, rpos = raw_kappa(Path(dir_) / name / "raw.csv", t.length)
    return t, kr, rpos, detect(t.kappa, t.s, kr, rpos, kappa_kin(), t.length)


# ---------------------------------------------------------------------------------------------------- V2-M11 (a)
def test_V2_M11_detection_matches_the_pinned_region_table(loops):
    loops(len(NAMES))
    with_spikes = set()
    for name in NAMES:
        t, kr, rpos, regs = regions_of(TRACKS, name)
        if any(r["spike"] for r in regs):
            with_spikes.add(name)
        exp = EXPECTED.get(name)
        if exp is None:
            assert not any(r["spike"] for r in regs), name
            continue
        assert len(regs) == len(exp), name
        for r, (n_s, ratio, spike, s_at) in zip(regs, exp):
            assert r["n"] == n_s, (name, r["s_peak"])
            assert r["spike"] is spike, (name, r["s_peak"], r["ratio"])
            if ratio is not None:
                assert round(r["ratio"] * ratio[1]) == ratio[0], (name, r["ratio"])
            elif spike:
                assert 122 <= round(r["ratio"] * 100) <= 140, (name, r["ratio"])
            if s_at is not None:
                assert abs(r["s_peak"] - s_at) < 100
        # the implementation finds the same regions (length, spike flag, peak position)
        impl = trk.detect_spikes(t.s, t.kappa, kr, rpos, kappa_kin())
        impl = sorted(impl, key=lambda g: g["runs"][0]["s_peak"])
        assert [(round(g["length"] / t.ds), g["spike"]) for g in impl] == [(r["n"], r["spike"]) for r in regs], name
    assert with_spikes == SPIKE_TRACKS


# ---------------------------------------------------------------------------------------------------- V2-M11 (b)
def components(mask):
    """connected True groups (cyclic) as index arrays in increasing cyclic order"""
    N = len(mask)
    if not mask.any():
        return []
    if mask.all():
        return [np.arange(N)]
    off = int(np.argmin(mask))
    m = np.roll(mask, -off)
    idx = np.flatnonzero(m)
    out = [[int(idx[0])]]
    for i in idx[1:]:
        if int(i) == out[-1][-1] + 1:
            out[-1].append(int(i))
        else:
            out.append([int(i)])
    return [(np.array(g) + off) % N for g in out]


def test_V2_M11_cleaned_curvature_properties(loops):
    loops(len(NAMES))
    for name in NAMES:
        t, kr, rpos, regs = regions_of(TRACKS, name)
        z = np.load(TRACKS / name / "curvature_clean.npz")
        kc, mask, sc = z["kappa_clean"], z["spike_mask"], z["s"]
        assert np.array_equal(sc, t.s)
        assert kc.shape == t.kappa.shape and mask.dtype == np.bool_
        spikes = [r for r in regs if r["spike"]]
        if name not in SPIKE_TRACKS:
            assert np.array_equal(kc, t.kappa) and not mask.any(), name       # bit-identical, no mask
            continue
        # outside the masks bit-identical
        assert np.array_equal(kc[~mask], t.kappa[~mask]), name
        comps = components(mask)
        assert len(comps) == len(spikes), name
        for comp in comps:
            pk = [r for r in spikes if any(int(q) in set(comp.tolist()) for q in
                  [int(np.argmin(np.abs(t.s - rn["s_peak"]))) for rn in r["runs"]])]
            assert len(pk) == 1, (name, comp[0])
            env = pk[0]["env"]
            inside = np.abs(kc[comp])
            assert np.max(inside) / env - 11 / 10 <= tolerances.TOL_ALG        # <= 1.1 * env up to rounding
            d = np.abs((rpos[:, None] - t.s[comp][None, :] + t.length / 2) % t.length - t.length / 2).min(axis=1)
            assert np.max(inside) / np.max(kr[d <= 6]) - 11 / 10 <= tolerances.TOL_ALG
            sg = np.sign(kc[comp])
            assert np.all(sg == sg[0]) and sg[0] != 0                         # (b') one sign over the mask
            assert abs(float(np.sum(kc[comp] - t.kappa[comp])) * t.ds) < tolerances.TOL_ALG   # (b'') net turn kept
        # real hairpins are untouched: no mask within +-6 m of their regions
        for r, (n_s, ratio, spike, s_at) in zip(regs, EXPECTED[name]):
            if not spike:
                near = np.abs((t.s - r["s_peak"] + t.length / 2) % t.length - t.length / 2) <= 6 + r["n"] * t.ds
                assert not np.any(mask & near), (name, r["s_peak"])


# ---------------------------------------------------------------------------------------------------- V2-M11 (c)
def stadium_raw(path, radius, bump=0.0):
    """Two 150 m straights and two half circles of radius `radius`; raw spacing ~5 m; width 4 m / 4 m.  The apex of
    the first half circle (a raw sample) is displaced radially by `bump` (positive = outward)."""
    ns = 30
    m = 2 * max(1, round(math.pi * radius / 10.0))
    pts = []
    for k in range(ns):
        pts.append((-75.0 + 150.0 * k / ns, -radius))
    for k in range(m):
        a = -math.pi / 2 + math.pi * k / m
        r = radius + (bump if k == m // 2 else 0.0)
        pts.append((75.0 + r * math.cos(a), r * math.sin(a)))
    for k in range(ns):
        pts.append((75.0 - 150.0 * k / ns, radius))
    for k in range(m):
        a = math.pi / 2 + math.pi * k / m
        pts.append((-75.0 + radius * math.cos(a), radius * math.sin(a)))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        fh.write("# x_m,y_m,w_tr_right_m,w_tr_left_m\n")
        for x, y in pts:
            fh.write(f"{x:.6f},{y:.6f},4.000,4.000\n")


def build_stadium(tmp, name, radius, bump):
    stadium_raw(tmp / name / "raw.csv", radius, bump)
    trk.build_track(name, tmp, kappa_kin())
    t, kr, rpos, regs = regions_of(tmp, name)
    z = np.load(tmp / name / "curvature_clean.npz")
    return t, regs, z["kappa_clean"], z["spike_mask"]


def test_V2_M11_synthetic_stadium_tracks(tmp_path, loops):
    loops(8)
    # (i) R = 7 m: real hairpins, two regions, none a spike, nothing cleaned
    t, regs, kc, mask = build_stadium(tmp_path, "r7", 7.0, 0.0)
    assert len(regs) == 2
    for r in regs:
        assert 6 < r["n"] * t.ds <= math.pi * 7
        assert r["spike"] is False
    assert not mask.any() and np.array_equal(kc, t.kappa)
    # (ii) R = 60 m and (iii) R = 200 m, 1.0 m radial displacement of the apex, inward and outward: one spike region
    for radius in (60.0, 200.0):
        for bump in (-1.0, 1.0):
            t, regs, kc, mask = build_stadium(tmp_path, f"r{int(radius)}b{int(bump)}", radius, bump)
            assert len(regs) == 1 and regs[0]["spike"] is True, (radius, bump)
            comp = np.flatnonzero(mask)
            assert len(comp) >= 1
            assert np.max(np.abs(kc[mask])) / regs[0]["env"] - 11 / 10 <= tolerances.TOL_ALG
            sg = np.sign(kc[mask])
            assert np.all(sg == sg[0]) and sg[0] != 0
            assert abs(float(np.sum(kc[mask] - t.kappa[mask])) * t.ds) < tolerances.TOL_ALG
            assert np.array_equal(kc[~mask], t.kappa[~mask])
    # R = 60 m, 0.3 m displacement, both directions: no region, no spike
    for bump in (-0.3, 0.3):
        t, regs, kc, mask = build_stadium(tmp_path, f"s60b{int(bump * 10)}", 60.0, bump)
        assert len(regs) == 0
        assert not mask.any()
