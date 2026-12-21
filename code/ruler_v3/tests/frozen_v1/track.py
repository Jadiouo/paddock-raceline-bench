"""Track preprocessing and windowed Frenet projection (SDD §4.1).

Preprocessing (`python -m ruler.track --track <name>`):
  * raw TUMFTM centerline (x_m, y_m, w_tr_right_m, w_tr_left_m), closed loop
    implicit (last point does not repeat the first).
  * closed periodic cubic spline r(u) through the raw points, u = cumulative
    chord length (scipy CubicSpline, bc_type='periodic').
  * exact arc length via 8-point Gauss-Legendre per spline interval, then the
    spline is resampled at N = ceil(L / 1 m) points with uniform arc-length
    spacing ds = L/N <= 1 m (u(s) found by Newton on the arc-length function).
  * kappa(s) = (x'y'' - y'x'')/|r'|^3 (left-turn positive), theta(s) = tangent
    heading atan2(y', x').
  * widths: w_L(s), w_R(s) by LINEAR interpolation (periodic) of the raw
    widths in the chord parameter u, evaluated at u(s).  (No spline, so no
    overshoot; the raw widths are 5 m apart.)
  Output: data/tracks/<name>/processed.npz (deterministic bytes) and
  meta.json (length, N, ds, sha256 of raw.csv).

Frenet projection: ONLY a window [s_prev - 5 m, s_prev + 50 m] (wrapping at
s = L) is searched; there is no global nearest-point search anywhere in the
ruler (crossover bridge).  s is tracked UNWRAPPED (s_unw, grows past L), n is
left-positive, dpsi = wrap(heading - tangent heading) in (-pi, pi].
"""
import argparse
import hashlib
import json
import math
import zipfile

import numpy as np
from numpy.lib import format as npformat
from scipy.interpolate import CubicSpline

from . import DATA_DIR

WINDOW_BACK_M = 5.0
WINDOW_FWD_M = 50.0
NPZ_KEYS = ("s", "x", "y", "theta", "kappa", "wL", "wR")


# --------------------------------------------------------------------------
# preprocessing
# --------------------------------------------------------------------------
def _gl_arclength(cs, u0, u1):
    """Integral of |r'(u)| over [u0, u1] (vectorised, 8-pt Gauss-Legendre)."""
    xg, wg = np.polynomial.legendre.leggauss(8)
    mid = 0.5 * (u0 + u1)[:, None]
    half = 0.5 * (u1 - u0)[:, None]
    uu = mid + half * xg[None, :]
    d = cs(uu.ravel(), 1).reshape(uu.shape + (2,))
    sp = np.hypot(d[..., 0], d[..., 1])
    return (sp * wg[None, :]).sum(axis=1) * half[:, 0]


def preprocess(raw_path):
    raw = np.loadtxt(raw_path, delimiter=",", comments="#")
    pts, wr, wl = raw[:, :2], raw[:, 2], raw[:, 3]
    n_raw = len(pts)
    chord = np.hypot(*(np.roll(pts, -1, axis=0) - pts).T)  # includes wrap segment
    u = np.concatenate([[0.0], np.cumsum(chord)])
    pts_ext = np.vstack([pts, pts[:1]])
    cs = CubicSpline(u, pts_ext, bc_type="periodic")
    seg = _gl_arclength(cs, u[:-1], u[1:])
    S_knot = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(S_knot[-1])
    N = int(math.ceil(L / 1.0))
    ds = L / N
    s = np.arange(N) * ds
    # invert s -> u with Newton on a(u) = S_knot[k] + int_{u_k}^{u} |r'|
    k = np.clip(np.searchsorted(S_knot, s, side="right") - 1, 0, n_raw - 1)
    uk = u[k]
    uq = uk + (s - S_knot[k]) * (chord[k] / seg[k])  # initial guess
    for _ in range(6):
        a = S_knot[k] + _gl_arclength(cs, uk, uq)
        d1 = cs(uq, 1)
        uq = uq - (a - s) / np.hypot(d1[:, 0], d1[:, 1])
    a = S_knot[k] + _gl_arclength(cs, uk, uq)
    assert np.max(np.abs(a - s)) < 1e-7, "arc-length inversion failed"
    r = cs(uq)
    d1 = cs(uq, 1)
    d2 = cs(uq, 2)
    sp = np.hypot(d1[:, 0], d1[:, 1])
    kappa = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / sp ** 3
    theta = np.arctan2(d1[:, 1], d1[:, 0])
    wr_i = np.interp(uq, u, np.concatenate([wr, wr[:1]]))
    wl_i = np.interp(uq, u, np.concatenate([wl, wl[:1]]))
    return dict(s=s, x=r[:, 0], y=r[:, 1], theta=theta, kappa=kappa,
                wL=wl_i, wR=wr_i), dict(length_m=L, N=N, ds=ds, n_raw=n_raw)


