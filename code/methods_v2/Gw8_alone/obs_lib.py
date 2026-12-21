"""Shared by training and scoring: observation builder, rule-based gearbox, action -> command shield, numpy MLP.

numpy only (plus PyYAML in `load_consts_file`).  It must NOT import ruler_v2 / harness_v2: policy.py imports it in the
scoring sandbox where those packages are blocked (SDD_v2 s6.2 zero-shot rule, sandbox_launch).  The training env
(env.py) and the scoring controller (policy.py) call exactly the same functions, so train / eval observations cannot
drift apart.

Local observation only (no track identity, no lap counter, no absolute position): own state, curvature preview ahead,
distances to both track edges, previous command, gearbox state.
"""
import json
import math
import os

import numpy as np

DT = 0.02
PREVIEW_M = (0.0, 8.0, 16.0, 26.0, 40.0, 58.0, 80.0, 105.0, 135.0, 170.0, 210.0, 260.0, 320.0)   # metres ahead
KAPPA_SCALE = 40.0            # kappa * 40 ~ O(1) for a 25 m radius corner
N_GEARS_MAX = 6
SMOOTH_M = 10.0               # moving-average window of kappa_clean (same idea as the reference controller)
CONST_KEYS = ("gears", "i_f", "R_w", "omega_max", "delta_max", "delta_dot_max", "Fx_dot_max", "Fd_max", "Fb_max", "width")
# rule-based gearbox thresholds
W_UP, W_DN, W_DN_MAX, SHIFT_HOLD_S = 0.93, 0.55, 0.88, 0.6
SAFE = 0.95                   # fraction of every range / rate the shield uses (the ruler rejects, never clips: s4.3.2)

OBS_DIM = 9 + N_GEARS_MAX + len(PREVIEW_M) + 5      # ... + [rpm, in-shift, width ahead, lateral-demand hint, out-lap flag]


def consts_from_params(p):
    """Subset of the vehicle parameters (dict from ruler_v2.params.load_params or from the yaml) used here."""
    c = {k: p[k] for k in CONST_KEYS}
    c["gears"] = [float(g) for g in c["gears"]]
    return {k: (v if k == "gears" else float(v)) for k, v in c.items()}


def load_consts_file(path):
    import yaml
    with open(path) as f:
        return consts_from_params(yaml.safe_load(f))


def _movavg_circ(a, w):
    w = max(1, int(w))
    if w == 1:
        return a.copy()
    pad = np.concatenate([a[-w:], a, a[:w]])
    cs = np.cumsum(np.insert(pad, 0, 0.0))
    out = (cs[w:] - cs[:-w]) / w                     # trailing mean of w samples
    k = (len(out) - len(a)) // 2
    return out[k:k + len(a)]            # centred moving average (checked against a hand example in the tests)


class TrackFeat:
    """Per-track arrays for the observation: smoothed clean curvature and both edge widths on the ds grid."""

    def __init__(self, kappa, wL, wR, length):
        self.N = len(kappa)
        self.length = float(length)
        self.ds = self.length / self.N
        self.kappa = _movavg_circ(np.asarray(kappa, dtype=np.float64), round(SMOOTH_M / self.ds))
        self.wL = np.ascontiguousarray(wL, dtype=np.float64)
        self.wR = np.ascontiguousarray(wR, dtype=np.float64)

    @classmethod
    def from_track(cls, tr):
        """From a ruler_v2.track.Track (training side)."""
        k = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
        return cls(k, tr.wL, tr.wR, tr.length)

    @classmethod
    def from_dir(cls, d):
        """From data_v2/tracks/<name>/ (scoring side; files only, no ruler_v2)."""
        d = str(d)
        z = np.load(os.path.join(d, "processed.npz"))
        meta = json.load(open(os.path.join(d, "meta.json")))
        kc = os.path.join(d, "curvature_clean.npz")
        k = np.load(kc)["kappa_clean"] if os.path.exists(kc) else z["kappa"]
        return cls(k, z["wL"], z["wR"], meta["length_m"])

    def interp(self, arr, s):
        s = s % self.length
        i = int(s / self.ds) % self.N
        j = (i + 1) % self.N
        f = (s - i * self.ds) / self.ds
        return arr[i] + (arr[j] - arr[i]) * f


def build_obs(o, feat, c):
    """Protocol observation dict `o` (SDD_v2 s4.3.1) + TrackFeat + vehicle consts -> float32 vector (OBS_DIM)."""
    vx, s, n = o["vx"], o["s"], o["n"]
    hw = 0.5 * c["width"]
    ml = feat.interp(feat.wL, s) - hw - n              # n > 0 is to the left (ruler convention)
    mr = feat.interp(feat.wR, s) - hw + n
    gear = int(o["gear"])
    ng = len(c["gears"])
    w_raw = c["gears"][gear - 1] * c["i_f"] * max(vx, 0.0) / c["R_w"]
    v = np.empty(OBS_DIM, dtype=np.float64)
    v[0] = vx / 50.0
    v[1] = o["vy"] / 4.0
    v[2] = o["r"] / 0.8
    v[3] = n / 5.0
    v[4] = o["dpsi"] / 0.5
    v[5] = min(ml, 10.0) / 5.0
    v[6] = min(mr, 10.0) / 5.0
    v[7] = o["delta_prev"] / c["delta_max"]
    v[8] = o["Fx_prev"] / 20000.0
    g0 = 9
    v[g0:g0 + N_GEARS_MAX] = 0.0
    v[g0 + gear - 1] = 1.0
    p0 = g0 + N_GEARS_MAX
    for j, d in enumerate(PREVIEW_M):
        v[p0 + j] = feat.interp(feat.kappa, s + d) * KAPPA_SCALE
    q = p0 + len(PREVIEW_M)
    v[q] = w_raw / c["omega_max"]
    v[q + 1] = 1.0 if o["shift_left_ms"] > 0 else 0.0
    v[q + 2] = (feat.interp(feat.wL, s + 40.0) + feat.interp(feat.wR, s + 40.0)) / 20.0
    v[q + 3] = vx * vx * abs(v[p0 + 5]) / KAPPA_SCALE / 100.0      # v^2 * |kappa(+58 m)| / 100: lateral-demand hint
    v[q + 4] = 1.0 if o.get("lap", 1) == 0 else 0.0                # out-lap (the unscored first lap of a run): the driver knows
    return np.clip(v, -5.0, 5.0).astype(np.float32)


