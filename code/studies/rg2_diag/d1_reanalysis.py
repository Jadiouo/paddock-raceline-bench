"""D1 re-analysis (red-team follow-up).  Reads only existing traces (.scratch/rg2diag/d1) and eval json; no closed-loop run.
usage: python -B studies/rg2_diag/d1_reanalysis.py   -> studies/rg2_diag/run/d1_reanalysis.json
Test tracks are refused."""
import json, sys, collections
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "studies" / "rg2_diag"))
import d1_shield as D
from harness_v2 import splits
OUT = D.OUT; RUN = D.RUN
THR_N, THR_XI, THR_VX = 0.75, 0.05, 1.5   # onset thresholds for the lateral/longitudinal decomposition


def runs_fail():
    runs = json.load(open(OUT / "runs.json"))
    return [r for r in runs if r["mode"] == "student" and not r["valid"] and r["track"] not in splits.TEST]


def trailing_onset(sd, e, thr, s_fail):
    """distance before s_fail where e first exceeds thr and stays above thr (trailing, 5 m grid, median-smoothed over 10 m)."""
    grid = s_fail - np.arange(0, 400, 5.0)[::-1]   # old -> new
    v = np.array([np.median(e[(sd >= g - 5) & (sd < g + 5)]) if ((sd >= g - 5) & (sd < g + 5)).any() else np.nan for g in grid])
    ok = np.nan_to_num(v, nan=0) > thr
    k = len(ok)
    while k > 0 and ok[k - 1]: k -= 1
    ln = (len(ok) - k) * 5.0
    # last 5 m always elevated at departure; require >=1 bin
    return ln


