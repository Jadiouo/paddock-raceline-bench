"""Initial guess for the OCP: lap 2 of the ruler's reference controller, run in-process on the TARGET track.

NOTE (specialist study, allowed by the user's 2026-10-08 decision D-1/D-2; SDD_v2_RB 11): this runs the ruler's
Simulator on the target track.  That would be illegal for a generalist method (SDD_v2 6.2 point 3) and is only
acceptable here because B_study is an unranked specialist study.  Provide `quick_guess` (no rollout, a
quasi-steady speed profile from the reference controller's own table) for a rollout-free alternative.
"""
from .common import *  # noqa: F401,F403
from ruler_v2 import sim
from ruler_v2.controllers import reference as ref


def reference_lap(track_name):
    T, p = load(track_name)
    ctrl = ref.ReferenceController(track_name, p)
    res = sim.run_policy(ctrl.act, T, p, record=True)
    assert res["valid"], res["reason"]
    log = res["log"]
    c = {k: i for i, k in enumerate(res["log_cols"])}
    L = T.length
    m = (log[:, c["s_unw"]] >= L) & (log[:, c["s_unw"]] < 2 * L)
    lg = log[m]
    s = lg[:, c["s_unw"]] - L
    th = np.interp(s, T.s, np.unwrap(T.theta))     # unwrapped: np.interp across the +-pi jump gives garbage
    xi = (lg[:, c["psi"]] - th + np.pi) % (2 * np.pi) - np.pi
    o = np.argsort(s)
    g = lambda k: lg[o, c[k]]
    return dict(s=s[o], n=g("n"), xi=xi[o], vx=g("vx"), vy=g("vy"), r=g("r"), delta=g("delta"),
                Fx=g("Fx_cmd"), ax=g("ax"), ay=g("ay"), lap2=res["lap2"])
