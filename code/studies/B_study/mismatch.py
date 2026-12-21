"""R-B4 model-mismatch cases (SDD_v2_RB 12.2).  專精研究，不排名 (specialist study, not ranked).

The mismatch is applied ONLY to the policy's own copy: `apply_params(p, case)` returns a perturbed copy of the parameter dict
the policy uses for its internal model (estimator, limiter, launch profile), and `ObsChannel` perturbs the five measured
channels n, dpsi, vx, vy, r (bias, delay, correlated noise).  The ruler is never touched.  One table, one id per case; the
table in SDD_v2_RB 12.2 is the same list.
"""
import math
from collections import deque

import numpy as np

NOISE_SEED = 20261009
OBS_KEYS = ("n", "dpsi", "vx", "vy", "r")
BIAS0 = dict(r=0.004, vy=0.15, vx_scale=1.005, n=0.08, dpsi=0.002)
NOISE0 = dict(r=0.004, vy=0.08, vx=0.15, n=0.03, dpsi=0.002)
PHI = 0.9


def _both(f, *ks):
    return {k: f for k in ks}


def _scale(c, a):
    """1 + a*(f-1) for every factor of a parameter-factor dict c (used for the 'combined' cases)."""
    return {k: 1.0 + a * (v - 1.0) for k, v in c.items()}


_COMB_A = dict(B_f=0.90, B_r=0.90, C_f=1.08, C_r=1.08, k_mu=1.2, h=1.06, lf=1.015, Iz=1.1, ClA=0.92, CdA=1.08)
_COMB_B = {k: 1.0 - (v - 1.0) for k, v in _COMB_A.items()}

# id -> dict(par={key: factor}, add={key: delta}, bias=scale, delay=steps, noise=scale)
CASES = {
    "M00": {},
    "M01": dict(par=_both(1.15, "B_f", "B_r")),
    "M02": dict(par=_both(0.85, "B_f", "B_r")),
    "M03": dict(par=_both(1.10, "C_f", "C_r")),
    "M04": dict(par=_both(0.90, "C_f", "C_r")),
    "M05": dict(par=_both(1.4, "E_f", "E_r")),
    "M06": dict(par=dict(B_f=1.15, B_r=0.85, C_f=0.92, C_r=1.08)),
    "M07": dict(par=dict(k_mu=1.4)),
    "M08": dict(par=dict(k_mu=0.6)),
    "M09": dict(par=dict(h=1.12)),
    "M10": dict(par=dict(h=0.88)),
    "M11": dict(par=dict(lf=1.03)),
    "M12": dict(par=dict(lf=0.97)),
    "M13": dict(par=dict(Iz=1.2)),
    "M14": dict(par=dict(Iz=0.8)),
    "M15": dict(add=dict(b_aero=0.04)),
    "M16": dict(add=dict(b_aero=-0.04)),
    "M17": dict(par=dict(ClA=1.15)),
    "M18": dict(par=dict(ClA=0.85)),
    "M19": dict(par=dict(CdA=1.15)),
    "M20": dict(par=dict(CdA=0.85)),
    "M21": dict(par=dict(F_pre=2.0, k_pwr=1.5)),
    "M22": dict(par=dict(F_pre=0.3, k_pwr=0.5)),
    "M23": dict(bias=1.0),
    "M24": dict(delay=1),
    "M25": dict(delay=3),
    "M26": dict(noise=1.0),
    "M27": dict(par=_COMB_A, delay=2, bias=0.5),
    "M28": dict(par=_COMB_B, delay=2, bias=-0.5),
    "M29": dict(par=_scale(_COMB_A, 1.5), delay=3, bias=0.75, noise=0.75),
}
# out-of-set delay probes (R-B4 revision): beyond the observer's hypothesis range 0..3 (development tracks only, never in IDS)
CASES["X04"] = dict(delay=4)
CASES["X05"] = dict(delay=5)
IDS = [k for k in CASES if k not in ("M00", "X04", "X05")]


def apply_params(p, case):
    """Perturbed copy of the parameter dict (policy-internal model).  lr = L - lf keeps the wheelbase."""
    c = CASES[case] if isinstance(case, str) else (case or {})
    q = dict(p)
    L = p["lf"] + p["lr"]
    for k, f in c.get("par", {}).items():
        q[k] = p[k] * f
    for k, d in c.get("add", {}).items():
        q[k] = p[k] + d
    if "lf" in c.get("par", {}):
        q["lr"] = L - q["lf"]
    return q


class ObsChannel:
    """Bias, correlated noise (AR(1)) and delay on the measured channels.  Own commands / discrete state pass unchanged."""

    def __init__(self, case):
        c = CASES[case] if isinstance(case, str) else (case or {})
        self.bias = float(c.get("bias", 0.0))
        self.delay = int(c.get("delay", 0))
        self.noise = float(c.get("noise", 0.0))
        self.active = bool(self.bias or self.delay or self.noise)
        self.rng = np.random.default_rng(NOISE_SEED)
        self.x = {k: 0.0 for k in OBS_KEYS}
        self.buf = deque(maxlen=self.delay + 1)

    def __call__(self, obs):
        if not self.active:
            return obs
        o = dict(obs)
        if self.noise:
            a = math.sqrt(1.0 - PHI * PHI)
            for k in OBS_KEYS:
                self.x[k] = PHI * self.x[k] + a * NOISE0[k] * self.noise * float(self.rng.normal())
                o[k] = o[k] + self.x[k]
        if self.bias:
            b = self.bias
            o["r"] += b * BIAS0["r"]; o["vy"] += b * BIAS0["vy"]; o["n"] += b * BIAS0["n"]; o["dpsi"] += b * BIAS0["dpsi"]
            o["vx"] *= 1.0 + b * (BIAS0["vx_scale"] - 1.0)
        if self.delay:
            self.buf.append({k: o[k] for k in OBS_KEYS})
            old = self.buf[0]
            for k in OBS_KEYS:
                o[k] = old[k]
        return o
