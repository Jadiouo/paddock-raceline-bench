"""Phase 1 surrogate fit + candidate generation (plan: report/fidelity/phase1_plan.md). Reads ONLY calibration tracks' results and
calibration_laps.csv.  usage: python -I -B scripts/fidelity_fit.py [--tracks a,b,...]   (no test-group access; validation lap not read here)"""
import csv, json, sys, itertools
from pathlib import Path
import numpy as np
R = Path("results_v2/studies/B_study/fidelity_p1")
TR = sys.argv[sys.argv.index("--tracks") + 1].split(",") if "--tracks" in sys.argv else ["austin", "brandshatch", "catalunya", "sakhir", "saopaulo", "spielberg"]
M_LO = 1388.3 / 1430.0
real = {r["track"]: float(r["lap_s"]) for r in csv.DictReader(open("report/fidelity/calibration_laps.csv"))}
def T(t, c):
    d = json.loads((R / t / f"{c}.json").read_text()); assert d["converged"], (t, c); return d["T"]
coef = {}
inter = {}
for t in TR:
    b = np.log(T(t, "base"))
    xm = np.array([0, .05, .10, .15]); ym = np.array([b] + [np.log(T(t, c)) for c in ("mu105", "mu110", "mu115")]) - b
    cm = np.polyfit(xm, ym, 2)
    xp = np.array([0, .0375, .075]); yp = np.array([0] + [np.log(T(t, c)) - b for c in ("P1037", "P1075")])
    cp = np.polyfit(xp, yp, 2)
    xs = np.array([0, M_LO_ := (0.985420 - 1), M_LO - 1]); ys = np.array([0] + [np.log(T(t, c)) - b for c in ("m985", "m971")])
    cs = np.polyfit(xs, ys, 2)
    coef[t] = (b, cm, cp, cs)
def pred(t, th):
    b, cm, cp, cs = coef[t]
    return np.exp(b + np.polyval(cm, th[0] - 1) + np.polyval(cp, th[1] - 1) + np.polyval(cs, th[2] - 1))
for t in TR:
    for c, th in (("C1", (1.15, 1.075, M_LO)), ("C2", (1.075, 1.0375, 0.985420))):
        try: inter[(t, c)] = 100 * (np.log(T(t, c)) - np.log(pred(t, th)))
        except Exception: pass
def resid(th): return np.array([100 * np.log(pred(t, th) / real[t]) for t in TR])
def J(th):
    r = np.abs(resid(th)); return np.median(r) ** 2 + 0.1 * sum((100 * (x - 1)) ** 2 for x in th)
mu = np.arange(1.0, 1.1501, 0.0025); P = np.arange(1.0, 1.0751, 0.00125); mm = np.linspace(M_LO, 1.0, 41)
best = {"K1": (1e18, None), "K2": (1e18, None)}
for a in mu:
    j = J((a, 1.0, 1.0))
    if j < best["K2"][0]: best["K2"] = (j, (a, 1.0, 1.0))
    for p in P:
        for m in mm:
            j = J((a, p, m))
            if j < best["K1"][0]: best["K1"] = (j, (a, p, m))
out = {"tracks": TR, "real": {t: real[t] for t in TR}, "base_resid_pp": dict(zip(TR, resid((1, 1, 1)).round(3))),
       "interaction_err_pp": {f"{k[0]}:{k[1]}": round(v, 3) for k, v in inter.items()}, "candidates": {}}
out["candidates"]["K0"] = dict(theta=[1, 1, 1], J=J((1, 1, 1)), pred_resid_pp=dict(zip(TR, resid((1, 1, 1)).round(3))))
for k, (j, th) in best.items():
    out["candidates"][k] = dict(theta=[round(float(x), 6) for x in th], J=float(j), pred_resid_pp=dict(zip(TR, resid(th).round(3))),
                                pred_median_abs=float(np.median(np.abs(resid(th)))))
print(json.dumps(out, indent=1))
Path("report/fidelity/phase1_fit.json").write_text(json.dumps(out, indent=1, default=float))
