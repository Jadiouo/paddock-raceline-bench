"""D1 shield-intervention diagnostic (compute line).  Pre-registered rules: report/compute_progress.md "D1 ... 開跑前判準".
usage:  python -B studies/rg2_diag/d1_shield.py run      (simulate, writes traces to .scratch/rg2diag/d1/*.npz and runs.json)
        python -B studies/rg2_diag/d1_shield.py analyze  (reads traces, writes studies/rg2_diag/run/d1_analysis.json)
Test-group tracks are refused; only teacher8 + val4 are simulated."""
import json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "methods" / "G")); sys.path.insert(0, str(ROOT))
OUT = ROOT / ".scratch" / "rg2diag" / "d1"
RUN = ROOT / "studies" / "rg2_diag" / "run"
T8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
WDIR = ROOT / "studies" / "rg2_eval" / "run" / "v_w8"
CK = {"alone": WDIR / "policy_alone.npz", "shield": WDIR / "policy_shield.npz"}
CFG = dict(horizon_s=5.0, margin_min=0.4, env_lat_scale=1.25, env_k=1.05, speed_env=True, hold_s=1.5, calm_off=False, slip_brake=False,
           fast_check=True, tick_steps=10, model_sub=2, backup_kind="ref")


def job(j):
    import eval_shield as ES
    from ruler_v2.sim import Simulator
    from ruler_v2.track import load_track
    from harness_v2 import splits
    t, ck, mode = j["track"], j["ckpt"], j["mode"]
    if t in splits.TEST: raise SystemExit("refused: test track")
    tr = load_track(t)
    ctl = ES._Ctl(tr, str(CK[ck]), CFG if mode == "shield" else None, None)
    sim = Simulator(tr, None, None, False)
    L = tr.length
    rows = []
    while not sim.finished:
        o = sim.obs()
        cmd = ctl.act(o)
        sh = ctl.shield
        rows.append((o["t"], o["lap"] * L + o["s"], o["n"], o["dpsi"], o["vx"],
                     0 if sh is None else (1 if sh.mode == "backup" else 0),
                     0 if sh is None else {"student": 0, "env": 1, "backup": 2}[sh.last_source],
                     0 if sh is None else sh.backup_idx))
        sim.step(*cmd)
    res = sim.result()
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"{ck}_{t}_{mode}.npz", tr=np.array(rows, dtype=np.float64))
    return dict(track=t, ckpt=ck, mode=mode, valid=bool(res["valid"]), reason=res["reason"], lap2=res["lap2"], s_violation=res["s_violation"],
                t_end=res["t_end"], steps=len(rows), length=L,
                stats=ctl.shield.stats() if ctl.shield is not None else {})


def run():
    import dagger as DG
    jobs = [dict(track=t, ckpt=c, mode=m) for t in T8 + VAL for c in ("alone", "shield") for m in ("student", "shield")]
    res = DG.pmap(job, jobs, 4)
    RUN.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT / "runs.json", "w"), indent=1)
    ev = {(r["kind"], r["track"], r["mode"]): r for r in json.load(open(ROOT / "studies/rg2_eval/run/eval_w8.json"))["students"]}
    bad = 0
    for r in res:
        e = ev[("w8_" + r["ckpt"], r["track"], r["mode"])]
        same = (e["valid"] == r["valid"]) and ((e["lap2"] is None and r["lap2"] is None) or (e["lap2"] and r["lap2"] and abs(e["lap2"] - r["lap2"]) < 1e-6) or (not e["valid"] and not r["valid"]))
        if not same: bad += 1; print("MISMATCH", r["ckpt"], r["track"], r["mode"], e["valid"], e["lap2"], r["valid"], r["lap2"])
    print("replicated vs eval_w8.json:", len(res) - bad, "/", len(res))
    if bad: sys.exit(3)


# ----------------------------------------------------------------------------------------------------- analysis
def ref_fn(t):
    """returns f(s_unw) -> (n_ref, xi_ref, vx_ref) following bpolicy: lap>=1 plan X, lap 0 blend of w_X -> X from 0.75 L."""
    p = ROOT / "methods/G/teacher/plans" / f"{t}.npz" if t in T8 else ROOT / "studies/B_study/plans" / f"{t}.npz"
    z = np.load(p)
    X, W, ds = z["X"], z["w_X"], float(z["ds"])
    N = X.shape[0] - 1
    from ruler_v2.track import load_track
    L = load_track(t).length

    def f(s_unw):
        s_unw = np.asarray(s_unw); lap = np.floor(s_unw / L); s = s_unw - lap * L
        x = s / ds; i = np.floor(x).astype(int) % N; fr = x - np.floor(x)
        xi_ = X[i] + (X[i + 1] - X[i]) * fr[:, None]; wi_ = W[i] + (W[i + 1] - W[i]) * fr[:, None]
        w = np.clip((s / L - 0.75) / 0.25, 0, 1)[:, None]
        r0 = (1 - w) * wi_ + w * xi_
        r = np.where((lap == 0)[:, None], r0, xi_)
        return r[:, 0], r[:, 1], r[:, 2]
    return f


