"""Deformed copies of raw track files (SDD_v2 T.7.2 V2-R1(c), V2-R2 C13/C14).

Pure numpy / scipy, no repo imports.  Every deformation is deterministic: the random draws come from
`numpy.random.default_rng(seed)` with a seed derived from (track, kind) by `seed_for`.

Kinds (R1(c) tests all of VARIANTS on every track):
    rotate_translate  random rotation (0..2pi) and translation (+-1000 m)
    start_shift       the closed polyline starts at another point
    reverse           reversed driving direction (left / right widths swap)
    scale             all coordinates x 1.01
    resample3 / 7     periodic cubic spline resampled to ~3 m / ~7 m spacing
    noise_before      Gaussian noise sigma = 0.05 m added to the raw points, THEN resampled to 3 m
    noise_after       resampled to 3 m, THEN noise sigma = 0.05 m added to the points
    combo             rotation + translation + start shift + reversal + resampling to 7 m (R2 C13)
    combo_noise02     combo with sigma = 0.2 m noise added after the resampling (R2 C13b, outside the guarantee)
    half              the first half of the polyline only (R2 C14)
"""
import zlib
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

VARIANTS = ("rotate_translate", "start_shift", "reverse", "scale", "resample3", "resample7", "noise_before",
            "noise_after")
SIGMA = 0.05
HEADER = "# x_m,y_m,w_tr_right_m,w_tr_left_m"


def load_raw(path):
    """-> (xy (n,2), w_right (n,), w_left (n,)) from a raw.csv."""
    d = np.loadtxt(path, delimiter=",", comments="#")
    return d[:, :2].copy(), d[:, 2].copy(), d[:, 3].copy()


def write_raw(path, xy, w_right, w_left):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [HEADER] + [f"{a:.6f},{b:.6f},{c:.3f},{d:.3f}" for (a, b), c, d in zip(xy, w_right, w_left)]
    path.write_text("\n".join(lines) + "\n")


def seed_for(track, kind):
    return zlib.crc32(f"{track}:{kind}".encode()) & 0x7FFFFFFF


def resample(xy, w_right, w_left, spacing):
    """Periodic cubic spline in chord-length parameter, equally spaced in that parameter (~`spacing` m)."""
    P = np.vstack([xy, xy[:1]])
    chord = np.hypot(*np.diff(P, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    cs = CubicSpline(u, P, bc_type="periodic")
    n = int(round(u[-1] / spacing))
    uu = np.linspace(0.0, u[-1], n, endpoint=False)
    W = np.column_stack([w_right, w_left])
    Wc = np.vstack([W, W[:1]])
    wi = np.column_stack([np.interp(uu, u, Wc[:, 0]), np.interp(uu, u, Wc[:, 1])])
    return cs(uu), wi[:, 0], wi[:, 1]


def _rot_trans(xy, rng):
    a = rng.uniform(0.0, 2.0 * np.pi)
    c, s = np.cos(a), np.sin(a)
    R = np.array([[c, -s], [s, c]])
    t = rng.uniform(-1000.0, 1000.0, 2)
    return xy @ R.T + t


def deform(xy, w_right, w_left, kind, seed):
    """Return the deformed (xy, w_right, w_left)."""
    rng = np.random.default_rng(seed)
    xy, wr, wl = xy.copy(), w_right.copy(), w_left.copy()
    if kind == "rotate_translate":
        return _rot_trans(xy, rng), wr, wl
    if kind == "start_shift":
        k = int(rng.integers(1, len(xy)))
        return np.roll(xy, -k, axis=0), np.roll(wr, -k), np.roll(wl, -k)
    if kind == "reverse":
        return xy[::-1].copy(), wl[::-1].copy(), wr[::-1].copy()
    if kind == "scale":
        return xy * 1.01, wr, wl
    if kind == "resample3":
        return resample(xy, wr, wl, 3.0)
    if kind == "resample7":
        return resample(xy, wr, wl, 7.0)
    if kind == "noise_before":
        xy = xy + rng.normal(0.0, SIGMA, xy.shape)
        return resample(xy, wr, wl, 3.0)
    if kind == "noise_after":
        xy, wr, wl = resample(xy, wr, wl, 3.0)
        return xy + rng.normal(0.0, SIGMA, xy.shape), wr, wl
    if kind in ("combo", "combo_noise02"):
        xy = _rot_trans(xy, rng)
        k = int(rng.integers(1, len(xy)))
        xy, wr, wl = np.roll(xy, -k, axis=0), np.roll(wr, -k), np.roll(wl, -k)
        xy, wr, wl = xy[::-1].copy(), wl[::-1].copy(), wr[::-1].copy()
        xy, wr, wl = resample(xy, wr, wl, 7.0)
        if kind == "combo_noise02":
            xy = xy + rng.normal(0.0, 0.2, xy.shape)
        return xy, wr, wl
    if kind == "half":
        h = len(xy) // 2
        return xy[:h].copy(), wr[:h].copy(), wl[:h].copy()
    raise ValueError(f"unknown deformation {kind}")


def write_variant(src_raw, dst_raw, track, kind):
    """raw.csv of `track` -> deformed raw.csv at dst_raw (seeded by (track, kind))."""
    xy, wr, wl = load_raw(src_raw)
    xy, wr, wl = deform(xy, wr, wl, kind, seed_for(track, kind))
    write_raw(dst_raw, xy, wr, wl)
    return len(xy)
