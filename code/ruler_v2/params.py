"""Loading of params_v2/gt3.yaml (SDD_v2 s5, T.1.10).

`load_params(overrides)` returns a dict; `params_array(p)` packs it into ONE flat float64 vector for the
numba kernels: scalars in SCALAR_NAMES order, then a fixed-size tail (gears, torque curve).
The controller never gets the overrides entry point (T.1.10).
"""
import numpy as np
import yaml

from . import PARAMS_DIR

SCALAR_NAMES = [
    "m", "Iz", "lf", "lr", "h", "width", "CdA", "ClA", "b_aero", "P_max",
    "Fd_max", "Fb_max", "beta_brake", "mu0_f", "mu0_r", "k_mu", "Fz0",
    "B_f", "C_f", "E_f", "B_r", "C_r", "E_r",
    "delta_max", "delta_dot_max", "Fx_dot_max", "rho", "g", "F_roll", "v0",
    "t_f", "t_r", "h_rf", "h_rr", "roll_dist_f",
    "omega_idle", "omega_max", "i_f", "R_w", "eta", "t_shift", "gear0",
    "F_pre", "k_pwr", "v_eps",
]
STRUCT_NAMES = ["lat_transfer", "engine_model", "torque_curve", "gears"]
PARAM_NAMES = SCALAR_NAMES + STRUCT_NAMES

MAXG = 12     # max number of gears the kernel vector holds
MAXT = 64     # max torque-curve nodes

# flat vector layout
IDX = {n: i for i, n in enumerate(SCALAR_NAMES)}
(P_M, P_IZ, P_LF, P_LR, P_H, P_WIDTH, P_CDA, P_CLA, P_BAERO, P_PMAX,
 P_FDMAX, P_FBMAX, P_BETA, P_MU0F, P_MU0R, P_KMU, P_FZ0,
 P_BF, P_CF, P_EF, P_BR, P_CR, P_ER,
 P_DMAX, P_DDMAX, P_FXDMAX, P_RHO, P_G, P_FROLL, P_V0,
 P_TF, P_TR, P_HRF, P_HRR, P_RHOF,
 P_WIDLE, P_WMAX, P_IF, P_RW, P_ETA, P_TSHIFT, P_GEAR0,
 P_FPRE, P_KPWR, P_VEPS) = range(len(SCALAR_NAMES))
NS = len(SCALAR_NAMES)
P_LATON = NS            # 1.0 = on
P_ENGMODEL = NS + 1     # 0 = torque_curve, 1 = const_power
P_NGEARS = NS + 2
P_GEARS = NS + 3                  # MAXG entries
P_NTC = P_GEARS + MAXG
P_TCW = P_NTC + 1                 # MAXT entries (omega)
P_TCT = P_TCW + MAXT              # MAXT entries (torque)
P_LEN = P_TCT + MAXT

V_ROLL = 0.5          # SDD_v2 s5.1 fixed constants (not parameters)
V_SLIP_MIN = 1.0
H_STEP = 1e-3
DT_CTRL = 0.02


def _onoff(x):
    if isinstance(x, bool):
        return x
    s = str(x).strip().lower()
    if s in ("on", "true", "1", "yes"):
        return True
    if s in ("off", "false", "0", "no"):
        return False
    raise ValueError(f"lat_transfer must be on/off, got {x!r}")


def load_params(overrides=None, params_dir=None):
    """Dict of all parameters.  `overrides` keys must be in PARAM_NAMES."""
    d = PARAMS_DIR if params_dir is None else params_dir
    with open(d / "gt3.yaml") as f:
        raw = yaml.safe_load(f)
    missing = [k for k in PARAM_NAMES if k not in raw]
    if missing:
        raise KeyError(f"params_v2/gt3.yaml missing keys: {missing}")
    p = {k: float(raw[k]) for k in SCALAR_NAMES}
    p["lat_transfer"] = "on" if _onoff(raw["lat_transfer"]) else "off"
    p["engine_model"] = str(raw["engine_model"])
    p["torque_curve"] = [[float(a), float(b)] for a, b in raw["torque_curve"]]
    p["gears"] = [float(g) for g in raw["gears"]]
    if overrides:
        bad = [k for k in overrides if k not in PARAM_NAMES]
        if bad:
            raise KeyError(f"unknown override keys: {bad}")
        for k, v in overrides.items():
            if k == "lat_transfer":
                p[k] = "on" if _onoff(v) else "off"
            elif k == "engine_model":
                p[k] = str(v)
            elif k == "torque_curve":
                p[k] = [[float(a), float(b)] for a, b in v]
            elif k == "gears":
                p[k] = [float(g) for g in v]
            else:
                p[k] = float(v)
    return p


def n_gears(p):
    return len(p["gears"])


def params_array(p):
    """Flat float64 kernel vector (layout above)."""
    gears = p["gears"]
    tc = p["torque_curve"]
    if len(gears) > MAXG or len(tc) > MAXT:
        raise ValueError("too many gears / torque nodes for the kernel vector")
    if p["engine_model"] not in ("torque_curve", "const_power"):
        raise ValueError("engine_model must be torque_curve or const_power")
    v = np.zeros(P_LEN, dtype=np.float64)
    for i, k in enumerate(SCALAR_NAMES):
        v[i] = p[k]
    v[P_LATON] = 1.0 if _onoff(p["lat_transfer"]) else 0.0
    v[P_ENGMODEL] = 0.0 if p["engine_model"] == "torque_curve" else 1.0
    v[P_NGEARS] = len(gears)
    v[P_GEARS:P_GEARS + len(gears)] = gears
    v[P_NTC] = len(tc)
    for i, (w, t) in enumerate(tc):
        v[P_TCW + i] = w
        v[P_TCT + i] = t
    return v
