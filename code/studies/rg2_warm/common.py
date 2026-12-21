"""R2 warm-start pilot: shared helpers (library of solved teacher OCP solutions, features, guess construction).

Only reads the auxiliary tracks (data_aux/tracks) and the raw OCP outputs of the solved aux teachers.  No test track is touched:
every track name is checked against harness_v2.splits.TEST and against the four group names.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
os.environ["CUDA_VISIBLE_DEVICES"] = ""

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
import ruler_v2.track as trk                      # noqa: E402

trk._DATA_DIR = ROOT / "data_aux" / "tracks"       # same redirect as scripts/rg2/run_aux.py

RAW_ROOTS = [Path("<REPO>/.scratch/rg2_teacher") / x
             for x in ("scratch_wt/teacher_full", "data_aux_teacher", "data_aux_teacher_tracked")]
FORBIDDEN = ("suzuka", "monza", "spa", "budapest")
MARGIN = 1.0                 # the conservative chain's edge margin
SC = np.array([1.0, 0.1, 50.0, 2.0, 0.5, 0.1, 1.0e4])   # = ocp_v2.SC
USC = np.array([0.5, 1.0e5])
ALSC = 10.0
SIGN_ODD_X = np.array([-1, -1, 1, -1, -1, -1, 1.0])      # left-right mirror: n, xi, vy, r, delta change sign
SIGN_ODD_U = np.array([-1, 1.0])
SIGN_ODD_AL = np.array([1, -1.0])


def check_name(t):
    if any(f in t.lower() for f in FORBIDDEN):
        raise SystemExit(f"refused: test-group track {t}")
    return t


def raw_dir(t):
    check_name(t)
    for r in RAW_ROOTS:
        if (r / t / "C1.0_lsd1.0.npz").exists() and (r / t / "plan_cons_full.npz").exists():
            return r / t
    return None


def usable():
    return json.loads((ROOT / "data_aux/teacher/train_set.json").read_text())["usable"]


def periodic_interp(s_new, s_grid, arr, L):
    s_new = np.mod(s_new, L)
    return np.interp(s_new, np.concatenate([s_grid, [L]]), np.concatenate([arr, [arr[0]]]))


class Geo:
    """Track geometry on an arbitrary periodic s grid (curvature, usable half-widths at margin 1.0 minus half the car width)."""

    def __init__(self, t, hw=None):
        self.t = check_name(t)
        self.T = trk.load_track(t)
        self.L = float(self.T.length)
        if hw is None:
            from ruler_v2 import params as prm
            hw = 0.5 * prm.load_params()["width"]
        self.hw = hw

    def kappa(self, s):
        return periodic_interp(s, self.T.s, self.T.kappa, self.L)

    def bounds(self, s, margin=MARGIN):
        wl = periodic_interp(s, self.T.s, self.T.wL, self.L) - self.hw - margin
        wr = periodic_interp(s, self.T.s, self.T.wR, self.L) - self.hw - margin
        return wl, wr


def load_solution(t):
    d = raw_dir(t)
    z = np.load(d / "C1.0_lsd1.0.npz")
    meta = json.loads((d / "C1.0_lsd1.0.json").read_text())
    return dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"], L=float(meta["L"]), T=float(meta["T"]), ds=float(meta["ds"]), N=int(meta["N"]))


# ---------------------------------------------------------------- features for the learned warm start
LAGS = np.array([-150, -75, -30, 0, 15, 30, 60, 100, 150, 220, 320], float)
WINS = [(0, 80), (80, 200), (200, 400)]


def features(geo, s, mirror=False):
    """[len(s), F] local curvature context at arc length s (m), signed look-behind / look-ahead, look-ahead speed limits, widths.
    mirror=True gives the features of the left-right mirrored track (curvature sign flipped, left / right widths swapped)."""
    sg = -1.0 if mirror else 1.0
    cols = [sg * geo.kappa(s + d) * 20.0 for d in LAGS]
    for a, b in WINS:
        ks = np.stack([np.abs(geo.kappa(s + d)) for d in np.linspace(a, b, 9)], 0)
        cols.append(np.sqrt(12.0 / (ks.max(0) + 2e-3)) / 60.0)
        cols.append(ks.mean(0) * 20.0)
    wl, wr = geo.bounds(s)
    cols += ([wr / 5.0, wl / 5.0] if mirror else [wl / 5.0, wr / 5.0])
    return np.stack(cols, 1)


def mirror_targets(Y):
    """Targets of the mirrored track from those of the original (same sign map as methods/G/mirror.py)."""
    return Y * np.concatenate([SIGN_ODD_X, SIGN_ODD_U, SIGN_ODD_AL])[None, :]


def targets(X, U, AL):
    """[N, 11] scaled targets from X (7,N), U (2,N), AL (2,N)."""
    return np.concatenate([(X / SC[:, None]).T, (U / USC[:, None]).T, (AL / ALSC).T], 1)


def untargets(Y):
    X = (Y[:, :7] * SC).T
    U = (Y[:, 7:9] * USC).T
    AL = (Y[:, 9:11] * ALSC).T
    return X, U, AL


def fix_guess(geo, s, X, U, AL):
    """Clip the lateral offset inside the margin-1.0 corridor (keeps the guess strictly feasible in the bounds) and vx into the OCP bounds."""
    wl, wr = geo.bounds(s)
    X = X.copy()
    X[0] = np.clip(X[0], -0.9 * wr, 0.9 * wl)
    X[2] = np.clip(X[2], 8.5, 90.0)
    return X, U, AL


def mesh(geo, ds_target=3.0):
    N = int(round(geo.L / ds_target))
    ds = geo.L / N
    return np.arange(N) * ds, ds, N


# ---------------------------------------------------------------- nearest-neighbour start
def shape_signal(geo, n=512, sigma=2.0):
    u = np.arange(n) / n
    k = geo.kappa(u * geo.L) * 1.0
    return gaussian_filter1d(k, sigma, mode="wrap")


def best_match(sig_t, sigs):
    """Best library entry for a target curvature signal: maximum normalised circular cross-correlation over shift and left-right mirror.
    Returns (name, shift_idx, mirrored, score)."""
    a = sig_t - sig_t.mean()
    a = a / (np.linalg.norm(a) + 1e-12)
    fa = np.fft.rfft(a)
    best = (None, 0, False, -2.0)
    for name, sg in sigs.items():
        for mir in (False, True):
            b = (-sg if mir else sg)
            b = b - b.mean()
            b = b / (np.linalg.norm(b) + 1e-12)
            cc = np.fft.irfft(fa * np.conj(np.fft.rfft(b)), n=len(a))      # cc[k] = sum a[i] b[i-k]
            k = int(np.argmax(cc))
            if cc[k] > best[3]:
                best = (name, k, mir, float(cc[k]))
    return best


def nn_guess(geo, lib_sol, shift_idx, mirrored, nsig=512, ds_target=3.0):
    """Library solution mapped onto the target track by normalised arc length (target u -> library u - shift), mirrored if needed."""
    s, ds, N = mesh(geo, ds_target)
    u = s / geo.L
    # cc[k] maximal means a[i] ~ b[i-k]: target index i corresponds to library index i-k
    ul = np.mod(u - shift_idx / nsig, 1.0) * lib_sol["L"]
    X = np.vstack([periodic_interp(ul, lib_sol["s"], lib_sol["X"][i], lib_sol["L"]) for i in range(7)])
    U = np.vstack([periodic_interp(ul, lib_sol["s"], lib_sol["U"][i], lib_sol["L"]) for i in range(2)])
    AL = np.vstack([periodic_interp(ul, lib_sol["s"], lib_sol["AL"][i], lib_sol["L"]) for i in range(2)])
    if mirrored:
        X, U, AL = X * SIGN_ODD_X[:, None], U * SIGN_ODD_U[:, None], AL * SIGN_ODD_AL[:, None]
    X, U, AL = fix_guess(geo, s, X, U, AL)
    return dict(s=s, X=X, U=U, AL=AL)


def save_guess(path, g):
    np.savez(path, s=g["s"], X=g["X"], U=g["U"], AL=g["AL"])
