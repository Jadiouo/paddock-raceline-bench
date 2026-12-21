"""Post-processing of one OCP solution: plausibility checks, open-loop replay, trajectory CSV, figure, summary JSON.
專精研究，不排名.  Usage: python -m studies.B_study.finalize --track suzuka --tag F2_ds3_m0.2"""
import argparse
import csv
import json
from .common import *  # noqa: F401,F403
from . import checks, replay

REF = {"suzuka": 176.268}      # reference controller lap2 (results_v2/report.md, official-format run; SDD_v2_RB 3)
V1B = {"suzuka": 121.833}      # v1 method B (single-track car; NOT comparable, different vehicle model)


def load_res(track, tag):
    d = OUT_ROOT / track
    z = np.load(d / f"{tag}.npz")
    meta = json.loads((d / f"{tag}.json").read_text())
    res = {k: z[k] for k in z.files}
    res.update({k: v for k, v in meta.items() if k not in res})
    return res, meta, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--no-replay", action="store_true")
    a = ap.parse_args()
    res, meta, d = load_res(a.track, a.tag)
    p = prm.load_params()
    summ, det = checks.node_check(res, p)
    X = res["X"]
    t_nodes = np.concatenate([[0.0], np.cumsum(res["dT"])])[:-1]
    gear = best_gear(p, np.maximum(X[2], 2.0))
    Fz = np.array(det["Fz"])
    use = np.array(det["use"])
    cols = ["s", "t", "n", "xi", "vx", "vy", "r", "delta", "Fx_cmd", "gear", "ax", "ay",
            "Fz_FL", "Fz_FR", "Fz_RL", "Fz_RR", "use_FL", "use_FR", "use_RL", "use_RR"]
    rows = np.column_stack([res["s"], t_nodes, X[0], X[1], X[2], X[3], X[4], X[5], X[6], gear, res["AL"][0],
                            res["AL"][1] if res["AL"].shape[0] > 1 else np.zeros(X.shape[1]), Fz, use])
    with open(d / f"{a.tag}.traj.csv", "w", newline="") as f:
        f.write(f"# {BANNER}; OCP trajectory (prediction), not a ruler measurement\n")
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(np.round(rows, 5))
    tsf = OUT_ROOT / "top_speed.json"
    if not tsf.exists():
        vsim, _ = checks.straight_accel_topspeed(p)
        tsf.write_text(json.dumps(dict(banner=BANNER, v_top_params_mps=top_speed(p), v_top_ocp_model_mps=checks.ocp_top_speed(p),
                                       v_top_ruler_straight_sim_mps=vsim,
                                       note="params: best-gear F_eng(ruler f_eng) = drag + rolling; sim: ruler vehicle.rk4_step full throttle 120 s"), indent=1))
    summ["top_speed"] = json.loads(tsf.read_text())
    out = dict(banner=BANNER, track=a.track, tag=a.tag, model=meta["model"], T_ocp_s=meta["T"], status=meta["status"],
               success=meta["success"], iterations=meta["iters"], solve_wall_s=meta["wall"], inf_pr=meta["inf_pr"],
               ds_m=meta["ds"], N=meta["N"], margin_m=meta["margin"], alpha_max=meta["alpha_max"],
               alpha_max_r=meta["alpha_max_r"], lsd=meta["lsd"], lat=meta["lat"], checks=summ,
               ref_controller_lap2_s=REF.get(a.track), v1_B_lap_s=V1B.get(a.track),
               note="T_ocp is a PREDICTION (inference). v1 B used a single-track car: not comparable.")
    if not a.no_replay:
        rp = {}
        for v, al in (("time", False), ("arc", False), ("time", True), ("arc", True)):
            r, tr = replay.replay(res, v, align=al)
            r.pop("note", None)
            v = v + ("+align" if al else "")
            rp[v] = r
            np.savetxt(d / f"{a.tag}.replay_{v}.csv", tr, delimiter=",", header="t,s_unw,n,vx,delta,Fx", comments="")
            L = float(res["L"])
            dev = {}
            for sq in (50, 100, 200, 300, 400, 500, 750, 1000):
                if len(tr) and tr[-1, 1] >= sq:
                    n_sim = float(np.interp(sq, tr[:, 1], tr[:, 2])); v_sim = float(np.interp(sq, tr[:, 1], tr[:, 3]))
                    n_ocp = float(np.interp(sq % L, res["s"], X[0])); v_ocp = float(np.interp(sq % L, res["s"], X[2]))
                    dev[str(sq)] = dict(dn_m=n_sim - n_ocp, dvx_mps=v_sim - v_ocp)
            r["deviation_vs_ocp_at_s"] = dev
        out["open_loop_replay"] = rp
    (d / f"{a.tag}.summary.json").write_text(json.dumps(out, indent=1, default=float))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(4, 1, figsize=(11, 9), sharex=True)
        ax[0].plot(res["s"], X[2]); ax[0].set_ylabel("vx [m/s]")
        ax[1].plot(res["s"], X[0]); ax[1].set_ylabel("n [m]")
        ax[2].plot(res["s"], Fz); ax[2].set_ylabel("Fz_w [N]"); ax[2].legend(["FL", "FR", "RL", "RR"], ncol=4, fontsize=7)
        ax[3].plot(res["s"], use.max(axis=1)); ax[3].set_ylabel("max ellipse use"); ax[3].set_xlabel("s [m]")
        fig.suptitle(f"{a.track} {a.tag}: OCP prediction T={meta['T']:.3f} s  -- 專精研究，不排名 (not ranked)")
        fig.savefig(d / f"{a.tag}.png", dpi=90)
    except Exception as e:      # figures are optional
        print("figure skipped:", e)
    print(json.dumps({k: out[k] for k in ("track", "T_ocp_s", "status", "iterations", "solve_wall_s")}))
    print(json.dumps(summ, indent=1))
    if not a.no_replay:
        print(json.dumps(out["open_loop_replay"], indent=1, default=float))


if __name__ == "__main__":
    main()
