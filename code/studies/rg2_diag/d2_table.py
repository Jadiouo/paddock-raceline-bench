"""D2 table: valid counts and S(n) per the pre-registered criterion. usage: python d2_table.py"""
import json, os
R = "studies/rg2_eval/run/"; S = ".scratch/rg2diag/"
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
B = {"ims": 54.838, "silverstone": 127.221, "norisring": 54.641, "moscowraceway": 110.334}
T8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
src = {(234, 0): (R + "eval_w8.json", "w8_alone", "w8_shield"), (234, 1): (R + "eval_r10a.json", "w8s1_alone", "w8s1_shield")}
for n in (60, 120):
    for s in (0, 1):
        src[(n, s)] = (f"{S}d2_{n}_s{s}/eval.json", f"d2_{n}_s{s}_alone", f"d2_{n}_s{s}_shield")
res = {}
for k, (f, ka, ks) in sorted(src.items()):
    if not os.path.exists(f): continue
    rows = {(r["kind"], r["track"], r["mode"]): r for r in json.load(open(f))["students"]}
    tr = sorted({t for (kd, t, m) in rows if kd == ka})
    u9 = [t for t in tr if t not in VAL and t not in T8]
    c = lambda kd, ts, m: sum(rows[(kd, t, m)]["valid"] for t in ts)
    d = dict(t8=(c(ka, T8, "student"), c(ka, T8, "shield")), u9=(c(ka, u9, "student"), c(ka, u9, "shield")), val4=(c(ka, VAL, "student"), c(ka, VAL, "shield")),
             gaps={t: round((rows[(ka, t, "student")]["lap2"] / B[t] - 1) * 100, 1) for t in VAL if rows[(ka, t, "student")]["valid"]},
             shield_ckpt=dict(t8=(c(ks, T8, "student"), c(ks, T8, "shield")), u9=(c(ks, u9, "student"), c(ks, u9, "shield")), val4=(c(ks, VAL, "student"), c(ks, VAL, "shield"))))
    d["score"] = d["val4"][0] + d["u9"][0]
    res[f"{k[0]}_s{k[1]}"] = d
    print(k, d)
S_ = {}
for n in (60, 120, 234):
    v = [res[f"{n}_s{s}"]["score"] for s in (0, 1) if f"{n}_s{s}" in res]
    if len(v) == 2: S_[n] = sum(v) / 2
print("S(n):", S_)
if len(S_) == 3:
    print("monotone:", S_[60] <= S_[120] <= S_[234], "diff234-60:", S_[234] - S_[60], "VERDICT:", "賽道數有效" if (S_[60] <= S_[120] <= S_[234] and S_[234] - S_[60] >= 2) else "沒有證據顯示賽道數有效")
json.dump(res, open("studies/rg2_diag/run/d2_table.json", "w"), indent=1)