def corner_labels(t):
    from ruler_v2.track import load_track
    tr = load_track(t)
    k = np.abs(tr.kappa_clean if tr.kappa_clean is not None else tr.kappa); sgn = np.sign(tr.kappa_clean if tr.kappa_clean is not None else tr.kappa)
    ds, N = tr.ds, tr.N
    inc = k > 1 / 400.
    # merge gaps < 30 m
    gap = int(round(30 / ds)); idx = np.where(inc)[0]
    seg = []
    for i in idx:
        if seg and i - seg[-1][1] <= gap: seg[-1][1] = i
        else: seg.append([i, i])
    lab = np.array(["straight"] * N, dtype=object); side = np.array(["-"] * N, dtype=object)
    info = []
    for a, b in seg:
        pk = k[a:b + 1].max(); R = 1 / pk
        c = "slow" if R < 50 else ("medium" if R < 120 else "fast")
        lab[a:b + 1] = c; side[a:b + 1] = "L" if sgn[a:b + 1].sum() > 0 else "R"
        info.append((a * ds, b * ds, c, R))
        for i in range(max(0, a - int(80 / ds)), a):
            if lab[i] == "straight": lab[i] = "approach_" + c
    return tr.s, lab, side, ds, N, tr.length, info


def classify(s_fail, s, e_n, e_xi, thr_floor):
    """pre-registered rule. s,e_*: step arrays (s_unw, |dev|)."""
    from scipy.stats import spearmanr
    if s_fail < 300: return "startup", {}
    edges = s_fail - 200 + 20 * np.arange(11)
    def binmed(e):
        return np.array([np.median(e[(s >= edges[k]) & (s < edges[k + 1])]) if ((s >= edges[k]) & (s < edges[k + 1])).any() else np.nan for k in range(10)])
    b = binmed(e_n)[:9]; bx = binmed(e_xi)[:9]
    m = (s >= 100) & (s <= s_fail - 200)
    base = float(np.median(e_n[m])) if (s_fail - 300) >= 300 - 0 and m.sum() > 0 and (s[m].max() - s[m].min()) >= 300 else 1.0
    def rule(v, floor, base):
        if np.isnan(v).any(): return "nan", None
        rho = spearmanr(np.arange(1, 10), v).statistic
        early, late = v[:3].mean(), v[6:9].mean()
        if rho >= 0.8 and late >= 2.0 * max(early, floor): return "DRIFT", dict(rho=float(rho), early=float(early), late=float(late), base=base)
        if early <= 1.5 * base: return "SUDDEN", dict(rho=float(rho), early=float(early), late=float(late), base=base)
        return "MIXED", dict(rho=float(rho), early=float(early), late=float(late), base=base)
    basex = float(np.median(e_xi[m])) if m.sum() > 0 and (s[m].max() - s[m].min()) >= 300 else 0.05
    cn, dn = rule(b, thr_floor[0], base); cx, dx = rule(bx, thr_floor[1], basex)
    return cn, dict(n=dn, xi=dict(cls=cx, **(dx or {})))


