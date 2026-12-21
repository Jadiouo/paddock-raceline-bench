"""Track preprocessing, curvature-spike cleaning and crossing detection (SDD_v2 s4.1, T.5.6).

P0 scope: the preprocessing half.  P1 slice (appended at the end of the file, below the P0
code which is untouched): windowed Frenet projection, Track class, load_track(), time_limit_s().

* preprocess(): verbatim copy of v1 ruler/track.py preprocess() (SDD s4.1.1: "use v1's
  preprocess()"; processed.npz must stay bit-identical to v1 for suzuka/monza).
* spike detection / cleaning: SDD T.5.6, steps 1-6.
* crossings(): SDD T.5.1 definition (arc gap >= 100 m, true segment intersection,
  adjacent hits clustered).
Nothing here knows any track name.
"""
import hashlib
import json
import math
import zipfile

import numpy as np
from numpy.lib import format as npformat
from scipy.interpolate import CubicSpline

NPZ_KEYS = ("s", "x", "y", "theta", "kappa", "wL", "wR")
CLEAN_KEYS = ("s", "kappa_clean", "spike_mask")

# T.5.6 constants
RUN_GAP_SAMPLES = 2        # runs separated by <= 2 samples are one run
REGION_PEAK_DIST_M = 15.0  # runs whose peaks are <= 15 m apart form one region
ENV_WINDOW_M = 6.0         # raw points within peak +- 6 m define env
SPIKE_MAX_LEN_M = 6.0
SPIKE_RATIO = 1.2
MASK_EXTEND_M = 3.0
CLAMP_FACTOR = 1.1

# crossings (T.5.1)
CROSS_MIN_ARC_GAP_M = 100.0
CROSS_CLUSTER_STEPS = 10


# --------------------------------------------------------------------------
# preprocessing (copied verbatim from v1 ruler/track.py)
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


