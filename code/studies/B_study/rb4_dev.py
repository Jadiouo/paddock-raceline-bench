"""R-B4 development evaluation (in-process Simulator, TRAINING/VALIDATION tracks only; not a scoring).  專精研究，不排名.

  python -m studies.B_study.rb4_dev mm  --track sakhir --mode E2 [--cfg '{}'] [--cases M01,M02|all] [--seed0 7000] [--n 10] --out f.json
  python -m studies.B_study.rb4_dev pub --track sakhir --mode E2 --seed0 8000 --n 40
  python -m studies.B_study.rb4_dev oor --track sakhir --mode E2 --seed0 9000 --n 20
`--mode` E2 = R-B3 baseline (policy.py defaults);  B4 = R-B4 (cfg flags a0..a5).
"""
import argparse
import json
import multiprocessing as mp
import time
from .common import *  # noqa: F401,F403
from . import mismatch as MM
from ruler_v2 import sim, disturb as dst

SCEN = ["O1", "O2", "O3", "O4", "O5", "O6", "O7"]
KGRID = [0.80 + 0.04 * i for i in range(11)]


def one(a):
    track, mode, cfg, mmc, scen, seed = a
    from . import policy as P
    T, p = load(track)
    cfg = dict(cfg)
    if mmc and mmc != "M00":
        cfg["mismatch"] = mmc
    if scen == "nom":
        d = {}
    elif scen.startswith("MU"):
        kf, kr = (float(x) for x in scen[2:].split(":"))
        d = dict(dst.sample_disturbance(seed, dst.load_disturbance_cfg()), mu0_scale=1.0, CdA_scale=1.0, ClA_scale=1.0,
                 mu0_f_scale=kf, mu0_r_scale=kr)
    else:
        _, d = dst.sample_offmodel(seed, scen)
    pol = P.make_policy(track, mode, cfg)
    res = sim.run_policy(pol.act, T, p, disturb=d)
    return dict(case=mmc, scen=scen, seed=seed, valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"],
                mm=res["min_margin"], est=getattr(pol, "est_info", None))


def run(jobs, procs):
    with mp.Pool(procs) as pool:
        return pool.map(one, jobs, chunksize=2)


def summarize_mm(out, cases):
    """Per-case valid rate (O1-O7) and nominal lap2, then Delta_V, V_min, Delta_l, lbar, n_inv (SDD_v2_RB 12.4)."""
    per = {}
    for c in cases:
        rs = [o for o in out if o["case"] == c]
        ov = [o for o in rs if o["scen"] != "nom"]
        nm = [o for o in rs if o["scen"] == "nom"][0]
        per[c] = dict(V=sum(o["valid"] for o in ov) / len(ov), n=len(ov), lap=nm["lap2"] if nm["valid"] else None,
                      nom_valid=bool(nm["valid"]))
    V0 = per["M00"]["V"]; l0 = per["M00"]["lap"]
    ms = [c for c in cases if c != "M00"]
    dV = float(np.mean([V0 - per[c]["V"] for c in ms]))
    Vmin = min(per[c]["V"] for c in ms)
    ok = [c for c in ms if per[c]["lap"] is not None]
    dl = float(np.mean([(per[c]["lap"] - l0) / l0 * 100 for c in ok])) if ok and l0 else float("nan")
    lbar = float(np.mean([per[c]["lap"] for c in ok])) if ok else float("nan")
    return dict(V0=V0, l0=l0, dV=dV, Vmin=Vmin, dl=dl, lbar=lbar, n_inv=len(ms) - len(ok), per=per)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["mm", "pub", "oor"])
    ap.add_argument("--track", required=True)
    ap.add_argument("--mode", default="E2")
    ap.add_argument("--cfg", default="{}")
    ap.add_argument("--cases", default="all")
    ap.add_argument("--curves", default="diag,front,rear")
    ap.add_argument("--seed0", type=int, default=7000)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default=None)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    assert a.track not in ("suzuka", "monza", "spa", "budapest"), "development evaluation must not touch the score tracks"
    assert a.seed0 >= 1000
    cfg = json.loads(a.cfg)
    t0 = time.time()
    if a.cmd == "mm":
        cases = ["M00"] + MM.IDS if a.cases == "all" else (["M00"] + a.cases.split(",") if "M00" not in a.cases else a.cases.split(","))
        jobs = []
        for c in cases:
            jobs.append((a.track, a.mode, cfg, c, "nom", a.seed0))
            jobs += [(a.track, a.mode, cfg, c, sc, a.seed0 + i) for sc in SCEN for i in range(a.n)]
        out = run(jobs, a.procs)
        S = summarize_mm(out, cases)
        print(f"MM {a.track} {a.mode}{a.tag} cfg={a.cfg} seeds={a.seed0}+{a.n}: V0 {S['V0']:.3f} l0 {S['l0']:.3f} | dV {S['dV']:.4f} Vmin {S['Vmin']:.3f} "
              f"dl {S['dl']:+.3f}% lbar {S['lbar']:.3f} n_inv {S['n_inv']} | wall {time.time()-t0:.0f}s", flush=True)
        for c in cases:
            q = S["per"][c]
            print(f"   {c} V {q['V']:.3f} lap {q['lap']}", flush=True)
        res = dict(summary={k: v for k, v in S.items()}, runs=out)
    elif a.cmd == "pub":
        jobs = [(a.track, a.mode, cfg, "M00", sc, a.seed0 + i) for sc in SCEN for i in range(a.n)]
        out = run(jobs, a.procs)
        tot = sum(o["valid"] for o in out)
        line = " ".join(f"{sc}:{sum(o['valid'] for o in out if o['scen']==sc)}" for sc in SCEN)
        print(f"PUB {a.track} {a.mode}{a.tag} cfg={a.cfg} {tot}/{len(out)}  {line}  wall {time.time()-t0:.0f}s", flush=True)
        res = dict(total=tot, n=len(out), runs=out)
    else:
        curves = a.curves.split(",")
        jobs = []
        for cv in curves:
            for k in KGRID:
                kf, kr = {"diag": (k, k), "front": (k, 1.0), "rear": (1.0, k)}[cv]
                jobs += [(a.track, a.mode, cfg, "M00", f"MU{kf:.3f}:{kr:.3f}", a.seed0 + i) for i in range(a.n)]
        out = run(jobs, a.procs)
        res = dict(curves={}, runs=out)
        for cv in curves:
            row = []
            for k in KGRID:
                kf, kr = {"diag": (k, k), "front": (k, 1.0), "rear": (1.0, k)}[cv]
                rs = [o for o in out if o["scen"] == f"MU{kf:.3f}:{kr:.3f}"]
                row.append(sum(o["valid"] for o in rs) / len(rs))
            res["curves"][cv] = row
            print(f"OOR {a.track} {a.mode}{a.tag} {cv:5s} " + " ".join(f"{v:.2f}" for v in row), flush=True)
        print("   kappa grid " + " ".join(f"{k:.2f}" for k in KGRID) + f"  wall {time.time()-t0:.0f}s", flush=True)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, default=float))


if __name__ == "__main__":
    main()