def _write_npz_deterministic(path, arrays):
    """np.load-compatible .npz with fixed zip timestamps (byte-reproducible)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
        for key in NPZ_KEYS:
            zi = zipfile.ZipInfo(key + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED
            with zf.open(zi, "w", force_zip64=True) as f:
                npformat.write_array(f, np.ascontiguousarray(arrays[key], dtype=np.float64),
                                     allow_pickle=False)


def build_track(name, data_dir=None):
    d = (DATA_DIR if data_dir is None else data_dir) / name
    raw_path = d / "raw.csv"
    arrays, info = preprocess(raw_path)
    _write_npz_deterministic(d / "processed.npz", arrays)
    meta = dict(track=name, raw_sha256=hashlib.sha256(raw_path.read_bytes()).hexdigest(), **info)
    (d / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    return meta


# --------------------------------------------------------------------------
# windowed Frenet projection (scalar code; numba-compilable, see get_kernel())
# --------------------------------------------------------------------------
def project_window_scalar(px, py, s_prev, tx, ty, tth, tk, twl, twr, ds, N):
    """Windowed projection of (px, py).

    s_prev is the UNWRAPPED progress of the previous step.  Returns
    (s_unw, n, theta_foot, wL, wR, edge) with edge = -1 / +1 when the best
    window point is the first / last window sample (progress jumped out of
    the window), else 0.  n is left-positive.
    """
    kb = int(WINDOW_BACK_M / ds)
    kf = int(math.ceil(WINDOW_FWD_M / ds))
    base = int(math.floor(s_prev / ds + 0.5))
    best = 1e300
    kbest = 0
    for k in range(-kb, kf + 1):
        i = (base + k) % N
        dx = px - tx[i]
        dy = py - ty[i]
        d2 = dx * dx + dy * dy
        if d2 < best:
            best = d2
            kbest = k
    edge = 0
    if kbest == -kb:
        edge = -1
    elif kbest == kf:
        edge = 1
    i = (base + kbest) % N
    th = tth[i]
    kap = tk[i]
    # Newton refinement of the foot point on the local circular-arc model
    delta = 0.0
    dxp = px - tx[i]
    dyp = py - ty[i]
    delta = dxp * math.cos(th) + dyp * math.sin(th)
    for _ in range(2):
        thd = th + kap * delta
        c = math.cos(th)
        sn = math.sin(th)
        rx = tx[i] + c * delta - 0.5 * kap * delta * delta * sn
        ry = ty[i] + sn * delta + 0.5 * kap * delta * delta * c
        ex = px - rx
        ey = py - ry
        f = ex * math.cos(thd) + ey * math.sin(thd)
        nn = -ex * math.sin(thd) + ey * math.cos(thd)
        delta = delta + f / (1.0 - kap * nn)
        if delta > ds:
            delta = ds
        elif delta < -ds:
            delta = -ds
    thd = th + kap * delta
    c = math.cos(th)
    sn = math.sin(th)
    rx = tx[i] + c * delta - 0.5 * kap * delta * delta * sn
    ry = ty[i] + sn * delta + 0.5 * kap * delta * delta * c
    n = -(px - rx) * math.sin(thd) + (py - ry) * math.cos(thd)
    j = (i + 1) % N if delta >= 0.0 else (i - 1) % N
    fr = abs(delta) / ds
    wl = twl[i] + (twl[j] - twl[i]) * fr
    wr = twr[i] + (twr[j] - twr[i]) * fr
    s_unw = (base + kbest) * ds + delta
    return s_unw, n, thd, wl, wr, edge


_KERNEL = None


def get_kernel():
    """numba-compiled projection (lazy so controllers need not import numba)."""
    global _KERNEL
    if _KERNEL is None:
        from numba import njit
        _KERNEL = njit(cache=True)(project_window_scalar)
    return _KERNEL


def wrap_pi(a):
    """Wrap angle to (-pi, pi]."""
    w = (a + math.pi) % (2.0 * math.pi) - math.pi
    return math.pi if w == -math.pi else w


class Track:
    def __init__(self, name, arrays, meta):
        self.name = name
        self.meta = meta
        self.s = arrays["s"]
        self.x = arrays["x"]
        self.y = arrays["y"]
        self.theta = arrays["theta"]
        self.kappa = arrays["kappa"]
        self.wL = arrays["wL"]
        self.wR = arrays["wR"]
        self.N = len(self.s)
        self.length = float(meta["length_m"])
        self.ds = self.length / self.N

    def project(self, X, Y, psi, s_prev_unw):
        """Windowed Frenet projection.  Returns dict(s_unw, s, n, dpsi, wL, wR, edge)."""
        s_unw, n, th, wl, wr, edge = get_kernel()(
            float(X), float(Y), float(s_prev_unw), self.x, self.y, self.theta,
            self.kappa, self.wL, self.wR, self.ds, self.N)
        return dict(s_unw=s_unw, s=s_unw % self.length, n=n,
                    dpsi=wrap_pi(psi - th), wL=wl, wR=wr, edge=edge)

    def pose(self, s):
        """Centerline (x, y, theta) at (wrapped) arc length s (linear interp)."""
        s = s % self.length
        i = int(s / self.ds) % self.N
        j = (i + 1) % self.N
        f = (s - i * self.ds) / self.ds
        th = self.theta[i] + wrap_pi(self.theta[j] - self.theta[i]) * f
        return (self.x[i] + (self.x[j] - self.x[i]) * f,
                self.y[i] + (self.y[j] - self.y[i]) * f, th)

    def interp(self, arr, s):
        s = s % self.length
        i = int(s / self.ds) % self.N
        j = (i + 1) % self.N
        f = (s - i * self.ds) / self.ds
        return arr[i] + (arr[j] - arr[i]) * f


def load_track(name, data_dir=None):
    d = (DATA_DIR if data_dir is None else data_dir) / name
    z = np.load(d / "processed.npz")
    arrays = {k: np.ascontiguousarray(z[k]) for k in NPZ_KEYS}
    meta = json.loads((d / "meta.json").read_text())
    return Track(name, arrays, meta)


def main():
    ap = argparse.ArgumentParser(description="(Re)generate processed track data")
    ap.add_argument("--track", required=True)
    a = ap.parse_args()
    meta = build_track(a.track)
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