def classify_ramp(su, en, s_fail, W, B, base, absolute=False):
    """gradual: elevated (>thr) trailing run >=60 m AND positive slope; sudden: run <30 m; else intermediate. window W m, bin B m."""
    edges = s_fail - W + B * np.arange(int(W // B) + 1)
    med = []
    for k in range(len(edges) - 1):
        m = (su >= edges[k]) & (su < edges[k + 1])
        med.append(np.median(en[m]) if m.any() else np.nan)
    med = np.array(med); mid = (edges[:-1] + edges[1:]) / 2
    thr = 0.5 if absolute else max(2 * base, 0.5)
    ok = np.nan_to_num(med, nan=0) > thr
    k = len(ok)
    while k > 0 and ok[k - 1]: k -= 1
    run = (len(ok) - k) * B
    good = ~np.isnan(med)
    slope = float(np.polyfit(mid[good], med[good], 1)[0]) if good.sum() >= 3 else None
    cls = "gradual" if (run >= 60 and slope is not None and slope > 0) else ("sudden" if run < 30 else "mid")
    return cls, dict(run_m=run, slope=slope, thr=thr)


def corner_phase(t, s_mod, cache):
    info = cache[t]
    L = cache[t + "_L"]
    best = None
    for a, b, c, R in info:
        for sh in (-L, 0, L):
            x = s_mod + sh
            if a - 80 <= x < a: ph = "入彎(approach)"
            elif a <= x <= b:
                f = (x - a) / max(b - a, 1e-6)
                ph = "入彎" if f < 0.4 else ("彎中" if f < 0.7 else "出彎")
            elif b < x <= b + 60: ph = "出彎(出彎後60m內)"
            else: continue
            return dict(phase=ph, corner_class=c, R=float(R), corner=[float(a), float(b)])
    return dict(phase="直線(離彎>80m前/60m後)", corner_class=None)


def main():
    fails = runs_fail()
    ev = []; cache = {}
    for r in fails:
        t = r["track"]
        (s_, lab, side, ds, N, L, info), rf = D.corner_labels(t), D.ref_fn(t)
        cache[t] = info; cache[t + "_L"] = L
        z = np.load(OUT / f"{r['ckpt']}_{t}_student.npz")["tr"]
        tt, su, n, dp, vx, *_ = z.T
        nr, xr, vr = rf(su)
        en = np.abs(n - nr); ex = np.abs((dp - xr + np.pi) % (2 * np.pi) - np.pi); evx = vx - vr
        sf = float(su[-1])
        # baseline: median |n dev| over [30 m, s_fail-W]; use s_fail-200 and >=100 m of data, else 0.25
        def basef(W):
            m = (su >= 30) & (su <= sf - W)
            return float(np.median(en[m])) if m.sum() > 0 and su[m].max() - su[m].min() >= 100 else 0.25
        e = dict(track=t, ckpt=r["ckpt"], reason=r["reason"], s_fail_unw=sf, s_fail_mod=sf % L, lap=int(sf // L))
        e["ramp"] = {}
        for W in (100, 200):
            for B in (10, 20):
                for ab in (False, True):
                    c, d = classify_ramp(su, en, sf, W, B, basef(W), ab)
                    e["ramp"][f"W{W}_B{B}_" + ("abs0.5" if ab else "rel")] = dict(cls=c, **d)
        # linear slope of |n dev| over the last 100 m (m per m), excluding nothing
        m100 = su >= sf - 100
        e["slope_last100"] = float(np.polyfit(su[m100], en[m100], 1)[0])
        # decomposition last 150 m
        m150 = su >= sf - 150
        ax = np.gradient(vx, tt)
        e["decomp150"] = dict(
            vx_dev_mean=float(evx[m150].mean()), vx_dev_absmean=float(np.abs(evx[m150]).mean()), vx_dev_at_fail=float(evx[-1]),
            n_dev_mean=float(en[m150].mean()), n_dev_max=float(en[m150].max()), xi_dev_mean=float(ex[m150].mean()), xi_dev_max=float(ex[m150].max()),
            onset_n_m=float(trailing_onset(su, en, THR_N, sf)), onset_xi_m=float(trailing_onset(su, ex, THR_XI, sf)),
            onset_vx_m=float(trailing_onset(su, np.abs(evx), THR_VX, sf)),
            ax_mean=float(ax[m150].mean()), ax_min=float(ax[m150].min()), ax_max=float(ax[m150].max()), vx_at_fail=float(vx[-1]))
        d = e["decomp150"]
        ons = {"lateral_n": d["onset_n_m"], "heading": d["onset_xi_m"], "longitudinal_vx": d["onset_vx_m"]}
        e["first_to_deviate"] = max(ons, key=ons.get) if max(ons.values()) > 5 else "none>5m"
        e["phase_at_fail"] = corner_phase(t, sf % L, cache)
        i40 = np.searchsorted(su, sf - 40)
        e["phase_40m_before"] = corner_phase(t, su[max(i40, 0)] % L, cache)
        io = np.searchsorted(su, sf - max(d["onset_n_m"], 5))
        e["phase_at_n_onset"] = corner_phase(t, su[min(io, len(su) - 1)] % L, cache)
        ev.append(e)
    # dedupe by position: same track, |d s_mod| <= 50 m (circular)
    clusters = []
    for e in ev:
        for c in clusters:
            if c["track"] == e["track"]:
                L = cache[e["track"] + "_L"]; d = abs(c["s_mod"] - e["s_fail_mod"]); d = min(d, L - d)
                if d <= 50: c["members"].append(e); break
        else:
            clusters.append(dict(track=e["track"], s_mod=e["s_fail_mod"], members=[e]))
    summ = {}
    for key in [f"W{W}_B{B}_{m}" for W in (100, 200) for B in (10, 20) for m in ("rel", "abs0.5")]:
        ec = collections.Counter(e["ramp"][key]["cls"] for e in ev)
        cc = collections.Counter()
        for c in clusters:
            cs = set(m["ramp"][key]["cls"] for m in c["members"])
            cc[cs.pop() if len(cs) == 1 else "disagree"] += 1
        summ[key] = dict(events=dict(ec), positions=dict(cc))
    cl_out = [dict(track=c["track"], s_mod=c["s_mod"], n_events=len(c["members"]), ckpts=[m["ckpt"] for m in c["members"]]) for c in clusters]
    first = collections.Counter(e["first_to_deviate"] for e in ev)
    ph = collections.Counter(e["phase_40m_before"]["phase"] for e in ev)
    ph_fail = collections.Counter(e["phase_at_fail"]["phase"] for e in ev)
    ph_on = collections.Counter(e["phase_at_n_onset"]["phase"] for e in ev)
    # failure-reason distribution from existing eval json (no test tracks)
    def reasons(f):
        d = json.load(open(f))["students"]
        out = collections.Counter(); tot = collections.Counter()
        for r in d:
            if r["track"] in splits.TEST: continue
            k = (r["kind"], r["mode"]); tot[k] += 1
            if not r["valid"]: out[(k, r["reason"])] += 1
        return out, tot
    fr = {}
    for f in [ROOT / "studies/rg2_eval/run/eval_w8.json"] + [RUN / f"eval_d2_{n}_s{s}.json" for n in (60, 120) for s in (0, 1)]:
        o, tot = reasons(f)
        fr[f.name] = {f"{k[0]}|{k[1]}": dict(total=tot[k], **{rr: o[(k, rr)] for (kk, rr) in {x for x in o if x[0] == k}}) for k in tot}
    # aggregate student-mode, alone-or-d2 only: by reason
    agg = collections.Counter()
    for fn, dd in fr.items():
        for kk, v in dd.items():
            mode = kk.split("|")[1]
            if mode != "student": continue
            for rr, c in v.items():
                if rr != "total": agg[(fn, rr)] += c
    out = dict(n_events=len(ev), n_positions=len(clusters), clusters=cl_out, summary=summ, first_to_deviate=dict(first),
               phase_40m_before=dict(ph), phase_at_fail=dict(ph_fail), phase_at_n_onset=dict(ph_on), events=ev,
               failure_reasons=fr, failure_reasons_student_agg={f"{a}|{b}": c for (a, b), c in agg.items()},
               action_saturation="NOT AVAILABLE: traces store (t,s,n,dpsi,vx,shield state) only; commands were not recorded; recovering them needs a new closed-loop run (forbidden here). ax=dvx/dt is stored as a proxy only.")
    json.dump(out, open(RUN / "d1_reanalysis.json", "w"), indent=1, default=float)
    print(json.dumps(dict(n_events=len(ev), n_positions=len(clusters), summary=summ, first=dict(first), ph40=dict(ph), phfail=dict(ph_fail), phon=dict(ph_on)), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
