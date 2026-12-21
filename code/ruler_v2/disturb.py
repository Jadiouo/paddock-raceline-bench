"""Disturbance sampling and off-model aggregation (SDD_v2 s4.6.2, s4.6.3, T.7.3, V2-R7, V2-R9).

* sample_disturbance(seed, cfg): in-model draw, byte-for-byte the v1 rule (params_v2/disturbance.yaml).
* sample_offmodel(seed, scenario): off-model draw (params_v2/offmodel.yaml): rng = numpy.random.default_rng(seed);
  one rng.uniform(lo, hi) per entry of the scenario's `factors` IN YAML ORDER; then n_start (uniform), the v0
  magnitude (uniform) and the v0 sign (+1 if int(rng.integers(0, 2)) == 1 else -1) exactly as in-model.
* wilson_lower, aggregate_offmodel: the R_valid / R_lo / R_slow aggregation (no combined score, V2-R9).
"""
import math

import numpy as np
import yaml

from . import PARAMS_DIR

Z95 = 1.959963984540054


def load_disturbance_cfg(params_dir=None):
    d = PARAMS_DIR if params_dir is None else params_dir
    with open(d / "disturbance.yaml") as f:
        return yaml.safe_load(f)


def load_offmodel_cfg(params_dir=None):
    d = PARAMS_DIR if params_dir is None else params_dir
    with open(d / "offmodel.yaml") as f:
        return yaml.safe_load(f)


def sample_disturbance(seed, cfg):
    """Deterministic in-model draw (v1 order): mu0_scale, CdA_scale, ClA_scale, n_start, v0 magnitude, v0 sign."""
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


def scenario_names(cfg=None):
    cfg = load_offmodel_cfg() if cfg is None else cfg
    return list(cfg["scenarios"].keys())


def _resolve(scenario, cfg):
    names = list(cfg["scenarios"].keys())
    if scenario in cfg["scenarios"]:
        return scenario
    hits = [n for n in names if n.split("_", 1)[0] == str(scenario) or n.split("_", 1)[1] == str(scenario)]
    if len(hits) != 1:
        raise KeyError(f"unknown off-model scenario {scenario!r}")
    return hits[0]


def sample_offmodel(seed, scenario, cfg=None, dcfg=None):
    """Return (factors, disturb) for one off-model run.
    factors = the drawn values by yaml name (record in the run JSON); disturb = the dict given to
    Simulator(..., disturb) (tied factors expanded; both mu0 axis scales always explicit; n_start, v0_delta)."""
    cfg = load_offmodel_cfg() if cfg is None else cfg
    dcfg = load_disturbance_cfg() if dcfg is None else dcfg
    name = _resolve(scenario, cfg)
    sc = cfg["scenarios"][name]
    rng = np.random.default_rng(int(seed))
    factors = {}
    for k, rg in sc["factors"].items():
        factors[k] = float(rng.uniform(rg["low"], rg["high"]))
    n_start = float(rng.uniform(dcfg["n_start"]["low"], dcfg["n_start"]["high"]))
    v = dcfg["v0_delta"]
    mag = float(rng.uniform(v["magnitude_low"], v["magnitude_high"]))
    sign = 1.0 if int(rng.integers(0, 2)) == 1 else -1.0
    disturb = {}
    tied = sc.get("tied", {})
    for k, val in factors.items():
        if k in tied:
            for tgt in tied[k]:
                disturb[tgt] = val
        else:
            disturb[k] = val
    disturb.setdefault("mu0_f_scale", 1.0)
    disturb.setdefault("mu0_r_scale", 1.0)
    disturb["n_start"] = n_start
    disturb["v0_delta"] = sign * mag
    return factors, disturb


def wilson_lower(k, n, z=Z95):
    """Wilson lower bound of the binomial proportion k/n (V2-R9): (p + z^2/2n - z sqrt(p(1-p)/n + z^2/4n^2)) / (1 + z^2/n)."""
    if n <= 0:
        return None
    p = k / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def aggregate_offmodel(runs, lap2_std, scenario_order=None):
    """runs: iterable of dicts with scenario, valid, lap2.  Returns R_valid, R_lo (Wilson 95%), R_slow
    (mean(lap2_run / lap2_std - 1) over valid runs; None if no valid run or lap2_std is None) and the per-scenario
    valid rates.  Never a single combined number."""
    runs = list(runs)
    n = len(runs)
    ok = [r for r in runs if r["valid"]]
    out = {"n": n, "valid": len(ok), "R_valid": (len(ok) / n) if n else None, "R_lo": wilson_lower(len(ok), n)}
    if ok and lap2_std:
        out["R_slow"] = sum(r["lap2"] / lap2_std - 1.0 for r in ok) / len(ok)
    else:
        out["R_slow"] = None
    order = scenario_order or sorted({r["scenario"] for r in runs})
    per = {}
    for sc in order:
        rs = [r for r in runs if r["scenario"] == sc]
        v = sum(1 for r in rs if r["valid"])
        per[sc] = {"n": len(rs), "valid": v, "rate": (v / len(rs)) if rs else None}
    out["per_scenario"] = per
    return out
