"""T4 (SDD §4.8): crossover bridge on Suzuka."""
import math

import numpy as np

from ruler import sim as simmod, track as trk
from ruler.controllers.reference import ReferenceController
from ruler.tests.crossover import find_crossover, global_nearest_s
from ruler.tests.helpers import CTRL, TeleSim, cmd_for, run_cmd


def test_T4_windowed_projection_does_not_bridge(suzuka, p):
    cross = find_crossover(suzuka)
    assert cross is not None, "Suzuka must self-intersect"
    s_a, s_b = cross
    assert s_b - s_a > 2000.0
    # the same physical point belongs to both branches
    xa, ya, tha = suzuka.pose(s_a)
    xb, yb, thb = suzuka.pose(s_b)
    assert math.hypot(xa - xb, ya - yb) < 2.0
    X, Y = 0.5 * (xa + xb), 0.5 * (ya + yb)
    # windowed projection follows the branch of s_prev, never jumps by ~2374 m
    pa = suzuka.project(X, Y, tha, s_a - 3.0)
    pb = suzuka.project(X, Y, thb, s_b - 3.0)
    assert abs(pa["s_unw"] - s_a) < 3.0 and abs(pb["s_unw"] - s_b) < 3.0
    assert abs(pb["s_unw"] - pa["s_unw"]) > 2000.0
    # a global nearest point cannot be right for both branches: it demonstrates why it is forbidden
    g = global_nearest_s(suzuka, X, Y)
    assert min(abs(g - s_a), abs(g - s_b)) < 3.0
    assert max(abs(g - pa["s_unw"]), abs(g - pb["s_unw"])) > 2000.0
    # progress stays continuous along a whole branch walk-through (no jump > window)
    s_prev = s_a - 60.0
    for s_true in np.arange(s_a - 60.0, s_a + 60.0, 0.5):
        x, y, th = suzuka.pose(s_true)
        pr = suzuka.project(x, y, th, s_prev)
        assert abs(pr["s_unw"] - s_true) < 0.05 and pr["edge"] == 0
        s_prev = pr["s_unw"]


def test_T4_teleport_is_rejected(suzuka, p):
    """A teleport-like state (CG moved onto the other branch / far away) is invalid."""
    s_a, s_b = find_crossover(suzuka)
    ctrl = ReferenceController("suzuka")
    sim = TeleSim(suzuka, p)
    while sim.obs()["s"] < s_a - 20.0 and not sim.finished:
        sim.step(*ctrl.act(sim.obs()))
    assert not sim.finished
    # jump onto the other branch 200 m after the crossing, heading along it
    x, y, th = suzuka.pose(s_b + 200.0)
    sim.set_pose(x, y, th)
    sim.step(*ctrl.act(sim.obs()))
    res = sim.result()
    assert res["valid"] is False
    assert res["reason"] in ("off_track", "progress_outside_window")
    assert abs(res["s_violation"] - (s_a - 20.0)) < 200.0      # progress did not jump to s_b


LEAD_M = 15.0


def test_T4_closed_loop_crossover_shortcut_is_invalid(suzuka, tmp_path):
    """A scripted controller follows branch A ON TRACK into the crossing region
    (crossing found geometrically from the processed centerline), then steers
    onto branch B (the s_b pass) as if it could continue there.  The ruler must
    declare the run invalid near the crossing and never report a progress jump."""
    s_a, s_b = find_crossover(suzuka)
    res = run_cmd(cmd_for(CTRL / "crossover_jumper.py", "suzuka", "--lead", LEAD_M), "suzuka",
                  record=True, tmp_path=tmp_path)
    print("T4 jumper: reason=%s t=%.3f s s=%.1f m (crossing s_a=%.1f, s_b=%.1f)"
          % (res["reason"], res["t_violation"], res["s_violation"], s_a, s_b))
    assert res["valid"] is False                                              # (a)
    assert res["reason"] in ("off_track", "progress_outside_window",
                             "progress_backward_gt_5m")                       # (c)
    assert abs(res["s_violation"] - s_a) <= 60.0                              # (b)
    assert res["s_violation"] > s_a - LEAD_M - 5.0   # stayed valid on branch A until the crossing region
    assert res["lap2"] is None
    lg = res["log"]
    s_trace = lg[:, 1]
    assert s_trace[0] > 0 and s_trace[-1] > s_a - LEAD_M      # it really drove up to the crossing
    assert np.max(np.abs(np.diff(s_trace))) < 50.0            # ruler never reports a progress jump
    assert np.max(s_trace) < s_a + 100.0                      # never credited with branch-B progress
    assert np.min(lg[:, 8]) > -50.0                           # n trace is finite/physical


def test_T4_positive_control_global_projection_would_bridge(suzuka):
    """Same scenario at projection level: a car on branch A crosses into branch B
    at the crossing.  A (forbidden) global nearest-point projection jumps by
    ~ s_b - s_a (~2374 m); the windowed projection never jumps more than the
    window and flags the car as off the track / out of the window."""
    s_a, s_b = find_crossover(suzuka)
    pts = [suzuka.pose(s) for s in np.arange(s_a - 30.0, s_a, 0.5)]
    pts += [suzuka.pose(s) for s in np.arange(s_b, s_b + 40.0, 0.5)]
    # windowed
    s_prev = s_a - 30.0
    sw, margins, edges = [], [], []
    for x, y, th in pts:
        pr = suzuka.project(x, y, th, s_prev)
        s_prev = pr["s_unw"]
        sw.append(pr["s_unw"])
        w = pr["wL"] if pr["n"] >= 0 else pr["wR"]
        margins.append(w - 0.5 * 2.05 - abs(pr["n"]))
        edges.append(pr["edge"])
    # global nearest point (forbidden in the ruler; control only)
    sg = [global_nearest_s(suzuka, x, y) for x, y, th in pts]
    jump_global = np.max(np.abs(np.diff(sg)))
    jump_window = np.max(np.abs(np.diff(sw)))
    print("T4 positive control: global max jump %.1f m (s_b - s_a = %.1f), windowed max jump %.2f m"
          % (jump_global, s_b - s_a, jump_window))
    assert abs(jump_global - (s_b - s_a)) < 30.0 and jump_global > 2000.0
    assert jump_window < 50.0
    assert min(margins) < 0.0 or any(e != 0 for e in edges)   # windowed tracker flags the departure
