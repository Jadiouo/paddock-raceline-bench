"""P7 austin diagnosis, experiment 2: record closed-loop runs (nominal + chosen seeds) and compare with the plan (reference actually used by the tracker: X0 blend + launch rho on lap 0).
Writes .scratch/p7/<track>/diag/rec_<label>_<tag>.npz.  python -B -m studies.B_study_v3.diag_track --track austin --which v3_3d|v2_flat_v2sim|v2_flat_v3flat|v2_flat_v3_3d --seeds 1004 1000"""
import argparse, sys
from studies.B_study.common import *  # noqa


def go(track, which, seeds):
    sys.path.insert(0, str(ROOT / "methods" / "G"))
    import teach
    d = ROOT / ".scratch" / "p7" / track
    plan_dir = d / ("plans" if which == "v3_3d" else "diag/v2plan")
    if which == "v2_flat_v2sim":
        import ruler_v2.sim as S, ruler_v2.track as T, ruler_v2.disturb as D; params = None
    else:
        import ruler_v3.sim as S, ruler_v3.track as T, ruler_v3.disturb as D, ruler_v3.params as P
        params = P.load_params(dict(flat=True)) if which == "v2_flat_v3flat" else P.load_params()
    tr = T.load_track(track)
    for seed in [None] + list(seeds):
        te = teach.Teacher(track, str(plan_dir)); te.set_mode("RB"); te.reset()
        dist = None if seed is None else D.sample_disturbance(seed, D.load_disturbance_cfg())
        sim = S.Simulator(tr, params, dist, record=True)
        trace = []
        while not sim.finished:
            o = sim.obs()
            cmd = te.act(o)
            trace.append((o["s"], o["lap"], o["n"], o["dpsi"], o["vx"], o["vy"], o["r"], o.get("grade", 0.0), o.get("bank", 0.0), o.get("kappa_v", 0.0), te.pol.t_last_shift, o["t"]))
            sim.step(*cmd)
        r = sim.result()
        tag = "nom" if seed is None else f"s{seed}"
        np.savez(d / "diag" / f"rec_{which}_{tag}.npz", log=r["log"], trace=np.array(trace), reason=str(r["reason"]), s_viol=r["s_violation"] or -1, X0=te.pol.X0, X=te.pol.X, vl=te.pol.v_launch,
                 ds=te.pol.ds, AL0=te.pol.AL0, plan_s=te.pol.z["s"])
        print(which, tag, r["valid"], r["reason"], r["s_violation"], r["t_end"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--track", required=True); ap.add_argument("--which", required=True); ap.add_argument("--seeds", type=int, nargs="*", default=[])
    a = ap.parse_args(); go(a.track, a.which, a.seeds)
