"""Left-right mirrored training tracks (phase B): every training track gets a mirrored twin "<name>@m" -- same road, driven as its
mirror image.  The vehicle model is left-right symmetric, so a mirrored track is a legal track and the teacher's OCP plan mirrors
exactly: errors e = x - x_ref map with M = diag(-1,-1,1,-1,-1,-1,1) on [n, dpsi, vx, vy, r, delta, Fx], commands with diag(-1, 1) on
[d(delta)/dt, d(Fx)/dt]; the LQR gain becomes K' = diag(-1,1) K M.  Training side only (imports ruler_v2).
"""
import os
import tempfile
from pathlib import Path

import numpy as np

SUFFIX = "@m"
_M = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, -1.0, 1.0])
_MU = np.array([-1.0, 1.0])
_TMP = None


def is_mirror(name):
    return name.endswith(SUFFIX)


def base_name(name):
    return name[:-len(SUFFIX)] if is_mirror(name) else name


def mirror_track(tr, name=None):
    from ruler_v2.track import Track
    arr = dict(s=tr.s, x=tr.x, y=-tr.y, theta=-tr.theta, kappa=-tr.kappa, wL=tr.wR.copy(), wR=tr.wL.copy())
    kc = None if tr.kappa_clean is None else -tr.kappa_clean
    return Track(name or (tr.name + SUFFIX), {k: np.ascontiguousarray(v) for k, v in arr.items()}, dict(tr.meta), kc, tr.spike_mask)


def load_track(name):
    from ruler_v2.track import load_track as lt
    tr = lt(base_name(name))
    return mirror_track(tr, name) if is_mirror(name) else tr


def mirror_plan_arrays(z):
    """dict of the arrays of a (slim) teacher plan -> the mirrored plan."""
    out = dict(z)
    for pre in ("", "w_"):
        if pre + "X" in z:
            out[pre + "X"] = np.asarray(z[pre + "X"]) * _M
            out[pre + "U"] = np.asarray(z[pre + "U"]) * _MU
            K = np.asarray(z[pre + "K"])
            out[pre + "K"] = K * _MU[None, :, None] * _M[None, None, :]
    if "wl" in z:
        out["wl"], out["wr"] = np.asarray(z["wr"]).copy(), np.asarray(z["wl"]).copy()
    return out


def mirrored_plan_path(base_plan_path, name):
    """Write (once per process) the mirrored plan file into a private temp dir and return its path."""
    global _TMP
    if _TMP is None:
        _TMP = tempfile.mkdtemp(prefix="rg-mirror-")
    p = Path(_TMP) / f"{name}.npz"
    if not p.exists():
        z = dict(np.load(base_plan_path))
        np.savez(p, **mirror_plan_arrays(z))
    return p


def mirrored_reference(name):
    """The ruler's reference controller rebuilt on the mirrored track (geometry-derived arrays only)."""
    from ruler_v2.controllers.reference import ReferenceController
    from scipy.ndimage import uniform_filter1d
    ctl = ReferenceController(base_name(name))
    if is_mirror(name):
        tr = load_track(name)
        ctl.track = tr
        kap = tr.kappa_clean if tr.kappa_clean is not None else tr.kappa
        ctl.kappa_s = uniform_filter1d(kap, size=max(1, int(round(10.0 / tr.ds))), mode="wrap")
        ctl.v_ref = ctl._speed_profile()
    return ctl