def analyze():
    import math
    runs = json.load(open(OUT / "runs.json"))
    out = {"alone_fail": [], "shield_events": [], "env_segments": [], "run_summary": [], "enrich": {}}
    labcache = {}
    for t in T8 + VAL:
        labcache[t] = (corner_labels(t), ref_fn(t))
    def cls_at(t, s_mod):
        (s, lab, side, ds, N, L, info), _ = labcache[t]
        i = int(s_mod / ds) % N
        return lab[i], side[i]
    for r in runs:
        t = r["track"]; z = np.load(OUT / f"{r['ckpt']}_{t}_{r['mode']}.npz")["tr"]
        (s_, lab, side, ds, N, L, info), rf = labcache[t]
        tt, su, n, dp, vx, bm, src, bi = z.T
        nr, xr, vr = rf(su)
        en = np.abs(n - nr); ex = np.abs((dp - xr + np.pi) % (2 * np.pi) - np.pi); ev = vx - vr
        out["run_summary"].append(dict(track=t, ckpt=r["ckpt"], mode=r["mode"], valid=r["valid"], reason=r["reason"], lap2=r["lap2"], s_end_unw=float(su[-1]),
                                       median_abs_n_dev=float(np.median(en)), median_abs_xi_dev=float(np.median(ex)), **{k: v for k, v in r["stats"].items() if k in ("overrides", "backup_frac", "env_frac")}))
        if r["mode"] == "student" and not r["valid"]:
            sf = float(su[-1]); c, d = classify(sf, su, en, ex, (0.25, 0.02))
            cl, sd = cls_at(t, sf % L)
            # corner class where the car was 40 m before leaving (the off-track moment is the end of a skid; location where the run ended is reported too)
            i40 = np.searchsorted(su, sf - 40); cl40, sd40 = cls_at(t, su[max(i40, 0)] % L)
            out["alone_fail"].append(dict(track=t, ckpt=r["ckpt"], group="teacher8" if t in T8 else "val4", reason=r["reason"], s_fail_unw=sf, s_fail_mod=sf % L, cls_end=cl, side_end=sd,
                                          cls_40m_before=cl40, side_40m_before=sd40, verdict=c, detail=d,
                                          n_dev_last200=[float(x) for x in en[su >= sf - 200][::25]], vx_dev_last200_mean=float(np.mean(ev[su >= sf - 200])) if (su >= sf - 200).any() else None))
        if r["mode"] == "shield":
            # override events
            k = 0; M = len(bm)
            while k < M:
                if bm[k] == 1 and (k == 0 or bm[k - 1] == 0):
                    j = k
                    while j + 1 < M and bm[j + 1] == 1: j += 1
                    s0 = float(su[k]); cl, sd = cls_at(t, s0 % L)
                    pre_ok = (s0 >= 300) and not (bm[(su >= s0 - 200) & (su < s0)] == 1).any()
                    verdict = detail = None
                    if pre_ok:
                        verdict, detail = classify(s0, su, en, ex, (0.25, 0.02))
                    out["shield_events"].append(dict(track=t, ckpt=r["ckpt"], group="teacher8" if t in T8 else "val4", s_start_unw=s0, s_start_mod=s0 % L, cls=cl, side=sd, backup_idx=int(bi[k]),
                                                     dur_s=float(tt[j] - tt[k]) + 0.02, dist_m=float(su[j] - su[k]), ended_by_run_end=bool(j == M - 1), dn_at_start=float(en[k]), dxi_at_start=float(ex[k]),
                                                     dvx_at_start=float(ev[k]), vx_at_start=float(vx[k]), verdict=verdict, detail=detail))
                    k = j + 1
                else: k += 1
            k = 0
            while k < M:
                if src[k] == 1 and bm[k] == 0:
                    j = k
                    while j + 1 < M and src[j + 1] == 1 and bm[j + 1] == 0: j += 1
                    cl, sd = cls_at(t, su[k] % L)
                    out["env_segments"].append(dict(track=t, ckpt=r["ckpt"], s_start_mod=float(su[k] % L), cls=cl, dist_m=float(su[j] - su[k]), steps=int(j - k + 1)))
                    k = j + 1
                else: k += 1
    # enrichment, and relation to the alone first failure
    classes = ["straight", "approach_slow", "approach_medium", "approach_fast", "slow", "medium", "fast"]
    for ck in ("alone", "shield"):
        for grp, ts in (("teacher8", T8), ("val4", VAL)):
            ev_ = [e for e in out["shield_events"] if e["ckpt"] == ck and e["group"] == grp]
            tot_len = sum(labcache[t][0][5] for t in ts)
            frac_len = {c: sum(float((labcache[t][0][1] == c).sum()) * labcache[t][0][3] for t in ts) / tot_len for c in classes}
            cnt = {c: sum(1 for e in ev_ if e["cls"] == c) for c in classes}
            n_ev = max(1, len(ev_))
            out["enrich"][f"{ck}_{grp}"] = {c: dict(events=cnt[c], event_frac=cnt[c] / n_ev, length_frac=frac_len[c], enrichment=(cnt[c] / n_ev) / frac_len[c] if frac_len[c] > 0 else None) for c in classes}
            out["enrich"][f"{ck}_{grp}"]["n_events"] = len(ev_)
    for f in out["alone_fail"]:
        # shield run of the same ckpt on the same track: first override within 50 m (circular) of failure location
        near = [e for e in out["shield_events"] if e["track"] == f["track"] and e["ckpt"] == f["ckpt"]]
        L = labcache[f["track"]][0][5]
        d = [min(abs(e["s_start_mod"] - f["s_fail_mod"]), L - abs(e["s_start_mod"] - f["s_fail_mod"])) for e in near]
        f["nearest_override_dist_m"] = min(d) if d else None
        f["override_within_50m"] = bool(d and min(d) <= 50)
    RUN.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(RUN / "d1_analysis.json", "w"), indent=1, default=float)
    print("alone failures:", len(out["alone_fail"]), "events:", len(out["shield_events"]), "env segs:", len(out["env_segments"]))


if __name__ == "__main__":
    {"run": run, "analyze": analyze}[sys.argv[1]]()
