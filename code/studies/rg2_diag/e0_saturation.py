"""E0 action-saturation diagnostic (compute line).  Pre-registered: report/compute_e_cheap_criteria.md (E0).
usage: python -B studies/rg2_diag/e0_saturation.py run | analyze
Only teacher8 + val4, alone closed loop of the two V-w8 seed0 checkpoints; test-group tracks refused."""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G")); sys.path.insert(0, str(ROOT))
OUT = ROOT / ".scratch" / "rg2diag" / "e0"
RUN = ROOT / "studies" / "rg2_diag" / "run"
T8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
WDIR = ROOT / "studies" / "rg2_eval" / "run" / "v_w8"
CK = {"alone": WDIR / "policy_alone.npz", "shield": WDIR / "policy_shield.npz"}
THR = 0.98


def job(j):
    import eval_shield as ES, obs_lib as OL
    from ruler_v2.sim import Simulator
    from ruler_v2.track import load_track
    from harness_v2 import splits
    t, ck = j["track"], j["ckpt"]
    if t in splits.TEST: raise SystemExit("refused: test track")
    tr = load_track(t)
    ctl = ES._Ctl(tr, str(CK[ck]), None, None)
    sim = Simulator(tr, None, None, False)
    L = tr.length; c = ctl.c; S = OL.SAFE
    dlim = S * c["delta_max"]; fup = S * c["Fd_max"]; flo = S * c["Fb_max"]
    rows = []
    while not sim.finished:
        o = sim.obs()
        a = ctl.net(OL.build_obs(o, ctl.feat, c))
        d, F = OL.shield(a, o, c)
        cmd = (float(d), float(F), int(ctl.gearbox(o)))
        rows.append((o["t"], o["lap"] * L + o["s"], float(a[0]), float(a[1]), d, F,
                     float(abs(d) >= 0.999 * dlim), float(F >= 0.999 * fup or F <= -0.999 * flo)))
        sim.step(*cmd)
    res = sim.result()
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{ck}_{t}.npz", tr=np.array(rows, dtype=np.float64))
    return dict(track=t, ckpt=ck, valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"], s_violation=res["s_violation"],
                steps=len(rows), length=L, s_end=float(rows[-1][1]))


def run():
    import dagger as DG
    jobs = [dict(track=t, ckpt=c) for t in T8 + VAL for c in ("alone", "shield")]
    res = DG.pmap(job, jobs, 4)
    RUN.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / "runs.json", "w"), indent=1)
    ev = {(r["kind"], r["track"], r["mode"]): r for r in json.load(open(ROOT / "studies/rg2_eval/run/eval_w8.json"))["students"]}
    bad = 0
    for r in res:
        e = ev[("w8_" + r["ckpt"], r["track"], "student")]
        same = (e["valid"] == r["valid"]) and ((e["lap2"] and r["lap2"] and abs(e["lap2"] - r["lap2"]) < 1e-6) or (not e["valid"] and not r["valid"]))
        if not same: bad += 1; print("MISMATCH", r["ckpt"], r["track"], e["valid"], e["lap2"], r["valid"], r["lap2"])
    print("replicated vs eval_w8.json:", len(res) - bad, "/", len(res))
    if bad: sys.exit(3)


def analyze():
    runs = json.load(open(OUT / "runs.json"))
    def sat(z):
        a0, a1 = np.abs(z[:, 2]) >= THR, np.abs(z[:, 3]) >= THR
        return dict(any=(a0 | a1), steer=a0, steer_brake=(a0 | (z[:, 3] <= -THR)), final=(z[:, 6] > 0) | (z[:, 7] > 0))
    kinds = ["any", "steer", "steer_brake", "final"]
    base = {}
    for ck in ("alone", "shield"):
        acc = {k: [0, 0] for k in kinds}
        for r in runs:
            if r["ckpt"] != ck: continue
            z = np.load(OUT / f"{ck}_{r['track']}.npz")["tr"]
            for k, v in sat(z).items(): acc[k][0] += int(v.sum()); acc[k][1] += len(v)
        base[ck] = {k: acc[k][0] / acc[k][1] for k in kinds}
    ev = []
    for r in runs:
        if r["valid"]: continue
        z = np.load(OUT / f"{r['ckpt']}_{r['track']}.npz")["tr"]
        su = z[:, 1]; sf = float(su[-1]); L = r["length"]
        m = (su >= sf - 150.0)
        fr = {k: float(v[m].mean()) for k, v in sat(z).items()}
        ev.append(dict(track=r["track"], ckpt=r["ckpt"], reason=r["reason"], s_end_unw=sf, s_mod=sf % L, s_violation=r["s_violation"], n_steps_window=int(m.sum()), frac=fr, base={k: base[r["ckpt"]][k] for k in kinds}))
    # dedup by position: same track, |ds_mod| <= 50 m (circular)
    pos = []
    for e in ev:
        for p in pos:
            if p["track"] == e["track"]:
                L = [r["length"] for r in runs if r["track"] == e["track"]][0]
                d = abs(p["members"][0]["s_mod"] - e["s_mod"]); d = min(d, L - d)
                if d <= 50: p["members"].append(e); break
        else: pos.append(dict(track=e["track"], members=[e]))
    out = dict(base=base, events=ev, positions=[])
    for p in pos:
        row = dict(track=p["track"], s_mod=p["members"][0]["s_mod"], ckpts=[m["ckpt"] for m in p["members"]], reasons=[m["reason"] for m in p["members"]])
        for k in kinds:
            f = float(np.mean([m["frac"][k] for m in p["members"]])); b = float(np.mean([m["base"][k] for m in p["members"]]))
            row[k] = dict(frac=f, base=b, ratio=(f / b if b > 0 else None), meets=bool(f >= 3 * b and f >= 0.20))
        out["positions"].append(row)
    n = len(out["positions"])
    for k in kinds:
        out[f"n_meet_{k}"] = sum(p[k]["meets"] for p in out["positions"])
    out["n_positions"] = n
    out["verdict_primary"] = "飽和是主因" if n and out["n_meet_any"] >= n / 2 else "飽和不是主因"
    json.dump(out, open(RUN / "e0_analysis.json", "w"), indent=1)
    print("baseline", json.dumps(base))
    for p in out["positions"]:
        print(p["track"], round(p["s_mod"]), p["ckpts"], p["reasons"], {k: (round(p[k]["frac"], 3), round(p[k]["base"], 3), p[k]["meets"]) for k in kinds})
    print("positions", n, {k: out[f"n_meet_{k}"] for k in kinds}, "VERDICT(primary):", out["verdict_primary"])


if __name__ == "__main__":
    {"run": run, "analyze": analyze}[sys.argv[1]]()
