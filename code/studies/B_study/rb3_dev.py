"""R-B3 development evaluation (in-process Simulator, TRAINING/VALIDATION tracks only; NOT a scoring, not for the test tracks).
專精研究，不排名.   python -m studies.B_study.rb3_dev --track sakhir --mode E2 --scen O1,O4 --n 10 --seed0 1000 --procs 3
Draws off-model / in-model disturbances with the ruler's own samplers (ruler_v2.disturb) on development seeds (>= 1000).
"""
import argparse
import json
import multiprocessing as mp
import time
from .common import *  # noqa: F401,F403
from ruler_v2 import sim, disturb as dst

DEV_SEEDS_LO = 1000


def make(track, mode, cfg):
    from . import policy as P
    return P.make_policy(track, mode, cfg)


def one(args):
    track, mode, cfg, scen, seed = args
    T, p = load(track)
    if scen == "nom":
        d, fac = {}, {}
    elif scen.startswith("MU"):        # out-of-range probe: MU<kf>,<kr> fixed scales (+ in-model start perturbation)
        kf, kr = (float(x) for x in scen[2:].split(":"))
        d = dict(dst.sample_disturbance(seed, dst.load_disturbance_cfg()), mu0_scale=1.0, CdA_scale=1.0, ClA_scale=1.0, mu0_f_scale=kf, mu0_r_scale=kr); fac = dict(mu0_f_scale=kf, mu0_r_scale=kr)
    elif scen == "IN":
        d = dst.sample_disturbance(seed, dst.load_disturbance_cfg()); fac = dict(d)
    else:
        fac, d = dst.sample_offmodel(seed, scen)
    pol = make(track, mode, cfg)
    res = sim.run_policy(pol.act, T, p, disturb=d)
    sv = res["s_violation"]
    info = getattr(pol, "est_info", None)
    return dict(scen=scen, seed=seed, valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"],
                s_viol=None if sv is None else float(sv) / T.length, lap=getattr(pol, 'lap_now', None), mm=res["min_margin"], fac=fac, est=info)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--mode", default="E2")
    ap.add_argument("--cfg", default="{}")
    ap.add_argument("--scen", default="nom,O1,O2,O3,O4,O5,O6,O7")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--seed0", type=int, default=DEV_SEEDS_LO)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--json", default=None)
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    assert a.seed0 >= DEV_SEEDS_LO
    assert a.track not in ("suzuka", "monza", "spa", "budapest"), "development evaluation must not touch the score tracks"
    cfg = json.loads(a.cfg)
    jobs = [(a.track, a.mode, cfg, sc, a.seed0 + i) for sc in a.scen.split(",") for i in range(1 if sc == "nom" else a.n)]
    t0 = time.time()
    with mp.Pool(a.procs) as pool:
        out = pool.map(one, jobs, chunksize=1)
    tot = 0
    for sc in a.scen.split(","):
        rs = [o for o in out if o["scen"] == sc]
        nv = sum(o["valid"] for o in rs); tot += nv
        reasons = {}
        for o in rs:
            if not o["valid"]:
                kk = f"L{o['lap']}@{o['s_viol']:.2f}" if o["s_viol"] is not None else str(o["reason"])
                reasons[kk] = reasons.get(kk, 0) + 1
        lap = [o["lap2"] for o in rs if o["valid"]]
        mm = [o["mm"] for o in rs if o["valid"] and o["mm"] is not None]
        print(f"{a.track} {a.mode} {sc:4s} valid {nv}/{len(rs)}  lap2 mean {np.mean(lap) if lap else float('nan'):.3f}  min_margin min {min(mm) if mm else float('nan'):.3f}  fail {reasons}", flush=True)
        if a.v:
            for o in rs:
                print("   ", o["seed"], o["valid"], o["reason"], None if o["s_viol"] is None else round(o["s_viol"], 3), {k: round(v, 3) for k, v in o["fac"].items()}, o["est"])
    print(f"total valid {tot}/{len(out)}  wall {time.time()-t0:.0f}s", flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(out, default=float))


if __name__ == "__main__":
    main()
