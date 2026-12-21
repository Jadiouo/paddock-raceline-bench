"""Phase 1 selection (plan rule): among K0/K1/K2 choose min calibration median|r|; if within 0.3 pp choose smaller Silverstone |r|.
Reads calibration_laps.csv and validation_laps.csv only.  Writes report/fidelity/phase1_select.json and, with --freeze, frozen_params_p1.json."""
import csv, json, sys
from pathlib import Path
import numpy as np
R = Path("results_v2/studies/B_study/fidelity_p1")
TR = ["austin", "brandshatch", "catalunya", "sakhir", "saopaulo", "spielberg"]
real = {r["track"]: float(r["lap_s"]) for r in csv.DictReader(open("report/fidelity/calibration_laps.csv"))}
real.update({r["track"]: float(r["lap_s"]) for r in csv.DictReader(open("report/fidelity/validation_laps.csv"))})
th = {"K0": [1, 1, 1], "K1": [1.105, 1.045, 1388.3 / 1430.0], "K2": [1.12, 1.0, 1.0]}
rows = {}
for k in th:
    c = "base" if k == "K0" else k
    rr = {}
    for t in TR + ["silverstone"]:
        d = json.loads((R / t / f"{c}.json").read_text())
        rr[t] = dict(T=d["T"], resid_pp=100 * np.log(d["T"] / real[t]), converged=d["converged"])
    med = float(np.median([abs(rr[t]["resid_pp"]) for t in TR]))
    rows[k] = dict(theta=th[k], per_track=rr, median_abs_cal=med, silverstone_abs=abs(rr["silverstone"]["resid_pp"]))
order = sorted(rows, key=lambda k: rows[k]["median_abs_cal"])
best = order[0]
for k in order[1:]:
    if abs(rows[k]["median_abs_cal"] - rows[best]["median_abs_cal"]) < 0.3 and rows[k]["silverstone_abs"] < rows[best]["silverstone_abs"]:
        best = k
out = dict(rows=rows, selected=best, rule="min calibration median|r|; if <0.3pp apart pick smaller Silverstone |r|")
Path("report/fidelity/phase1_select.json").write_text(json.dumps(out, indent=1, default=float))
for k in rows:
    print(k, rows[k]["theta"], "median|r|=%.3f" % rows[k]["median_abs_cal"], "silv=%.3f" % rows[k]["per_track"]["silverstone"]["resid_pp"],
          {t: round(rows[k]["per_track"][t]["resid_pp"], 2) for t in TR}, [t for t in rows[k]["per_track"] if not rows[k]["per_track"][t]["converged"]])
print("selected", best)
if "--freeze" in sys.argv:
    Path("report/fidelity/frozen_params_p1.json").write_text(json.dumps(dict(selected=best, theta=dict(zip(["mu_scale", "torque_scale", "mass_scale"], th[best]))), indent=1))
