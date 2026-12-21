"""Plausibility checks of an OCP solution against the ruler's own vehicle code (read-only use).  專精研究，不排名.

* every node is re-evaluated with ruler_v2.vehicle.wheel_state / derivs (same equations the Simulator integrates);
* wheel loads >= 0, friction-ellipse usage = hypot(Fx_w, Fy_w) / (mu_w Fz_w) <= 1 (checked on the ruler's own
  numbers, which already contain the ruler's clips);
* model-vs-ruler mismatch of (a_x, a_y, vx_dot, vy_dot, r_dot) at the nodes;
* maximum speed vs the speed that parameters give (best-gear drive force = drag + rolling).
"""
import json
from .common import *  # noqa: F401,F403
from . import ocp_v2


def node_check(res, p=None):
    p = p or prm.load_params()
    P = prm.params_array(p)
    X, U, AL = res["X"], res["U"], res["AL"]
    N = X.shape[1]
    model = res["model"]
    dyn = ocp_v2.make_dynamics(p, model, res.get("mu_scale", 1.0), res.get("lsd", True), res.get("lat", True))
    Tr = trk.load_track(res["track"])
    kap = ocp_v2.periodic_interp(res["s"], Tr.s, Tr.kappa, res["L"])
    gear = best_gear(p, np.maximum(X[2], 2.0))
    out = dict(Fz_min=np.inf, usage_max=0.0, q_max=0.0, dax=[], day=[], dvx=[], dvy=[], dr=[], Fz=[], use=[],
               Fr_over_Feng=[])
    for i in range(N):
        n, xi, vx, vy, r, dl, Fx = X[:, i]
        ax = AL[0, i]
        ay = AL[1, i] if AL.shape[0] > 1 else 0.0
        ws = veh.wheel_state([0, 0, 0, vx, vy, r], (dl, Fx), (ax, ay, int(gear[i]), int(gear[i]), 0), P)
        lim = ws["lim"]
        use = np.hypot(ws["Fx"], ws["Fy"]) / np.maximum(lim, 1e-9)
        out["Fz"].append(ws["Fz"])
        out["use"].append(use)
        out["Fz_min"] = min(out["Fz_min"], float(ws["Fz"].min()))
        out["usage_max"] = max(out["usage_max"], float(use.max()))
        out["q_max"] = max(out["q_max"], float(np.max(np.abs(ws["Fx"]) / np.maximum(lim, 1e-9))))
        out["Fr_over_Feng"].append(Fx / max(ws["F_eng"], 1.0) if Fx > 0 else 0.0)
        # compare the OCP's dynamics with the ruler's at this node (same ax, ay held)
        xd, _, _ = veh.derivs([0, 0, 0, vx, vy, r], (dl, Fx), (ax, ay, int(gear[i]), int(gear[i]), 0), P)
        al = AL[:, i]
        d, dt, resid, aux = dyn(X[:, i], U[:, i], al, kap[i])
        sdot = 1.0 / float(dt)
        dxdt = np.array(d).ravel() * sdot
        out["dvx"].append(dxdt[2] - xd[3])
        out["dvy"].append(dxdt[3] - xd[4])
        out["dr"].append(dxdt[4] - xd[5])
        out["dax"].append(ws["a_x"] - ax)
        out["day"].append(ws["a_y"] - ay)
    res_out = {k: (v if not isinstance(v, list) else None) for k, v in out.items()}
    arr = {k: np.array(out[k]) for k in ("dax", "day", "dvx", "dvy", "dr")}
    summ = dict(Fz_min_N=out["Fz_min"], ellipse_usage_max=out["usage_max"], q_max=out["q_max"],
                min_Fz_over_all_nodes_nonneg=bool(out["Fz_min"] >= 0.0),
                ellipse_usage_le_1=bool(out["usage_max"] <= 1.0 + 1e-6),
                Fx_cmd_over_F_eng_max=float(np.max(out["Fr_over_Feng"])))
    for k, a in arr.items():
        summ[f"{k}_rms"] = float(np.sqrt(np.mean(a ** 2)))
        summ[f"{k}_maxabs"] = float(np.abs(a).max())
    vtop = top_speed(p)
    summ.update(vx_max=float(X[2].max()), v_top_params=float(vtop), vx_max_over_top=float(X[2].max() / vtop),
                lap_T_ocp=float(res["T"]), Fz_min_wheel=int(np.argmin(np.array(out["Fz"]).min(axis=0))))
    return summ, out


def straight_accel_topspeed(p=None, t_end=120.0):
    """Ruler-side top speed: full throttle on a straight with the best-gear schedule, public vehicle.rk4_step only."""
    p = p or prm.load_params()
    P = prm.params_array(p)
    x = np.array([0, 0, 0, 20.0, 0, 0.0])
    aux = (0.0, 0.0, 2, 2, 0)
    h = 1e-3
    k = 2
    tau = 0
    v_hist = []
    for it in range(int(t_end / h)):
        if tau == 0 and it % 20 == 0:
            kb = int(best_gear(p, max(x[3], 2.0))[0])
            if kb != aux[2] and abs(kb - aux[2]) == 1 and kb > aux[2]:
                aux = (aux[0], aux[1], aux[2], kb, int(round(p["t_shift"] / h)))
        x, aux = veh.rk4_step(x, (0.0, p["Fd_max"]), aux, P, h)
        tau = aux[4]
        if it % 1000 == 0:
            v_hist.append(x[3])
    return float(x[3]), v_hist


if __name__ == "__main__":
    import sys
    z = np.load(sys.argv[1])
    meta = json.loads(open(sys.argv[1].replace(".npz", ".json")).read())
    res = {k: z[k] for k in z.files}
    res.update({k: meta[k] for k in ("model", "track", "T", "mu_scale", "lsd", "lat") if k in meta})
    res["L"] = float(meta["L"])
    summ, _ = node_check(res)
    print(json.dumps(summ, indent=1))


def ocp_top_speed(p=None, lsd=True):
    """Terminal speed of the OCP's own longitudinal model on a straight: root of vx_dot(v, Fx = F_raw_env(v)) = 0.
    (Uses the pre-computed best-gear envelope WITHOUT the shift-loss dips, which only act while accelerating through
    a shift speed.)"""
    p = p or prm.load_params()
    dyn = ocp_v2.make_dynamics(p, "M1", 1.0, lsd, 1.0)
    env = envelope(p)
    from scipy.optimize import brentq

    def f(v):
        Fx = float(np.interp(v, env["v"], env["F_smooth"]))
        Fx = min(Fx, p["Fd_max"])
        x = np.array([0, 0, v, 0, 0, 0, Fx])
        d, dt, res, aux = dyn(x, [0, 0], [0.0, 0.0], 0.0)
        return float(d[2]) / float(dt)          # = vx_dot (dxds*sdot)
    return brentq(f, 60.0, 90.0)