def _write_npz_deterministic(path, arrays, keys, dtypes=None):
    """np.load-compatible .npz with fixed zip timestamps (byte-reproducible)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
        for key in keys:
            zi = zipfile.ZipInfo(key + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_STORED
            dt = np.float64 if dtypes is None else dtypes.get(key, np.float64)
            with zf.open(zi, "w", force_zip64=True) as f:
                npformat.write_array(f, np.ascontiguousarray(arrays[key], dtype=dt),
                                     allow_pickle=False)


# --------------------------------------------------------------------------
# curvature spikes (T.5.6)
# --------------------------------------------------------------------------
def raw_circumscribed_curvature(raw_path, length):
    """kappa_raw,i at every raw point (3-point circumscribed circle, closed loop) and its
    arc-length position (cumulative chord length scaled to the spline length)."""
    raw = np.loadtxt(raw_path, delimiter=",", comments="#")
    P = raw[:, :2]
    Pm = np.roll(P, 1, axis=0)
    Pp = np.roll(P, -1, axis=0)
    a = P - Pm
    b = Pp - P
    c = Pp - Pm
    cross = np.abs(a[:, 0] * c[:, 1] - a[:, 1] * c[:, 0])
    den = np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*c.T)
    kr = 2.0 * cross / den
    chord = np.hypot(*(np.roll(P, -1, axis=0) - P).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])[:-1]
    return kr, u * (length / chord.sum())


def kappa_kin_from_params(delta_max, wheelbase):
    return math.tan(delta_max) / wheelbase


def find_runs(kappa, kappa_kin):
    """Maximal circular runs of |kappa| >= kappa_kin; gaps of <= RUN_GAP_SAMPLES samples are
    merged.  Returns list of (start_index, length_in_samples) with start possibly in [0, N) and
    the run covering start, start+1, ... (mod N)."""
    N = len(kappa)
    hit = np.abs(kappa) >= kappa_kin
    if not hit.any():
        return []
    if hit.all():
        return [(0, N)]
    # rotate so that index 0 of the rotated array is a non-hit sample
    off = int(np.argmin(hit))
    h = np.roll(hit, -off)
    idx = np.flatnonzero(h)
    runs = []
    st = idx[0]
    en = idx[0]
    for i in idx[1:]:
        if i - en - 1 <= RUN_GAP_SAMPLES:
            en = i
        else:
            runs.append((st, en))
            st = en = i
    runs.append((st, en))
    # circular merge of last and first run through the wrap (h[0] is non-hit)
    if len(runs) > 1:
        gap = (runs[0][0] + N) - runs[-1][1] - 1
        if gap <= RUN_GAP_SAMPLES:
            runs[0] = (runs[-1][0] - N, runs[0][1])
            runs.pop()
    return [((st + off) % N, en - st + 1) for st, en in runs]


def detect_spikes(s, kappa, kr, sr, kappa_kin):
    """T.5.6 steps 3-5.  Returns a list of region dicts (all regions, spike or not)."""
    N = len(s)
    L = N * (s[1] - s[0])
    ds = L / N
    runs = []
    for st, ln in find_runs(kappa, kappa_kin):
        ii = (st + np.arange(ln)) % N
        j = int(np.argmax(np.abs(kappa[ii])))
        ipk = int(ii[j])
        p = float(abs(kappa[ipk]))
        spk = float(s[ipk])
        d = np.abs((sr - spk + L / 2) % L - L / 2)
        sel = d <= ENV_WINDOW_M
        env = float(kr[sel].max()) if sel.any() else float("nan")
        runs.append(dict(start=st, n=ln, length=ln * ds, peak=p, ipk=ipk, s_peak=spk, env=env))
    # regions: chain runs whose peaks are <= 15 m apart (circular), sorted by peak position
    runs.sort(key=lambda r: r["s_peak"])
    regions = []
    for r in runs:
        if regions:
            last = regions[-1]["runs"][-1]
            if r["s_peak"] - last["s_peak"] <= REGION_PEAK_DIST_M:
                regions[-1]["runs"].append(r)
                continue
        regions.append(dict(runs=[r]))
    if len(regions) > 1:  # circular chaining across s = 0
        a, b = regions[-1]["runs"][-1], regions[0]["runs"][0]
        if b["s_peak"] + L - a["s_peak"] <= REGION_PEAK_DIST_M:
            regions[0]["runs"] = regions.pop()["runs"] + regions[0]["runs"]
    out = []
    for g in regions:
        rs = g["runs"]
        length = sum(r["length"] for r in rs)
        ratio = max(r["peak"] / r["env"] for r in rs)
        out.append(dict(runs=rs, length=length, ratio=ratio,
                        peak=max(r["peak"] for r in rs),
                        env=max(r["env"] for r in rs),
                        spike=bool(length <= SPIKE_MAX_LEN_M and ratio > SPIKE_RATIO),
                        s_peak=[r["s_peak"] for r in rs]))
    return out


def clean_curvature(s, kappa, theta, regions, return_info=False):
    """T.5.6 step 6 (r4).  Returns (kappa_clean, spike_mask) [, info per mask].

    For every spike region, c = 1.1*env:
      (a) initial mask = region span extended by 3 m each end;
      (b) mask expansion: while any sample within 6 m outside an end has |kappa_s| > c, that end moves
          to that (nearest) sample extended by 3 m; repeat to convergence;
      (c) one sign sigma for the whole mask = sign of the net heading change
          sum_{j=lo-1}^{hi+1} wrap(theta_{j+1}-theta_j) (0 -> +1);
      (d) |kappa_clean| = linear interpolation of |kappa_s| at the two samples just outside the mask,
          clamped to <= c, then raised by lambda*sin(pi t) (then clamped to <= c) so that
          sum_mask kappa_clean*ds == sum_mask kappa_s*ds (net turn preserved); lambda by bisection
          (fixed 200 steps, deterministic).  If the interpolation alone already exceeds the target it
          is scaled down.  Infeasible (target <= 0, wrong sign, or >= c*n*ds) -> RuntimeError;
      (e) outside the masks bit-identical.  Overlapping masks -> RuntimeError (never merged silently).
    """
    N = len(s)
    ds = float(s[1] - s[0])
    ext = int(math.floor(MASK_EXTEND_M / ds + 1e-9))
    gap = int(math.floor(ENV_WINDOW_M / ds + 1e-9))
    dth = np.angle(np.exp(1j * (np.roll(theta, -1) - theta)))
    kc = kappa.copy()
    mask = np.zeros(N, dtype=bool)
    info = []
    for g in regions:
        if not g["spike"]:
            continue
        a0 = g["runs"][0]["start"]
        last = g["runs"][-1]
        end_rel = ((last["start"] - a0) % N) + last["n"] - 1
        lo = a0 - ext
        hi = a0 + end_rel + ext
        c = CLAMP_FACTOR * g["env"]
        n_exp = 0
        while True:
            grew = False
            for j in range(hi + 1, hi + gap + 1):
                if abs(kappa[j % N]) > c:
                    hi = j + ext
                    grew = True
                    break
            for j in range(lo - 1, lo - gap - 1, -1):
                if abs(kappa[j % N]) > c:
                    lo = j - ext
                    grew = True
                    break
            if not grew:
                break
            n_exp += 1
            if hi - lo + 1 >= N:
                raise RuntimeError("spike mask covers the whole track")
        idx = np.arange(lo, hi + 1) % N
        m = np.zeros(N, dtype=bool)
        m[idx] = True
        if (mask & m).any():
            raise RuntimeError("overlapping spike masks (T.5.6 step 6): refusing to merge silently")
        mask |= m
        n = len(idx)
        net = float(dth[np.arange(lo - 1, hi + 2) % N].sum())
        sg = 1.0 if net >= 0.0 else -1.0
        target = sg * float(kappa[idx].sum()) * ds          # = integral of |kappa_clean| required
        v0, v1 = abs(kappa[(lo - 1) % N]), abs(kappa[(hi + 1) % N])
        tt = (np.arange(n) + 1.0) / (n + 1.0)
        base = np.minimum(v0 + (v1 - v0) * tt, c)
        w = np.sin(np.pi * tt)
        if not (0.0 < target < c * n * ds):
            raise RuntimeError(f"net-turn preservation infeasible: target {target:.6g} rad, "
                               f"max {c * n * ds:.6g} rad (mask {n} samples)")
        if float(base.sum()) * ds >= target:
            mag = base * (target / (float(base.sum()) * ds))
        else:
            a, b = 0.0, 2.0 * c / float(w.min())
            for _ in range(200):
                mid = 0.5 * (a + b)
                if float(np.minimum(base + mid * w, c).sum()) * ds < target:
                    a = mid
                else:
                    b = mid
            mag = np.minimum(base + b * w, c)
        kc[idx] = sg * mag
        info.append(dict(lo=lo, hi=hi, idx=idx, c=c, env=g["env"], sign=sg, n_expand=n_exp,
                         net_turn=net, target=target, n=n))
    if return_info:
        return kc, mask, info
    return kc, mask


# --------------------------------------------------------------------------
# crossings (T.5.1)
# --------------------------------------------------------------------------
def crossings_xy(x, y, length):
    """True self-intersections of the closed centerline polyline (points x, y, uniform arc
    spacing length/N) between segments whose arc gap is >= 100 m; adjacent hits (index
    difference < 10 steps on both branches, cyclic) form one crossing.
    Returns list of dict(s_a, s_b, x, y, angle_deg), s_a < s_b, sorted by s_a."""
    N = len(x)
    ds = length / N
    P = np.stack([x, y], axis=1)
    Q = np.roll(P, -1, axis=0)
    D = Q - P
    hits = []
    mingap = int(math.ceil(CROSS_MIN_ARC_GAP_M / ds))
    for i in range(N):
        j = np.arange(i + 1, N)
        gap = np.minimum(j - i, N - (j - i))
        j = j[gap >= mingap]
        if len(j) == 0:
            continue
        d2 = D[j]
        w = P[j] - P[i]
        den = D[i, 0] * d2[:, 1] - D[i, 1] * d2[:, 0]
        ok = np.abs(den) > 1e-14
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (w[:, 0] * d2[:, 1] - w[:, 1] * d2[:, 0]) / den
            u = (w[:, 0] * D[i, 1] - w[:, 1] * D[i, 0]) / den
        sel = ok & (t >= 0) & (t < 1) & (u >= 0) & (u < 1)
        for k in np.flatnonzero(sel):
            hits.append((i, int(j[k]), float(t[k]), float(u[k])))
    clusters = []
    for h in hits:
        for c in clusters:
            ci, cj = c[0][0], c[0][1]
            di = min(abs(h[0] - ci), N - abs(h[0] - ci))
            dj = min(abs(h[1] - cj), N - abs(h[1] - cj))
            if di < CROSS_CLUSTER_STEPS and dj < CROSS_CLUSTER_STEPS:
                c.append(h)
                break
        else:
            clusters.append([h])
    out = []
    for c in clusters:
        i, j, t, u = c[0]
        sa = (i + t) * ds
        sb = (j + u) * ds
        px = x[i] + t * D[i, 0]
        py = y[i] + t * D[i, 1]
        cosang = abs(D[i] @ D[j]) / (np.hypot(*D[i]) * np.hypot(*D[j]))
        ang = math.degrees(math.acos(min(1.0, cosang)))
        full = math.degrees(math.atan2(abs(D[i, 0] * D[j, 1] - D[i, 1] * D[j, 0]), D[i] @ D[j]))
        out.append(dict(s_a=min(sa, sb), s_b=max(sa, sb), x=float(px), y=float(py),
                        angle_deg=full, n_hits=len(c)))
    out.sort(key=lambda d: d["s_a"])
    return out


def crossings(track):
    """Public interface (SDD s3.1): `track` needs .x, .y, .length."""
    return crossings_xy(np.asarray(track.x), np.asarray(track.y), float(track.length))


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def build_track(name, data_dir, kappa_kin):
    """Write processed.npz, meta.json (byte format identical to v1) and curvature_clean.npz
    into data_dir/name from data_dir/name/raw.csv.  Returns (meta, regions)."""
    from pathlib import Path
    d = Path(data_dir) / name
    _guard_load(name, d, "build_track")          # L1 (harness_v3/guard.py): no-op unless the train phase is sealed
    raw_path = d / "raw.csv"
    arrays, info = preprocess(raw_path)
    _write_npz_deterministic(d / "processed.npz", arrays, NPZ_KEYS)
    meta = dict(track=name, raw_sha256=hashlib.sha256(raw_path.read_bytes()).hexdigest(), **info)
    (d / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    kr, sr = raw_circumscribed_curvature(raw_path, info["length_m"])
    regions = detect_spikes(arrays["s"], arrays["kappa"], kr, sr, kappa_kin)
    kc, mask = clean_curvature(arrays["s"], arrays["kappa"], arrays["theta"], regions)
    _write_npz_deterministic(d / "curvature_clean.npz",
                             dict(s=arrays["s"], kappa_clean=kc, spike_mask=mask), CLEAN_KEYS,
                             dtypes=dict(spike_mask=np.bool_))
    return meta, regions, kr, sr


# ==========================================================================
# P1: windowed Frenet projection, Track, load_track, time_limit_s  (SDD_v2 s4.1.3, s4.1.5)
# The projection kernel is v1's (ruler/track.py project_window_scalar) unchanged: window
# [s_prev - 5 m, s_prev + 50 m] only, no global nearest-point search anywhere.
# ==========================================================================
import math as _math   # noqa: E402  (kept next to the P1 block)

from . import DATA_DIR as _DATA_DIR   # noqa: E402

WINDOW_BACK_M = 5.0
WINDOW_FWD_M = 50.0
TLIM_MIN_S = 400.0     # THR-TLIM-MIN
VAVG_LO = 20.0         # THR-VAVG-LO [m/s]


def project_window_scalar(px, py, s_prev, tx, ty, tth, tk, twl, twr, ds, N):
    """Windowed projection of (px, py).  s_prev is the UNWRAPPED progress of the previous step.
    Returns (s_unw, n, theta_foot, wL, wR, edge); edge = -1/+1 when the best sample is the first/last
    window sample (progress left the window), else 0.  n is left-positive."""
    kb = int(WINDOW_BACK_M / ds)
    kf = int(_math.ceil(WINDOW_FWD_M / ds))
    base = int(_math.floor(s_prev / ds + 0.5))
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
    dxp = px - tx[i]
    dyp = py - ty[i]
    delta = dxp * _math.cos(th) + dyp * _math.sin(th)
    for _ in range(2):
        thd = th + kap * delta
        c = _math.cos(th)
        sn = _math.sin(th)
        rx = tx[i] + c * delta - 0.5 * kap * delta * delta * sn
        ry = ty[i] + sn * delta + 0.5 * kap * delta * delta * c
        ex = px - rx
        ey = py - ry
        f = ex * _math.cos(thd) + ey * _math.sin(thd)
        nn = -ex * _math.sin(thd) + ey * _math.cos(thd)
        delta = delta + f / (1.0 - kap * nn)
        if delta > ds:
            delta = ds
        elif delta < -ds:
            delta = -ds
    thd = th + kap * delta
    c = _math.cos(th)
    sn = _math.sin(th)
    rx = tx[i] + c * delta - 0.5 * kap * delta * delta * sn
    ry = ty[i] + sn * delta + 0.5 * kap * delta * delta * c
    n = -(px - rx) * _math.sin(thd) + (py - ry) * _math.cos(thd)
    j = (i + 1) % N if delta >= 0.0 else (i - 1) % N
    fr = abs(delta) / ds
    wl = twl[i] + (twl[j] - twl[i]) * fr
    wr = twr[i] + (twr[j] - twr[i]) * fr
    s_unw = (base + kbest) * ds + delta
    return s_unw, n, thd, wl, wr, edge


_KERNEL = None


def get_kernel():
    """numba-compiled projection (lazy, so controllers need not import numba)."""
    global _KERNEL
    if _KERNEL is None:
        from numba import njit
        _KERNEL = njit(cache=True)(project_window_scalar)
    return _KERNEL


def wrap_pi(a):
    """Wrap angle to (-pi, pi]."""
    w = (a + _math.pi) % (2.0 * _math.pi) - _math.pi
    return _math.pi if w == -_math.pi else w


class Track:
    def __init__(self, name, arrays, meta, kappa_clean=None, spike_mask=None, elev=None):
        self.name = name
        self.elev = elev                     # v3: elevation.npz arrays (mu, phi, kappa_v, flags) or None
        self.meta = meta
        self.s = arrays["s"]
        self.x = arrays["x"]
        self.y = arrays["y"]
        self.theta = arrays["theta"]
        self.kappa = arrays["kappa"]
        self.wL = arrays["wL"]
        self.wR = arrays["wR"]
        self.kappa_clean = kappa_clean       # curvature_clean.npz (controller-side feed-forward only, s4.1.2)
        self.spike_mask = spike_mask
        self.N = len(self.s)
        self.length = float(meta["length_m"])
        self.ds = self.length / self.N

    def project(self, X, Y, psi, s_prev_unw):
        """Windowed Frenet projection -> dict(s_unw, s, n, dpsi, wL, wR, edge)."""
        s_unw, n, th, wl, wr, edge = get_kernel()(
            float(X), float(Y), float(s_prev_unw), self.x, self.y, self.theta,
            self.kappa, self.wL, self.wR, self.ds, self.N)
        return dict(s_unw=s_unw, s=s_unw % self.length, n=n, th=th,
                    dpsi=wrap_pi(psi - th), wL=wl, wR=wr, edge=edge)

    def pose(self, s):
        """Centerline (x, y, theta) at (wrapped) arc length s (linear interpolation)."""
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


def _guard():
    """harness_v3.guard (L1 API guard, T.7.1) or None when the module is not importable (e.g. a controller
    process without the repo on sys.path).  A HeldoutTrackError raised by the guard is never swallowed."""
    try:
        from harness_v3 import guard
    except ImportError:
        return None
    return guard


def _guard_load(name, directory, call):
    g = _guard()
    if g is not None:
        g.check_load(name, directory, call)


def load_track(name, data_dir=None):
    """Load data_v3/tracks/<name>/{processed.npz, meta.json, curvature_clean.npz}."""
    d = (_DATA_DIR if data_dir is None else data_dir) / name
    _guard_load(name, d, "load_track")
    z = np.load(d / "processed.npz")
    arrays = {k: np.ascontiguousarray(z[k]) for k in NPZ_KEYS}
    meta = json.loads((d / "meta.json").read_text())
    kc = sm = None
    cp = d / "curvature_clean.npz"
    if cp.exists():
        zc = np.load(cp)
        kc = np.ascontiguousarray(zc["kappa_clean"])
        sm = np.ascontiguousarray(zc["spike_mask"])
    g = _guard()
    if g is not None:
        g.check_polyline(name, arrays["x"], arrays["y"], "load_track")
    elev = None
    ep = d / "elevation.npz"
    if ep.exists():
        ze = np.load(ep)
        elev = {k: (np.ascontiguousarray(ze[k]) if ze[k].ndim else ze[k].item()) for k in ze.files}
        validate_elev(name, elev, len(arrays["s"]))
    return Track(name, arrays, meta, kc, sm, elev)


ELEV_VECTORS = ("s", "z", "mu", "kappa_v", "phi", "wL3", "wR3", "mu_common", "mu_sigma")


def validate_elev(name, elev, N):
    """elevation.npz must have every vector of length N with finite values (SDD v3 s3.3; a short or NaN profile would be read out of
    range / poison the dynamics silently)."""
    for k in ELEV_VECTORS:
        if k not in elev:
            raise ValueError(f"{name}: elevation.npz missing '{k}'")
        a = np.asarray(elev[k])
        if a.shape != (N,):
            raise ValueError(f"{name}: elevation.npz['{k}'] has shape {a.shape}, expected ({N},)")
        if not np.isfinite(a.astype(np.float64)).all():
            raise ValueError(f"{name}: elevation.npz['{k}'] contains non-finite values")


def time_limit_s(track):
    """SDD_v2 s4.1.5: T_lim = max(THR-TLIM-MIN = 400 s, L / 10 m/s)."""
    return max(TLIM_MIN_S, float(track.length) / 10.0)
