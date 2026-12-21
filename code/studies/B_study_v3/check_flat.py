"""lambda = 0 consistency: the v3 dynamics with a flat road table equal ocp_v2's M1 dynamics (random states), to rounding."""
import numpy as np
import casadi as ca
from studies.B_study.common import *  # noqa
from studies.B_study import ocp_v2
from studies.B_study_v3 import ocp_v3
T, p = load("zandvoort")
d2 = ocp_v2.make_dynamics(p, "M1", 1.0, True, True)
d3 = ocp_v3.make_dynamics(p, 1.0, True, True)
rng = np.random.default_rng(1)
worst = 0.0
for _ in range(200):
    x = np.array([rng.uniform(-3, 3), rng.uniform(-.2, .2), rng.uniform(15, 70), rng.uniform(-2, 2), rng.uniform(-.5, .5), rng.uniform(-.2, .2), rng.uniform(-8e3, 1e4)])
    u = np.array([rng.uniform(-.3, .3), rng.uniform(-5e4, 5e4)]); al = np.array([rng.uniform(-8, 8), rng.uniform(-8, 8)]); kap = rng.uniform(-.02, .02)
    a = [np.array(v).ravel() for v in d2(x, u, al, kap)]
    b = [np.array(v).ravel() for v in d3(x, u, al, np.array([kap, 0.0, 1.0, 0.0, 1.0, 0.0, kap]))]
    for u_, v_ in zip(a, b):
        worst = max(worst, float(np.max(np.abs(u_ - v_) / (1.0 + np.abs(u_)))))
print("max relative difference v2 vs v3(flat):", worst)
assert worst < 1e-12
