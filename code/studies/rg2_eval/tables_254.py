"""Tables for report/rg2_addendum_254.md: eval_w8.json + eval_ftgo.json + eval_254.json.
    python studies/rg2_eval/tables_ftgo.py studies/rg2_eval/run/eval_w8.json studies/rg2_eval/run/eval_ftgo.json"""
import json, sys
from collections import defaultdict
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
B = {"ims": 54.838, "silverstone": 127.221, "norisring": 54.641, "moscowraceway": 110.334}   # moscowraceway = OCP predicted, not ruler-measured
TEACH8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
R = defaultdict(dict); T = {}
for fn in sys.argv[1:]:
    d = json.load(open(fn))
    for r in d["students"]:
        R[r["kind"]][(r["track"], r["mode"])] = r
    for r in d.get("teacher", []):
        T[r["track"]] = r
names = ["rg_old", "ctrl8_alone", "uni_alone", "unis1_alone", "hp_alone", "w8_alone", "ft8_alone", "ga_alone", "oa_alone", "a254_alone", "a254hp_alone"]
names = [n for n in names if n in R]
TR = sorted({k[0] for k in R["rg_old"]} - set(VAL)); UNSEEN = [t for t in TR if t not in TEACH8]
cnt = lambda n, ts, m: sum(R[n][(t, m)]["valid"] for t in ts)
print("| ckpt | teacher8 (alone / +shield) | unseen9 | val4 |\n|---|---|---|---|")
for n in names:
    print(f"| {n} | " + " | ".join(f"{cnt(n,ts,'student')}/{len(ts)} / {cnt(n,ts,'shield')}/{len(ts)}" for ts in (TEACH8, UNSEEN, VAL)) + " |")
f = lambda r, b: (f"{r['lap2']:.2f} ({(r['lap2']/b-1)*100:+.1f}%)" if r["valid"] else "X(" + str(r["reason"]) + ")")
print("\n| ckpt | " + " | ".join(f"{t} (B {B[t]})" for t in VAL) + " |\n|---|---|---|---|---|")
for n in names:
    print(f"| {n} | " + " | ".join(f(R[n][(t, 'student')], B[t]) for t in VAL) + " |")
print("\nmin margin (m), valid alone runs: teacher8 | val4")
for n in names:
    m8 = [round(R[n][(t, 'student')]['min_margin'], 2) for t in TEACH8 if R[n][(t, 'student')]['valid']]
    mv = [round(R[n][(t, 'student')]['min_margin'], 2) for t in VAL if R[n][(t, 'student')]['valid']]
    print(f"{n}: t8 n={len(m8)} min={min(m8) if m8 else None} med={sorted(m8)[len(m8)//2] if m8 else None} | val {mv}")
print("\nval4 +shield gap vs B:")
for n in names:
    print(n, [f(R[n][(t, 'shield')], B[t]) for t in VAL])
print("\nteacher8 valid alone:")
for n in names:
    print(n, [t for t in TEACH8 if R[n][(t, 'student')]['valid']], "| unseen9 alone valid:", [t for t in UNSEEN if R[n][(t, 'student')]['valid']])