# left-right mirror of the observation vector (data augmentation: a mirrored track is a legal track, the vehicle model is left-right symmetric)
_MIRROR_SIGN = np.ones(OBS_DIM, dtype=np.float32)
_MIRROR_SIGN[[1, 2, 3, 4, 7]] = -1.0                              # vy, r, n, dpsi, delta_prev
_MIRROR_SIGN[9 + N_GEARS_MAX: 9 + N_GEARS_MAX + len(PREVIEW_M)] = -1.0   # curvature preview
_MIRROR_PERM = np.arange(OBS_DIM)
_MIRROR_PERM[5], _MIRROR_PERM[6] = 6, 5                           # distance to left / right edge swap


def mirror_obs(X):
    """Observation(s) of the left-right mirrored situation (X: [..., OBS_DIM])."""
    X = np.asarray(X, dtype=np.float32)
    return X[..., _MIRROR_PERM] * _MIRROR_SIGN


def mirror_act(Y):
    """Action(s) of the mirrored situation: steering flips sign, the longitudinal force does not."""
    Y = np.asarray(Y, dtype=np.float32).copy()
    Y[..., 0] *= -1.0
    return Y


class Gearbox:
    """Rule-based automatic gearbox; never produces a command the ruler rejects (skip, in-shift, over-rev)."""

    def __init__(self, c):
        self.c = c
        self.t_last = -1e9

    def reset(self):
        self.t_last = -1e9

    def __call__(self, o):
        c = self.c
        k, ks, tau = int(o["gear"]), int(o["gear_target"]), int(o["shift_left_ms"])
        if tau > 0:
            return ks
        if o["t"] - self.t_last < SHIFT_HOLD_S:
            return k
        g = c["gears"]
        kr = c["i_f"] * max(o["vx"], 0.0) / c["R_w"]
        w = g[k - 1] * kr
        cmd = k
        if k < len(g) and w > W_UP * c["omega_max"]:
            cmd = k + 1
        elif k > 1 and w < W_DN * c["omega_max"] and g[k - 2] * kr <= W_DN_MAX * c["omega_max"]:
            cmd = k - 1
        if cmd != k:
            self.t_last = o["t"]
        return cmd


def shield(a, o, c):
    """Action a in [-1, 1]^2 -> (delta, Fx) that is always legal for the ruler: inside the range and inside the
    per-step rate box around the previous command (SAFE margin), because an illegal input is rejected and ends the
    run (s4.3.2), it is never clipped by the ruler."""
    a0 = min(max(float(a[0]), -1.0), 1.0)
    a1 = min(max(float(a[1]), -1.0), 1.0)
    d_t = a0 * SAFE * c["delta_max"]
    f_t = a1 * SAFE * (c["Fd_max"] if a1 >= 0.0 else c["Fb_max"])
    rd = SAFE * c["delta_dot_max"] * DT
    rf = SAFE * c["Fx_dot_max"] * DT
    d = min(max(d_t, o["delta_prev"] - rd), o["delta_prev"] + rd)
    f = min(max(f_t, o["Fx_prev"] - rf), o["Fx_prev"] + rf)
    d = min(max(d, -c["delta_max"] * SAFE), c["delta_max"] * SAFE)
    f = min(max(f, -c["Fb_max"] * SAFE), c["Fd_max"] * SAFE)
    return d, f


class NumpyMLP:
    """Deterministic actor (mean action) from `policy.npz`: tanh hidden layers, linear output, clipped to [-1, 1]."""

    def __init__(self, path):
        z = np.load(path)
        self.n = int(z["n_layers"])
        self.W = [np.asarray(z[f"W{i}"], dtype=np.float64) for i in range(self.n)]
        self.b = [np.asarray(z[f"b{i}"], dtype=np.float64) for i in range(self.n)]
        self.meta = {k: z[k] for k in z.files if k.startswith("meta_")}

    @classmethod
    def from_arrays(cls, layers):
        """layers: list of (W, b) numpy pairs (in-memory twin of the npz file)."""
        o = cls.__new__(cls)
        o.n = len(layers)
        o.W = [np.asarray(w, dtype=np.float64) for w, _ in layers]
        o.b = [np.asarray(b, dtype=np.float64) for _, b in layers]
        o.meta = {}
        return o

    def __call__(self, x):
        h = np.asarray(x, dtype=np.float64)
        for i in range(self.n - 1):
            h = np.tanh(self.W[i] @ h + self.b[i])
        return np.clip(self.W[-1] @ h + self.b[-1], -1.0, 1.0)
