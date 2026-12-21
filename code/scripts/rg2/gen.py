"""Parametric track generator (straights + clothoid-arc-clothoid corners, closed by Gauss-Newton).

Calibration: data_aux/calib_train.json only (built by calib.py from the 17 TRAINING tracks).  No validation- or
test-group statistic is used here.  Deterministic: attempt `a` of slot `i` uses numpy PCG64(seed=[BASE_SEED, i, a]).

Element model (signed curvature kappa(s) is piecewise linear):
  straight_i : kappa = kg_i (|kg| < 0.002, "gentle" curvature drawn from the train straights), length l_i
  corner_j   : kappa ramps (|dkappa/ds| = rate) from kg_{j-1} to sigma_j*kp, holds, ramps to kg_j; net turn theta_j.
Closure: sum of signed turns = +-2 pi and end point = start point, solved by min-norm Gauss-Newton on
(log l_i, log c) where c scales all corner turns; weights keep the sampled distribution almost intact.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (ROOT, KAPPA_KIN, RAW_DS, W_MIN, LEN_MIN, LEN_MAX, STRAIGHT_MAX, RUNUP_MIN, limit_slope)  # noqa: E402

BASE_SEED = 20261015
KP_CAP = 0.112            # just below kappa_kin = 0.1165 (hard floor R_kin); train max is 0.174, so the tail is truncated at R_kin
KP_MIN = 0.0025
L_STRAIGHT_MIN = 15.0
STRAIGHT_SCALE = 0.72     # train-only calibration of the straight share: first pilot gave 0.76 vs train 0.61
H = 0.25                  # integration step [m]

CAL = json.loads((ROOT / "data_aux" / "calib_train.json").read_text())
CK = np.array(CAL["corner_kp"]); CT = np.array(CAL["corner_theta"]); CR = np.array(CAL["corner_rate"])
SL = np.array(CAL["straight_len"]); KG = np.array(CAL["straight_kg"]); DK25 = np.array(CAL["straight_dk25"]); WM = np.array(CAL["width_mean"])
LN = np.log(np.array(CAL["length"]))


def corner_shape(kp, theta, a, kin, kout):
    """(r1, hold, r2, kp_eff) of a corner of net turn theta (positive direction); kin/kout already sign-normalised."""
    ramps = (2 * kp * kp - kin * kin - kout * kout) / (2 * a)
    hold = (theta - ramps) / kp
    if hold < 0:
        kp = math.sqrt(a * theta + 0.5 * (kin * kin + kout * kout))
        hold = 0.0
    return (kp - kin) / a, hold, (kp - kout) / a, kp


def keypoints(l, cor, kv, sig, c):
    """kv[i] = curvature knot values of straight i (equally spaced in its length, ~25 m apart)."""
    s = 0.0
    S = []; K = []
    for i in range(len(l)):
        fr = np.linspace(0.0, 1.0, len(kv[i]))
        S += list(s + fr * l[i]); K += list(kv[i])
        s += l[i]
        if i < len(cor):
            kp, th, a = cor[i]
            sg = sig[i]
            r1, h, r2, kpe = corner_shape(kp, th * c, a, sg * kv[i][-1], sg * kv[i + 1][0])
            S += [s + r1, s + r1 + h, s + r1 + h + r2]
            K += [sg * kpe, sg * kpe, kv[i + 1][0]]
            s += r1 + h + r2
    return np.array(S), np.array(K)


def integrate(l, cor, kg, sig, c):
    S, K = keypoints(l, cor, kg, sig, c)
    # straight i+1 start is the last corner keypoint; the straight's own (s, kg) pair duplicates it harmlessly
    order = np.argsort(S, kind="stable")
    S, K = S[order], K[order]
    n = int(math.ceil(S[-1] / H))
    sg = np.linspace(0.0, S[-1], n + 1)
    k = np.interp(sg, S, K)
    h = sg[1] - sg[0]
    th = np.concatenate([[0.0], np.cumsum(0.5 * (k[1:] + k[:-1]) * h)])
    mid = 0.5 * (th[1:] + th[:-1])
    x = np.concatenate([[0.0], np.cumsum(np.cos(mid) * h)])
    y = np.concatenate([[0.0], np.cumsum(np.sin(mid) * h)])
    return sg, x, y, th, k


def close_loop(l0, cor, kg, sig, orient, iters=60):
    """Min-norm Gauss-Newton on p = (log l_i, log c).  Returns (l, c, ok)."""
    n = len(l0)
    p = np.concatenate([np.log(l0), [0.0]])

    def res(p):
        l = np.exp(p[:-1]); c = math.exp(p[-1])
        sg_, x, y, th, _ = integrate(l, cor, kg, sig, c)
        return np.array([x[-1], y[-1], 100.0 * (th[-1] - 2 * math.pi * orient)])

    r = res(p)
    for it in range(iters):
        if abs(r[0]) < 2e-3 and abs(r[1]) < 2e-3 and abs(r[2]) < 1e-4:
            return np.exp(p[:-1]), math.exp(p[-1]), True
        J = np.empty((3, len(p)))
        for j in range(len(p)):
            q = p.copy(); q[j] += 1e-5
            J[:, j] = (res(q) - r) / 1e-5
        W = np.ones(len(p)); W[-1] = 4.0                       # moving the global turn scale costs more than a straight
        JW = J / W[None, :]
        step = -(JW.T @ np.linalg.solve(JW @ JW.T + 1e-9 * np.eye(3), r)) / W
        step = np.clip(step, -0.5, 0.5)
        p = p + step
        r = res(p)
        if abs(p[-1]) > 0.7:
            return None, None, False
    return None, None, False


def assign_signs(rng, theta, orient, p_same):
    """Markov signs (persistence p_same from train), then annealed flips so that sum(sign*theta) ~ 2 pi * orient."""
    n = len(theta)
    sg = np.empty(n)
    sg[0] = rng.choice([-1.0, 1.0])
    for i in range(1, n):
        sg[i] = sg[i - 1] if rng.random() < p_same else -sg[i - 1]
    tgt = 2 * math.pi * orient
    for _ in range(3000):
        err = float(np.dot(sg, theta) - tgt)
        if abs(err) < 0.03:
            break
        i = int(rng.integers(n))
        e2 = err - 2 * sg[i] * theta[i]
        if abs(e2) < abs(err):
            sg[i] = -sg[i]
    return sg


def straight_knots(rng, length):
    """Curvature knots along a straight: start value from the train straight curvatures, then a random walk whose
    25 m increments are bootstrapped (random sign) from the train straights; clipped to |kappa| < 0.0019."""
    n = max(2, int(math.ceil(length / 25.0)) + 1)
    v = np.empty(n)
    v[0] = float(rng.choice(KG)) * rng.choice([-1, 1])
    for j in range(1, n):
        v[j] = np.clip(v[j - 1] + float(rng.choice(DK25)) * rng.choice([-1, 1]), -0.0019, 0.0019)
    return v


def sample_track(rng):
    """One attempt.  Returns dict(x, y, wR, wL, info) or None (closure / sampling failure)."""
    Lt = float(np.clip(np.exp(rng.normal(LN.mean(), LN.std(ddof=1))), 2300.0, 6800.0))
    orient = rng.choice([-1.0, 1.0])
    # first straight (start line -> first corner) >= RUNUP_MIN + margin, drawn from the train straights >= 250 m
    big = SL[SL >= RUNUP_MIN + 40]
    l = [max(RUNUP_MIN + 25, STRAIGHT_SCALE * float(rng.choice(big)) * math.exp(rng.normal(0, 0.12)))]
    cor = []; kg = [straight_knots(rng, l[0])]
    tot = l[0]
    while tot < Lt:
        j = int(rng.integers(len(CK)))
        kp = float(np.clip(CK[j] * math.exp(rng.normal(0, 0.08)), KP_MIN, KP_CAP))
        th = float(CT[j] * math.exp(rng.normal(0, 0.15)))
        a = float(CR[j] * math.exp(rng.normal(0, 0.15)))
        if th < 0.05:
            continue
        cor.append((kp, th, a))
        li = max(L_STRAIGHT_MIN, STRAIGHT_SCALE * float(rng.choice(SL)) * math.exp(rng.normal(0, 0.15)))
        l.append(li)
        kg.append(straight_knots(rng, li))
        _, h, _, _ = corner_shape(kp, th, a, 0.0, 0.0)
        tot += li + 2 * kp / a + h
    if len(cor) < 6:
        return None
    sig = assign_signs(rng, np.array([c[1] for c in cor]), orient, CAL["p_same_sign"])
    if abs(float(np.dot(sig, [c[1] for c in cor])) - 2 * math.pi * orient) > 0.5:
        return None
    lo, c, ok = close_loop(np.array(l), cor, kg, sig, orient)
    if not ok:
        return None
    if lo.min() < L_STRAIGHT_MIN * 0.5 or lo[0] < RUNUP_MIN + 5 or lo[0] + lo[-1] > STRAIGHT_MAX:
        return None
    sg_, x, y, th, k = integrate(lo, cor, kg, sig, c)
    S = sg_[-1]
    if not (LEN_MIN <= S <= LEN_MAX):
        return None
    M = int(round(S / RAW_DS))
    sq = np.arange(M) * (S / M)
    xs, ys = np.interp(sq, sg_, x), np.interp(sq, sg_, y)
    # widths: W0 from the train per-track mean widths (Gaussian KDE, bw 1.2 m) floored at 12 m, plus a smooth
    # upward modulation (amplitude <= 2.5 m, spatial period >= 300 m); then the circular slope limiter.
    W0 = max(W_MIN, float(rng.choice(WM) + rng.normal(0, 1.2)))
    amp = float(rng.uniform(0.0, 2.5))
    ph = rng.uniform(0, 2 * math.pi, 2); per = rng.uniform(300.0, 900.0, 2)
    mod = 0.5 * (np.sin(2 * math.pi * sq / per[0] + ph[0]) + np.sin(2 * math.pi * sq / per[1] + ph[1])) * 0.5 + 0.5
    w = limit_slope(W0 + amp * mod, S / M)
    return dict(x=xs, y=ys, wR=w / 2, wL=w / 2,
                info=dict(length_target=Lt, n_corners=len(cor), orient=float(orient), W0=W0, amp=amp, c_scale=c))


def generate_slot(i, attempt_start=0, max_attempts=400):
    """Yield (attempt, sample) for slot i in a fixed order; the caller applies the validators and keeps the first
    accepted one.  Pure function of (BASE_SEED, i, attempt)."""
    for a in range(attempt_start, max_attempts):
        rng = np.random.Generator(np.random.PCG64([BASE_SEED, i, a]))
        s = sample_track(rng)
        if s is not None:
            yield a, s
