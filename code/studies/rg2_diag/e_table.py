"""E1/E2 tables per the pre-registered criteria (report/compute_e_cheap_criteria.md). usage: python e_table.py e1|e2"""
import json, os, sys
R = "studies/rg2_eval/run/"; S = ".scratch/rg2diag/"
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
B = {"ims": 54.838, "silverstone": 127.221, "norisring": 54.641, "moscowraceway": 110.334}
T8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
SRC = {"w8_s0": (R + "eval_w8.json", "w8_alone"), "w8_s1": (R + "eval_r10a.json", "w8s1_alone")}
for e in ("e1", "e2"):
    for s in (0, 1): SRC[f"{e}_s{s}"] = (f"{S}{e}_s{s}/eval.json", f"{e}_s{s}_alone")
def row(key):
    f, ka = SRC[key]
    if not os.path.exists(f): return None
    rows = {(r["kind"], r["track"], r["mode"]): r for r in json.load(open(f))["students"]}
    tr = sorted({t for (kd, t, m) in rows if kd == ka}); u9 = [t for t in tr if t not in VAL and t not in T8]
    assert len(tr) == 21, len(tr)
    c = lambda ts, m: sum(rows[(ka, t, m)]["valid"] for t in ts)
    return dict(t8=(c(T8, "student"), c(T8, "shield")), u9=(c(u9, "student"), c(u9, "shield")), val4=(c(VAL, "student"), c(VAL, "shield")),
                gaps={t: round((rows[(ka, t, "student")]["lap2"] / B[t] - 1) * 100, 1) for t in VAL if rows[(ka, t, "student")]["valid"]})
mean = lambda v: sum(v) / len(v)
which = sys.argv[1]
res = {k: row(k) for k in SRC if row(k)}
for k, d in res.items(): print(k, d)
if which == "e1":
    v = [res[f"e1_s{s}"]["t8"][0] for s in (0, 1)]
    print("teacher8 alone valid:", v, "mean", mean(v), "VERDICT:", "容量/訓練足夠" if mean(v) >= 7.5 else "訓練賽道都學不好，容量／訓練是主要問題")
else:
    sc = lambda p: mean([res[f"{p}_s{s}"]["val4"][0] + res[f"{p}_s{s}"]["t8"][0] for s in (0, 1)])
    a, b = sc("e2"), sc("w8")
    print("alone val4+t8 mean: E2", a, "V-w8", b, "diff", a - b, "cond1", a >= b + 2)
    ok2 = True
    for nm in ("val4", "t8", "u9"):
        x = mean([res[f"e2_s{s}"][nm][1] for s in (0, 1)]); y = mean([res[f"w8_s{s}"][nm][1] for s in (0, 1)])
        print("shield col", nm, "E2", x, "V-w8", y, "ok", x >= y - 1); ok2 &= x >= y - 1
    print("VERDICT:", "有效" if (a >= b + 2 and ok2) else "無效")
json.dump(res, open(f"studies/rg2_diag/run/{which}_table.json", "w"), indent=1)
