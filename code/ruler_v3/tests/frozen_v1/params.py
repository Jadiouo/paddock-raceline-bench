"""Loading of params/gt3.yaml and params/disturbance.yaml (SDD §5, §4.6).

Parameters are read from <repo>/params/ ONLY (no environment override).
The numba kernels take a flat float64 array whose layout is PARAM_NAMES.
"""
import hashlib

import numpy as np
import yaml

from . import PARAMS_DIR

PARAM_NAMES = [
    "m", "Iz", "lf", "lr", "h", "width", "CdA", "ClA", "b_aero", "P_max",
    "Fd_max", "Fb_max", "beta_brake", "mu0", "k_mu", "Fz0",
    "B_f", "C_f", "E_f", "B_r", "C_r", "E_r",
    "delta_max", "delta_dot_max", "Fx_dot_max", "rho", "g", "F_roll", "v0",
]


def _val(x):
    if isinstance(x, dict) and "value" in x:
        x = x["value"]
    return float(x)


def load_params(params_dir=None):
    d = PARAMS_DIR if params_dir is None else params_dir
    with open(d / "gt3.yaml") as f:
        raw = yaml.safe_load(f)
    missing = [k for k in PARAM_NAMES if k not in raw]
    if missing:
        raise KeyError(f"params/gt3.yaml missing keys: {missing}")
    return {k: _val(raw[k]) for k in PARAM_NAMES}


def params_array(p):
    """Flat float64 vector in PARAM_NAMES order (kernel input)."""
    return np.array([p[k] for k in PARAM_NAMES], dtype=np.float64)


def load_disturbance_cfg(params_dir=None):
    d = PARAMS_DIR if params_dir is None else params_dir
    with open(d / "disturbance.yaml") as f:
        return yaml.safe_load(f)


def sample_disturbance(seed, cfg):
    """Deterministic disturbance draw from a numpy Generator seeded with `seed`.

    Draw order (fixed): mu0_scale, CdA_scale, ClA_scale, n_start,
    v0 magnitude, v0 sign.
    """
    rng = np.random.default_rng(int(seed))
    u = lambda c: float(rng.uniform(c["low"], c["high"]))
    out = {
        "mu0_scale": u(cfg["mu0_scale"]),
        "CdA_scale": u(cfg["CdA_scale"]),
        "ClA_scale": u(cfg["ClA_scale"]),
        "n_start": u(cfg["n_start"]),
    }
    v = cfg["v0_delta"]
    mag = float(rng.uniform(v["magnitude_low"], v["magnitude_high"]))
    sign = 1.0 if int(rng.integers(0, 2)) == 1 else -1.0
    out["v0_delta"] = sign * mag
    return out


def file_sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()
