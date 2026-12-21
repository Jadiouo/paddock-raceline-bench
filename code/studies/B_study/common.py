"""B_study common helpers.  專精研究，不排名 (specialist study, not ranked).

Imports the frozen ruler (ruler_v2) read-only.  Thread pinning happens here, before numpy/casadi load.
"""
import os
import sys
from pathlib import Path

# R-B1 rule: at most 4 cores in total.  Every process pins to 1 thread; run at most 4 processes at once.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS",
           "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "OMP_THREAD_LIMIT"):
    os.environ.setdefault(_v, "1")
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_DYNAMIC"] = "FALSE"

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

import numpy as np                      # noqa: E402
from scipy.ndimage import gaussian_filter1d  # noqa: E402

from ruler_v2 import params as prm      # noqa: E402
from ruler_v2 import track as trk       # noqa: E402
from ruler_v2 import vehicle as veh     # noqa: E402

BANNER = "專精研究，不排名 (specialist study, not ranked, not on any leaderboard)"
OUT_ROOT = ROOT / "results_v2" / "studies" / "B_study" / "r_b1"

W_CUT = 0.99      # OCP keeps engine speed <= 0.99 omega_max (SDD_v2_RB 2.4)


def load(track):
    p = prm.load_params()
    pj = os.environ.get("B_STUDY_PARAM_JSON")        # fidelity Phase 1 only: in-memory parameter overrides (JSON dict); params_v2/ is never written
    if pj:
        import json as _json
        _o = _json.loads(open(pj).read()) if os.path.exists(pj) else _json.loads(pj)
        for _k, _v in _o.items():
            if _k == "torque_scale":
                p["torque_curve"] = [[w, t * _v] for w, t in p["torque_curve"]]
            elif _k == "mass_scale":
                p["m"] = p["m"] * _v
                p["Iz"] = p["Iz"] * _v
            elif _k == "mu_scale":
                p["mu0_f"] = p["mu0_f"] * _v
                p["mu0_r"] = p["mu0_r"] * _v
            else:
                p[_k] = _v
    mm = os.environ.get("B_STUDY_OCP_MISMATCH")      # R-B4 section 12.6 only: OCP/plan-library builders with a mismatched INTERNAL model
    if mm:
        from . import mismatch as _mm
        p = _mm.apply_params(p, mm)
    return trk.load_track(track), p


def gear_forces(p, v, wcut=W_CUT):
    """F_eng per gear (rows) over speeds v, using the ruler's own f_eng; NaN where omega_e > wcut*omega_max."""
    P = prm.params_array(p)
    ng = len(p["gears"])
    F = np.full((ng, len(v)), np.nan)
    for k in range(1, ng + 1):
        for i, vv in enumerate(v):
            w = veh.omega_e(vv, k, P)
            if w <= wcut * p["omega_max"]:
                F[k - 1, i] = veh.f_eng(vv, k, P)
    return F


def best_gear(p, v):
    """Gear (1-based) maximising drive force at speed v with omega_e <= 0.99 omega_max."""
    F = gear_forces(p, np.atleast_1d(np.asarray(v, float)))
    F = np.where(np.isnan(F), -1.0, F)
    return F.argmax(axis=0) + 1


def envelope(p, vmax=95.0, dv=0.1, sigma_ms=0.6):
    """Envelope drive-force table F_env(v) (best gear per speed, D-5), shift-loss dips folded in.

    Returns dict(v, F_raw, F_smooth, F_eff, gear, shift_speeds).  F_eff = smoothed envelope minus a Gaussian
    dip at every up-shift speed whose integral reproduces the speed lost during t_shift (a * t_shift)."""
    v = np.arange(2.0, vmax + 1e-9, dv)
    F = gear_forces(p, v)
    Fz = np.where(np.isnan(F), 0.0, F)
    gear = Fz.argmax(axis=0) + 1
    Fraw = Fz.max(axis=0)
    # beyond the highest fuel-cut speed of the top gear the force is 0; make the cliff smooth by filtering
    Fs = gaussian_filter1d(Fraw, sigma_ms / dv, mode="nearest")
    m = p["m"]
    drag = 0.5 * p["rho"] * p["CdA"] * v ** 2 + p["F_roll"]
    a = np.maximum((Fs - drag) / m, 0.5)
    shifts = [float(0.5 * (v[i] + v[i + 1])) for i in range(len(v) - 1) if gear[i + 1] > gear[i]]
    sg = 1.2     # m/s, dip width
    dip = np.zeros_like(v)
    for vk in shifts:
        ak = float(np.interp(vk, v, a))
        dF = m * ak * ak * p["t_shift"] / (sg * np.sqrt(2 * np.pi))   # lost speed = a*t_shift (see README)
        dip += dF * np.exp(-0.5 * ((v - vk) / sg) ** 2)
    F_eff = np.maximum(Fs - dip, 0.0)
    return dict(v=v, F_raw=Fraw, F_smooth=Fs, F_eff=F_eff, gear=gear, shift_speeds=shifts)


def top_speed(p):
    """Steady straight-line speed where the best-gear drive force (ruler f_eng, no shift loss, omega_e<=omega_max)
    equals drag + rolling resistance (parameter arithmetic, no simulation)."""
    P = prm.params_array(p)
    best = None
    for vv in np.arange(40.0, 100.0, 0.005):
        Fmax = max(veh.f_eng(vv, k, P) for k in range(1, len(p["gears"]) + 1))
        res = 0.5 * p["rho"] * p["CdA"] * vv * vv + p["F_roll"]
        if Fmax >= res:
            best = vv
    return best
