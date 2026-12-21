"""V2-P11 (SDD_v2 T.4, r5 stratified sampling): full-derivative oracle comparison and 'every term matters'.

Reference [OR]: oracle.ref_derivs -- the contract rewritten term by term, independent of ruler_v2.  Tolerance TOL-ALG (class A).
Sampling (r5): 1500 uniform states (seed 11) + six strata of 250 rejection-sampled states each (candidate cap 400,000 per
stratum; exceeding it fails the test -- the lower bounds are never reduced).  Counts are re-measured on all 3000 states.
"""
import math
from functools import lru_cache

import numpy as np

from ruler_v2 import vehicle as veh
from ruler_v2.tests import oracle, phys_common as pc, tolerances

N_UNIFORM = 1500
N_PER_STRATUM = 250
CAND_CAP = 400000
SEED_UNIFORM = 11
MIN_COUNTS = {"brake_steer": 300, "lifted": 200, "lsd_at_limit": 200, "fuel_cut": 200, "traction_clip": 200, "shifting": 200}
STRATA = ("brake_steer", "lifted", "lsd_at_limit", "fuel_cut", "traction_clip", "shifting")
TAU_FRAC = 0.2                 # SDD: tau_s = 37 ms for 20 % of the states
DELTA_BRAKE_STEER = 0.1        # SDD: 'braking and |delta| > 0.1'


def _draw(rng, p):
    """one uniform sample in the V2-P11 box -> (x, u, aux)"""
    b = pc.BOX
    N = len(p["gears"])
    vx = rng.uniform(*b["vx"])
    vy = rng.uniform(*b["vy"])
    r = rng.uniform(*b["r"])
    d = rng.uniform(*b["delta"])
    F = rng.uniform(-p["Fb_max"], p["Fd_max"])
    ax = rng.uniform(*b["ax"])
    ay = rng.uniform(*b["ay"])
    k = int(rng.integers(1, N + 1))
    tau = 37 if rng.uniform() < TAU_FRAC else 0
    ks = (k + 1 if k < N else k - 1) if tau else k
    return np.array([0.0, 0.0, rng.uniform(-math.pi, math.pi), vx, vy, r]), (d, F), (ax, ay, k, ks, tau)


def _classes(x, u, aux, ws, p):
    """categories (by the ORACLE's wheel_state) of one state"""
    Fx_cmd = u[1]
    F_r = ws["F_r"]
    lam_hi = p["F_pre"] + p["k_pwr"] * F_r >= F_r / 2.0
    d = ws["diff"]
    return {
        "brake_steer": Fx_cmd < 0 and abs(u[0]) > DELTA_BRAKE_STEER,
        "lifted": float(np.min(ws["Fz"])) == 0.0,
        "lsd_at_limit": Fx_cmd >= 0 and F_r > 0 and lam_hi,
        "fuel_cut": ws["omega_e"] > p["omega_max"],
        "traction_clip": Fx_cmd >= 0 and F_r > 0 and (d["F_RL"] >= d["l_RL"] or d["F_RR"] >= d["l_RR"]),
        "shifting": aux[4] > 0,
    }


@lru_cache(maxsize=1)
def _sample():
    """(states, oracle ws list, per-stratum candidate counts); deterministic."""
    oP = oracle.load_params()
    states = []
    rng = np.random.default_rng(SEED_UNIFORM)
    for _ in range(N_UNIFORM):
        states.append(_draw(rng, oP))
    cand = {}
    for i, name in enumerate(STRATA):
        rng = np.random.default_rng(1000 + i)
        got, tried = 0, 0
        while got < N_PER_STRATUM:
            if tried >= CAND_CAP:
                cand[name] = None
                break
            s = _draw(rng, oP)
            tried += 1
            ws = oracle.ref_wheel_state(*s, oP)
            if _classes(*s, ws, oP)[name]:
                states.append(s)
                got += 1
        cand.setdefault(name, tried)
    return states, cand


def _rel(g, e):
    return float(np.max(np.abs(np.asarray(g) - np.asarray(e)) / (1.0 + np.abs(np.asarray(e)))))


def test_V2_P11_derivative_oracle_comparison(p, P, oP):
    """V2-P11: 3000 states (stratified, see module doc): the 7 components of derivs equal oracle.ref_derivs to TOL-ALG,
    and the six counting lower bounds hold on the whole sample."""
    states, cand = _sample()
    assert all(v is not None for v in cand.values())            # no stratum hit the 400,000-candidate cap
    assert len(states) == N_UNIFORM + len(STRATA) * N_PER_STRATUM == 3000
    counts = {name: 0 for name in STRATA}
    worst = 0.0
    comp = np.zeros(7)
    for x, u, aux in states:
        ws = oracle.ref_wheel_state(x, u, aux, oP)
        for name, hit in _classes(x, u, aux, ws, oP).items():
            counts[name] += int(hit)
        d, ax, ay = veh.derivs(x, u, aux, P)
        g = np.append(d, ax)
        e = oracle.ref_derivs(x, u, aux, oP)
        err = np.abs(g - e) / (1.0 + np.abs(e))
        comp = np.maximum(comp, err)
        worst = max(worst, float(np.max(err)))
    print("V2-P11 counts", counts, "candidates", cand, "worst component rel err", worst)
    for name in STRATA:
        assert counts[name] >= MIN_COUNTS[name]
    assert worst < tolerances.TOL_ALG
    assert float(np.max(comp)) < tolerances.TOL_ALG


def test_V2_P11_discrimination_one_term_missing(p, P, oP):
    """V2-P11 discrimination: each of the 12 'one term missing' oracle variants differs from the full oracle by > 1e-3
    (relative form) somewhere in the sample, so the comparison above can see every term."""
    states, _ = _sample()
    assert len(oracle.ALL_DROPS) == 12
    best = {d: 0.0 for d in oracle.ALL_DROPS}
    for x, u, aux in states:
        full = oracle.ref_derivs(x, u, aux, oP)
        for d in oracle.ALL_DROPS:
            best[d] = max(best[d], _rel(oracle.ref_derivs(x, u, aux, oP, drop=(d,)), full))
    print("V2-P11 discrimination", {k: round(v, 3) for k, v in best.items()})
    for d in oracle.ALL_DROPS:
        assert best[d] > tolerances.THR_P11_DISCRIM, d
