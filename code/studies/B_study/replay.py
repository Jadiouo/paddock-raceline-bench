"""Open-loop replay pre-check (R-B1 -> R-B2).  專精研究，不排名; NOT a score.

Feeds the OCP's control sequence to ruler_v2.sim.Simulator through its PUBLIC interface only (constructor, obs,
step, result; no scoring mode, nothing written to eval_log / results).  How far does the car get before it leaves
the track (or the ruler rejects an input) when nothing corrects it?

Variants
  time : delta(t), Fx(t) from the OCP, indexed by simulated time (pure open loop).
  arc  : delta(s), Fx(s) indexed by the measured arc length s (position feedback only; labelled as such).
"+align": additionally a small open-loop steering offset during the first 0.3 s that rotates the heading from the
Simulator's xi = 0 to the OCP's xi(0) (the public interface cannot set the heading) -- labelled, not pure.
Both: start state set only through the public `disturb` keys (n_start, v0_delta) and a gear0 override of the
parameter dict; the command is rate-limited to 95% of the ruler's limits (needed because the ruler starts from
delta_prev = Fx_prev = 0); gear = best-gear schedule with +-1 steps, held when the ruler would reject the shift.
"""
import json
from .common import *  # noqa: F401,F403
from ruler_v2 import sim as rsim


def replay(res, variant="time", gear_hold=0.3, max_laps=2, align=False, t_align=0.3):
    p = prm.load_params()
    L = float(res["L"])
    X, dT = res["X"], res["dT"]
    s = res["s"]
    t_nodes = np.concatenate([[0.0], np.cumsum(dT)])
    Tl = t_nodes[-1]
    d_n = X[5]
    F_n = X[6]
    v0 = float(X[2, 0])
    xi0 = float(X[1, 0])
    g0 = int(best_gear(p, v0)[0])
    p2 = dict(p)
    p2["gear0"] = float(g0)
    T = trk.load_track(res["track"])
    sim = rsim.Simulator(T, p2, disturb={"n_start": float(X[0, 0]), "v0_delta": v0 - p["v0"]}, record=False,
                         laps=max_laps)
    rate_d = 0.95 * p["delta_dot_max"] * 0.02
    rate_f = 0.95 * p["Fx_dot_max"] * 0.02
    dprev, fprev = 0.0, 0.0
    last_shift_t = -1e9
    trace = []
    k = 0
    while not sim.finished:
        o = sim.obs()
        if variant == "time":
            tt = o["t"] % Tl
            dt_, ft_ = np.interp(tt, t_nodes, np.concatenate([d_n, [d_n[0]]])), \
                np.interp(tt, t_nodes, np.concatenate([F_n, [F_n[0]]]))
        else:
            ss = o["s"]
            dt_ = np.interp(ss, np.concatenate([s, [L]]), np.concatenate([d_n, [d_n[0]]]))
            ft_ = np.interp(ss, np.concatenate([s, [L]]), np.concatenate([F_n, [F_n[0]]]))
        if align and o["t"] < t_align:       # heading pre-alignment: Simulator starts with xi = 0, the OCP state has xi0 != 0
            dt_ = dt_ + xi0 * (p["lf"] + p["lr"]) / (max(v0, 1.0) * t_align)
        d = float(np.clip(dt_, dprev - rate_d, dprev + rate_d))
        F = float(np.clip(ft_, fprev - rate_f, fprev + rate_f))
        F = float(np.clip(F, -p["Fb_max"], p["Fd_max"]))
        g = o["gear"]
        if o["shift_left_ms"] > 0:
            gc = o["gear_target"]
        else:
            gd = int(best_gear(p, max(o["vx"], 2.0))[0])
            gc = g
            if o["t"] - last_shift_t > gear_hold:
                if gd > g:
                    gc = g + 1
                elif gd < g:
                    gc = g - 1
            if gc != g:
                rsn = sim.check_inputs(d, F, int(gc))
                if rsn is not None and rsn.startswith("input_gear"):
                    gc = g
                else:
                    last_shift_t = o["t"]
        sim.step(d, F, int(gc))
        dprev, fprev = d, F
        if k % 10 == 0:
            trace.append((o["t"], o["s"] + L * o["lap"], o["n"], o["vx"], d, F))
        k += 1
    r = sim.result()
    tr = np.array(trace)
    s_unw = float(sim.S[rsim.S_SUNW])
    return dict(variant=variant + ("+align" if align else ""), valid=bool(r["valid"]), reason=r["reason"], t_end=float(r["t_end"]),
                s_end=s_unw, dist_m=s_unw, frac_of_lap=s_unw / L, lap2=r["lap2"], min_margin=r["min_margin"],
                t_violation=r["t_violation"], s_violation=r["s_violation"], n_shifts=r["n_shifts"],
                banner=BANNER, note="pre-check, not a score; not written to eval_log"), tr


if __name__ == "__main__":
    import sys
    z = np.load(sys.argv[1])
    meta = json.loads(open(sys.argv[1].replace(".npz", ".json")).read())
    res = {k: z[k] for k in z.files}
    res.update(track=meta["track"], L=meta["L"])
    for v in ("time", "arc"):
        out, tr = replay(res, v)
        print(json.dumps({k: out[k] for k in out if k != "note"}, default=float))
