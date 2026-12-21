"""K3 candidate (s_mu, s_P free; mass FIXED) from the existing Phase 1 surrogate. No solves. Same objective/grids/surrogate as
fidelity_fit.py / fidelity_loo.py. Silverstone/hockenheim/sepang have only one real solve (K1; silverstone also K0,K2), so their
prediction uses the calibration-pooled mean sensitivity anchored at that solve (validated on silverstone's K0/K2 solves).
Holdout was ALREADY VIEWED: holdout numbers are descriptive, not a blind test. usage: python -I -B scripts/fidelity_k3.py"""
import csv, json
from pathlib import Path
import numpy as np
R = Path("results_v2/studies/B_study/fidelity_p1")
TR = ["austin", "brandshatch", "catalunya", "sakhir", "saopaulo", "spielberg"]
M_LO = 1388.3 / 1430.0
real = {r["track"]: float(r["lap_s"]) for r in csv.DictReader(open("report/fidelity/calibration_laps.csv"))}
real["silverstone"] = 116.569; real["hockenheim"] = 96.259; real["sepang"] = 123.893
def T(t, c): return json.loads((R / t / f"{c}.json").read_text())["T"]
coef = {}
for t in TR:
    b = np.log(T(t, "base"))
    cm = np.polyfit([0, .05, .10, .15], [0] + [np.log(T(t, c)) - b for c in ("mu105", "mu110", "mu115")], 2)
    cp = np.polyfit([0, .0375, .075], [0] + [np.log(T(t, c)) - b for c in ("P1037", "P1075")], 2)
    cs = np.polyfit([0, 0.985420 - 1, M_LO - 1], [0] + [np.log(T(t, c)) - b for c in ("m985", "m971")], 2)
    coef[t] = (b, cm, cp, cs)
def delta(t, th):  # log-T change vs base for calibration track t
    b, cm, cp, cs = coef[t]
    return np.polyval(cm, th[0] - 1) + np.polyval(cp, th[1] - 1) + np.polyval(cs, th[2] - 1)
def pred(t, th): return float(np.exp(coef[t][0] + delta(t, th)))
def pooled(th, tr=TR): return float(np.mean([delta(t, th) for t in tr]))
def resid(th, tr): return np.array([100 * np.log(pred(t, th) / real[t]) for t in tr])
A = np.arange(1.0, 1.1501, 0.0025); P = np.arange(1.0, 1.0751, 0.00125)
def fit(tr, m):
    best = (1e18, None)
    for a in A:
        for p in P:
            th = (a, p, m)
            j = np.median(np.abs(resid(th, tr))) ** 2 + 0.1 * sum((100 * (x - 1)) ** 2 for x in th)
            if j < best[0]: best = (j, th)
    return best
def r3(x): return round(float(x), 3)
# pooled-transfer validation on silverstone: base->K1, base->K2 actual solves
K1 = (1.105, 1.045, 0.970839); K2 = (1.12, 1., 1.)
sb = T("silverstone", "base")
val = {k: dict(actual_T=T("silverstone", k), pooled_pred_T=r3(sb * np.exp(pooled(th))), err_pp=r3(100 * np.log(sb * np.exp(pooled(th)) / T("silverstone", k))))
       for k, th in (("K1", K1), ("K2", K2))}
hold = {"silverstone": T("silverstone", "K1"), "hockenheim": T("hockenheim", "base"), "sepang": T("sepang", "base")}  # these 'base.json' for hockenheim/sepang are the K1 solves (phase1.md)
def pred_other(t, th): return hold[t] * np.exp(pooled(th) - pooled(K1))
out = {"note": "holdout (hockenheim, sepang) already viewed; numbers below are NOT a blind test. Nothing frozen.",
       "pooled_transfer_validation_silverstone": val, "candidates": {}}
for name, th in (("K1", K1), ("K2", K2)):
    out["candidates"][name] = dict(theta=list(th), cal_resid_pp={t: r3(x) for t, x in zip(TR, resid(th, TR))},
        cal_median_abs=r3(np.median(np.abs(resid(th, TR)))), silverstone_pp={}, holdout_pred_pp={})
for m_kg in (1388.3, 1408.3, 1430.0):
    m = m_kg / 1430.0
    j, th = fit(TR, m)
    loo = {}
    for t in TR:
        th_l = fit([x for x in TR if x != t], m)[1]
        loo[t] = dict(theta=[r3(th_l[0]), r3(th_l[1])], resid_pp=r3(resid(th_l, [t])[0]))
    lr = np.array([v["resid_pp"] for v in loo.values()])
    out["candidates"][f"K3@{m_kg}"] = dict(mass_kg=m_kg, mass_scale=round(m, 6), s_mu=r3(th[0]), s_P=r3(th[1]),
        s_mu_at_bound=bool(th[0] in (A[0], A[-1]) or abs(th[0] - A[-1]) < 1e-9), s_P_at_bound=bool(abs(th[1] - P[-1]) < 1e-9 or th[1] == 1.0),
        J=r3(j), cal_resid_pp={t: r3(x) for t, x in zip(TR, resid(th, TR))}, cal_median_abs=r3(np.median(np.abs(resid(th, TR)))),
        cal_max_abs=r3(np.abs(resid(th, TR)).max()), loo=loo, loo_median_abs=r3(np.median(np.abs(lr))), loo_max_abs=r3(np.abs(lr).max()), silverstone_pp={}, holdout_pred_pp={})
    out["candidates"][f"K3@{m_kg}"]["th_full"] = [float(x) for x in th]
# K1 / K2 LOO from phase1_loo.json
L = json.load(open("report/fidelity/phase1_loo.json"))
for k in ("K1", "K2"): out["candidates"][k]["loo_median_abs"] = L[k]["_summary"]["median_abs"]; out["candidates"][k]["loo_max_abs"] = L[k]["_summary"]["max_abs"]
for name, c in out["candidates"].items():
    th = tuple(c.pop("th_full", c["theta"] if "theta" in c else None) or (c["s_mu"], c["s_P"], c["mass_scale"]))
    for t in ("silverstone", "hockenheim", "sepang"):
        T_ = pred_other(t, th)
        c["silverstone_pp" if t == "silverstone" else "holdout_pred_pp"][t] = r3(100 * np.log(T_ / real[t]))
out["candidates"]["K3@1388.3_equals_K1"] = bool(abs(out["candidates"]["K3@1388.3"]["s_mu"] - 1.105) < 1e-9 and abs(out["candidates"]["K3@1388.3"]["s_P"] - 1.045) < 1e-9)
print(json.dumps(out, indent=1))
Path("report/fidelity/phase1_k3.json").write_text(json.dumps(out, indent=1))
