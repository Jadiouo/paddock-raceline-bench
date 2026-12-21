"""R2: compare a variant's rebuilt plans with the recorded scratch-chain solutions (same track): wall, iterations, success, lap-time and route
differences, and the closed-loop legality check (slim plan -> methods/G/teacher_lap path as in scripts/rg2/legality_ramp.py, launch ramp 150).

usage: python studies/rg2_warm/evaluate.py VARIANT_DIR OUT.json [--tracks T ...] [--workers 4]   (VARIANT_DIR/<track>/{stages.tsv|build_cons.log,status.txt,...})
"""
import argparse
import json
import math
import multiprocessing as mp
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C                                    # noqa: E402

sys.path[:0] = [str(C.ROOT / "methods" / "G")]
KEEP = ("w_X", "w_U", "w_AL", "w_K", "X", "U", "AL", "K", "s", "ds", "L", "wl", "wr", "gv", "gbest", "ev", "eF")   # = slim_plan.py
REF_LEG = json.loads((C.ROOT / "data_aux/teacher/legality_ramp.json").read_text())


def ref_stats(t):
    d = C.raw_dir(t)
    j = json.loads((d / "C1.0_lsd1.0.json").read_text())
    st = (d / "status.txt").read_text().strip().splitlines()[-1]
    tot_it, tot_wall = 0, 0.0
    for p in d.glob("*.json"):
        if p.name.startswith(("plan_", "status")):
            continue
        jj = json.loads(p.read_text())
        if "iters" in jj:
            tot_it += jj["iters"]; tot_wall += jj["wall"]
    return dict(T=j["T"], iters_final=j["iters"], iters_total_lower_bound=tot_it, ipopt_wall_sum=tot_wall,
                wall_recorded=float(re.findall(r"(\d+)s", st)[-1]) if st.startswith("OK") else None)


def variant_stats(vd, t):
    o = Path(vd) / t
    r = dict(track=t, status=(o / "status.txt").read_text().strip() if (o / "status.txt").exists() else "missing")
    r["ok"] = r["status"].startswith("OK")
    r["wall"] = float(re.findall(r"(\d+)s", r["status"])[-1]) if r["ok"] else None
    tsv = o / "stages.tsv"
    if tsv.exists():                                           # warm chain
        rows = [l.rstrip("\n").split("\t") for l in tsv.read_text().splitlines()]
        r["iters_total"] = sum(int(x[2].split("=")[1]) for x in rows if x[2].startswith("iters=") and x[2] != "iters=None")
        r["n_tries"] = sum(1 for x in rows if x[0] != "rb2_plan")
        r["n_fail_tries"] = sum(1 for x in rows if x[0] != "rb2_plan" and x[5] == "success=False")
        r["ladder_fallback"] = any(x[0].startswith(("C1.0_lsd0.", "WSf1", "WSf2", "WSf3", "WSf4")) for x in rows)
    else:                                                      # scratch chain: iterations of the final json of each stage (retries not counted -> lower bound)
        its = 0
        for p in o.glob("*.json"):
            if p.name.startswith(("plan_", "status")):
                continue
            jj = json.loads(p.read_text())
            its += jj.get("iters", 0)
        r["iters_total"] = its
    if (o / "C1.0_lsd1.0.json").exists():
        j = json.loads((o / "C1.0_lsd1.0.json").read_text())
        r["T"] = j["T"]; r["success_final"] = bool(j["success"]); r["iters_final"] = j["iters"]
    return r


def compare(t, vd):
    r = variant_stats(vd, t)
    ref = ref_stats(t)
    r["ref"] = ref
    o = Path(vd) / t
    if r.get("T") is not None:
        r["dT_pct"] = 100.0 * (r["T"] - ref["T"]) / ref["T"]
        a = np.load(o / "C1.0_lsd1.0.npz"); b = np.load(C.raw_dir(t) / "C1.0_lsd1.0.npz")
        dn = np.abs(a["X"][0] - b["X"][0])
        r["route_max_cm"] = float(100 * dn.max()); r["route_rms_cm"] = float(100 * np.sqrt(np.mean((a["X"][0] - b["X"][0]) ** 2)))
        r["vx_max_diff"] = float(np.abs(a["X"][2] - b["X"][2]).max())
    return r


def legal(job):
    t, vd, slim_dir = job
    import dagger as DG, mirror as MR
    from ruler_v2.sim import run_policy
    DG.LAUNCH_RAMP_M = 150.0
    out = dict(track=t)
    try:
        z = np.load(Path(vd) / t / "plan_cons_full.npz")
        Path(slim_dir).mkdir(parents=True, exist_ok=True)
        np.savez(Path(slim_dir) / f"{t}.npz", **{k: z[k] for k in KEEP if k in z.files})
        arrs = {k: np.asarray(z[k], float) for k in KEEP if k in z.files}
        finite = all(np.isfinite(x).all() for x in arrs.values())
        margin = float(min((arrs["wl"] - arrs["X"][:, 0]).min(), (arrs["X"][:, 0] + arrs["wr"]).min()))
        plan, teacher = DG._get(t, str(slim_dir))
        teacher.set_mode("RB"); teacher.reset()
        res = run_policy(teacher.act, MR.load_track(t))
        lap2 = res["lap2"]
        out.update(valid=bool(res["valid"]), reason=res["reason"], lap2=lap2, plan_in_bounds=margin >= -1e-6, plan_finite=finite,
                   legal=bool(finite and margin >= -1e-6 and res["valid"] and lap2 is not None and math.isfinite(float(lap2))))
        ref = REF_LEG.get(t, {})
        out["ref_lap2"] = ref.get("lap2")
        if out["ref_lap2"]:
            out["lap2_diff_pct"] = 100.0 * (float(lap2) - out["ref_lap2"]) / out["ref_lap2"]
    except Exception as e:
        out.update(legal=False, error=f"{type(e).__name__}: {e}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant_dir"); ap.add_argument("out")
    ap.add_argument("--tracks", nargs="*"); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    tracks = a.tracks or json.loads((C.ROOT / "studies/rg2_warm/val30.json").read_text())["val30"]
    tracks = [t for t in tracks if (Path(a.variant_dir) / t / "status.txt").exists()]
    res = {t: compare(t, a.variant_dir) for t in tracks}
    ok = [t for t in tracks if res[t]["ok"]]
    slim = Path(a.variant_dir) / "_slim"
    with mp.get_context("fork").Pool(min(a.workers, 4)) as pool:
        for r in pool.imap_unordered(legal, [(t, a.variant_dir, slim) for t in ok]):
            res[r["track"]]["legal"] = r
    Path(a.out).write_text(json.dumps(res, indent=1))
    for t in tracks:
        r = res[t]
        print(t, r["status"][:40], "dT%", r.get("dT_pct"), "route_max_cm", r.get("route_max_cm"), "legal", r.get("legal", {}).get("legal"))


if __name__ == "__main__":
    main()
