"""Collect the R-G test-track scoring records into results_v2/rg/summary.json (and a Markdown table).  Reads only existing result files.
    python -B studies/G_eval/rg_collect.py
"""
import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = ROOT / "results_v2" / "rg" / "scores" / "runs"
B4 = json.loads((ROOT / "results_v2/studies/B_study/r_b4/summary.json").read_text())
B3 = json.loads((ROOT / "results_v2/studies/B_study/r_b3/summary.json").read_text())
GT3 = {"suzuka": 120.455, "monza": 105.000, "spa": 135.113, "budapest": 102.359}
TRACKS = ["suzuka", "monza", "spa", "budapest"]


def load(method, track):
    out = {"std": None, "off": None}
    for p in sorted(glob.glob(str(S / method / track / "*.json"))):
        if p.endswith(".runs.json") or p.endswith(".standard.json") or p.endswith(".policy.json"):
            continue
        d = json.load(open(p))
        if d.get("offmodel"):
            out["off"] = d
        elif d.get("disturbance"):
            out["std"] = d
    return out


def summ(method, track):
    r = load(method, track)
    row = {"method": method, "track": track}
    d = r["std"]
    if d:
        st = d["standard"]
        row.update(lap2=st["lap2"], valid=st["valid"], reason=st["reason"], min_margin=st["min_margin"], T_ref=d["T_ref"],
                   dist={"ok": d["disturbance"]["ok"], "K": d["disturbance"]["K"], "mean": d["disturbance"]["mean"], "worst": d["disturbance"].get("worst")},
                   std_resources=d["resources"], std_flags=d["flags"], isolation=d["isolation"], std_run=d["run_id"],
                   dist_cpu_max=max(x["cpu_time_s"] for x in d["disturbance"]["resources"]), dist_wall_max=max(x["wall_s"] for x in d["disturbance"]["resources"]),
                   method_files_sha256=d["method_files_sha256"], created=d["created_utc"])
    o = r["off"]
    if o:
        of = o["offmodel"]
        row["off"] = {"valid": sum(v["valid"] for v in of["per_scenario"].values()), "n": of["n"], "R_valid": of["R_valid"], "R_lo": of["R_lo"], "R_slow": of["R_slow"],
                      "per": {k: v["valid"] for k, v in of["per_scenario"].items()}, "cpu_max": max(x["cpu_time_s"] for x in of["resources"]),
                      "wall_max": max(x["wall_s"] for x in of["resources"]), "flags": o["flags"], "run": o["run_id"]}
    return row


def main():
    res = {}
    for t in TRACKS:
        res[t] = {"G": summ("G", t), "G_alone": summ("G_alone", t), "gt3": GT3[t]}
        b4, b3 = B4.get(t), B3.get(t)
        if b4:
            res[t]["B4"] = {"lap2": b4["lap2"], "valid": b4["valid"], "dist": b4["dist"], "off_valid": b4["off_valid"], "off_n": b4["off_n"], "R_lo": b4["R_lo"],
                            "per": b4["per"]}
        if b3 and "E2" in b3:
            e = b3["E2"]
            res[t]["E2"] = {"lap2": e["lap2"], "dist_ok": e["dist_ok"], "off_valid": e["off_valid"], "R_lo": e["R_lo"], "per": e["per"]}
        if b3:
            res[t]["T_ref_b3"] = b3.get("ref")
    (ROOT / "results_v2/rg/summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({t: {m: {k: v for k, v in res[t][m].items() if k in ("lap2", "valid", "dist", "off")} for m in ("G", "G_alone")} for t in TRACKS if res[t]["G"].get("lap2")}, indent=1)[:3000])


if __name__ == "__main__":
    main()
