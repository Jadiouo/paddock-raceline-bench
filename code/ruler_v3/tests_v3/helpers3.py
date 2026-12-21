"""Shared helpers for the v3 analytic tests (vehicle-level driver with a constant or tabulated road)."""
import math

import numpy as np

import ruler_v3.params as p3
import ruler_v3.vehicle as v3
from ruler_v3.road import road_table

G = 9.80665


def lossless_params(**over):
    """No aero, no rolling resistance: only gravity, tyres and the commanded force act."""
    o = {"CdA": 0.0, "ClA": 0.0, "F_roll": 0.0, "dyn_body": False}      # body-roll dynamics are tested separately (test_v3_b.py)
    o.update(over)
    return p3.load_params(o)


def const_road(mu=0.0, phi=0.0, kv=0.0, kh=0.0, N=8, ds=1.0):
    """Constant road: tabulated at N points of spacing ds (periodic, so any s works)."""
    ones = np.ones(N)
    E = road_table(kh * ones, mu * ones, phi * ones, kv * ones)
    return E, float(ds), int(N), float(ds * N)


def run(P, x0, road, steps, delta=0.0, Fx=0.0, rs0=(0.0, 0.0, 0.0), k=1, h=1e-3, on_step=None):
    """RK4 steps of v3.step_core with constant controls.  x0 = (X, Y, psi, vx, vy, r).  Returns final state tuple and RS."""
    E, ds, N, L = road
    RS = np.zeros(5)
    RS[:len(rs0)] = rs0
    T3 = np.zeros(v3.N_T3)
    out = np.zeros(v3.N_OUT)
    X, Y, psi, vx, vy, r = x0
    ax = ay = 0.0
    kk, ks, tau = k, k, 0
    for i in range(steps):
        X, Y, psi, vx, vy, r, ax, ay, kk, ks, tau = v3.step_core(X, Y, psi, vx, vy, r, delta, Fx, ax, ay, kk, ks, tau, P, E, ds, N, L, RS, T3, h, out)
        if on_step is not None:
            on_step(i, (X, Y, psi, vx, vy, r, ax, ay), RS)
    return (X, Y, psi, vx, vy, r, ax, ay), RS


def wheel(P, vx, vy, r, ax, ay, road, delta=0.0, Fx=0.0, s=0.0, n=0.0, th=0.0, k=1, phib=0.0, phibd=0.0):
    E, ds, N, L = road
    T3 = np.zeros(v3.N_T3)
    T3[v3.T_TH] = th
    T3[v3.T_N] = n
    T3[v3.T_PHIB] = phib
    T3[v3.T_PHIBD] = phibd
    v3.road_at(E, ds, N, L, s, T3)
    out = np.zeros(v3.N_OUT)
    v3.wheel_core(vx, vy, r, delta, Fx, ax, ay, k, 0, P, T3, out)
    return out


def run_ay(P, x0, road, steps, ay, ax=0.0, rs0=(0.0, 0.0, 0.0, 0.0, 0.0), h=1e-3, record=False):
    """Tyre-free body driven by a PRESCRIBED held a_y / a_x (aux inputs of step_core, re-imposed every step): isolates the roll subsystem.
    Returns (state, RS, history) with history = array of (t, phi_b, phi_b_dot) per step when record."""
    E, ds, N, L = road
    RS = np.zeros(5)
    RS[:len(rs0)] = rs0
    T3 = np.zeros(v3.N_T3)
    out = np.zeros(v3.N_OUT)
    X, Y, psi, vx, vy, r = x0
    hist = []
    for i in range(steps):
        ay_i = ay(i * h) if callable(ay) else ay
        X, Y, psi, vx, vy, r, _, _, _, _, _ = v3.step_core(X, Y, psi, vx, vy, r, 0.0, 0.0, ax, ay_i, 1, 1, 0, P, E, ds, N, L, RS, T3, h, out)
        if record:
            hist.append(((i + 1) * h, RS[3], RS[4]))
    return (X, Y, psi, vx, vy, r), RS, np.array(hist)
