"""Leave-one-out residuals (calibration_protocol.md sec.4) from the Phase 1 surrogate. No solves; reads calibration tracks' existing
design-point results + calibration_laps.csv only. Same objective/grids as fidelity_fit.py. usage: python -I -B scripts/fidelity_loo.py"""
import csv, json
from pathlib import Path
import numpy as np
R = Path("results_v2/studies/B_study/fidelity_p1")
TR = ["austin", "brandshatch", "catalunya", "sakhir", "saopaulo", "spielberg"]
M_LO = 1388.3 / 1430.0
real = {r["track"]: float(r["lap_s"]) for r in csv.DictReader(open("report/fidelity/calibration_laps.csv"))}
def T(t, c): return json.loads((R / t / f"{c}.json").read_text())["T"]
coef = {}
for t in TR:
    b = np.log(T(t, "base"))
    cm = np.polyfit([0, .05, .10, .15], [0] + [np.log(T(t, c)) - b for c in ("mu105", "mu110", "mu115")], 2)
    cp = np.polyfit([0, .0375, .075], [0] + [np.log(T(t, c)) - b for c in ("P1037", "P1075")], 2)
    cs = np.polyfit([0, 0.985420 - 1, M_LO - 1], [0] + [np.log(T(t, c)) - b for c in ("m985", "m971")], 2)
    coef[t] = (b, cm, cp, cs)
def pred(t, th):
    b, cm, cp, cs = coef[t]
    return np.exp(b + np.polyval(cm, th[0] - 1) + np.polyval(cp, th[1] - 1) + np.polyval(cs, th[2] - 1))
def resid(th, tr): return np.array([100 * np.log(pred(t, th) / real[t]) for t in tr])
def fit(tr):
    J = lambda th: np.median(np.abs(resid(th, tr))) ** 2 + 0.1 * sum((100 * (x - 1)) ** 2 for x in th)
    best = {"K1": (1e18, None), "K2": (1e18, None)}
    for a in np.arange(1.0, 1.1501, 0.0025):
        j = J((a, 1., 1.))
        if j < best["K2"][0]: best["K2"] = (j, (a, 1., 1.))
        for p in np.arange(1.0, 1.0751, 0.00125):
            for m in np.linspace(M_LO, 1.0, 41):
                j = J((a, p, m))
                if j < best["K1"][0]: best["K1"] = (j, (a, p, m))
    return {k: v[1] for k, v in best.items()}
out = {}
for k in ("K1", "K2"):
    out[k] = {}
for t in TR:
    th = fit([x for x in TR if x != t])
    for k in ("K1", "K2"):
        out[k][t] = dict(theta=[round(float(x), 4) for x in th[k]], loo_resid_pp=round(float(resid(th[k], [t])[0]), 3))
for k in out:
    r = np.array([out[k][t]["loo_resid_pp"] for t in TR])
    out[k]["_summary"] = dict(median_abs=round(float(np.median(np.abs(r))), 3), max_abs=round(float(np.abs(r).max()), 3))
print(json.dumps(out, indent=1))
Path("report/fidelity/phase1_loo.json").write_text(json.dumps(out, indent=1))
