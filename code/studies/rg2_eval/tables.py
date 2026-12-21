"""Tables for report/rg2_train_results.md from eval.json (R-G2 step 5)."""
import json
import sys
from collections import defaultdict

d = json.load(open(sys.argv[1]))
VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
B = {"ims": 54.838, "silverstone": 127.221, "norisring": 54.641, "moscowraceway": 110.334}   # B lap2; moscowraceway = OCP predicted T_ocp (tracker invalid, vx_below_5), NOT ruler-measured
R = defaultdict(dict)
for r in d["students"]:
    R[r["kind"]][(r["track"], r["mode"])] = r
names = ["rg_old", "uni_alone", "uni_shield", "hp_alone", "hp_shield", "ctrl8_alone", "ctrl8_shield", "unis1_alone", "unis1_shield"] + (["w8_alone", "w8_shield"] if any(r["kind"] == "w8_alone" for r in d["students"]) else [])
f = lambda r: (f"{r['lap2']:.2f}" if r["valid"] else "X(" + str(r["reason"]) + ")")
print("### validation tracks (student alone / student+shield: lap2 s or X(reason))")
print("| ckpt | track | alone | +shield | B | alone vs B | +shield vs B |\n|---|---|---|---|---|---|---|")
for n in names:
    for t in VAL:
        a, s = R[n][(t, "student")], R[n][(t, "shield")]
        b = B.get(t)
        ga = f"{(a['lap2']/b-1)*100:+.1f}%" if b and a["valid"] else "-"
        gs = f"{(s['lap2']/b-1)*100:+.1f}%" if b and s["valid"] else "-"
        print(f"| {n} | {t} | {f(a)} | {f(s)} | {b or 'pending'} | {ga} | {gs} |")
TEACH8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
TR = sorted({k[0] for k in R['rg_old']} - set(VAL))
UNSEEN = [t for t in TR if t not in TEACH8]
print("\n### counts (valid / n): teacher8 | unseen9 | val4, alone and +shield")
print("| ckpt | t8 alone | t8 +shield | unseen9 alone | unseen9 +shield | val4 alone | val4 +shield | backup_frac mean (train17 +shield) |\n|---|---|---|---|---|---|---|---|")
for n in names:
    c = lambda ts, m: f"{sum(R[n][(t, m)]['valid'] for t in ts)}/{len(ts)}"
    bf = sum(R[n][(t, "shield")].get("backup_frac", 0) or 0 for t in TR) / len(TR)
    print(f"| {n} | {c(TEACH8,'student')} | {c(TEACH8,'shield')} | {c(UNSEEN,'student')} | {c(UNSEEN,'shield')} | {c(VAL,'student')} | {c(VAL,'shield')} | {bf:.3f} |")
nv = sum(1 for r in d["students"] if r["track"] in VAL); nt = len(d["students"]) - nv
print(f"\neval.json rows: students {len(d['students'])} (val {nv}, train {nt}), teacher {len(d['teacher'])}")
print("\n### min margin (m) of VALID alone runs, per ckpt: val tracks and teacher8 (teacher8 row also the teacher)")
for n in names:
    mv = [(t, round(R[n][(t,'student')]['min_margin'],2)) for t in VAL if R[n][(t,'student')]['valid']]
    m8 = [(t, round(R[n][(t,'student')]['min_margin'],2)) for t in TEACH8 if R[n][(t,'student')]['valid']]
    print(n, "val:", mv, "| teacher8:", m8)
print("teacher min_margin:", {r['track']: (round(r['min_margin'],2) if r['min_margin'] is not None else None) for r in d['teacher']})
print("\n### valid alone gap vs teacher on teacher8 (valid points only)")
for n in names:
    g = [(t, round((R[n][(t,'student')]['lap2']/Tm[t]-1)*100,1)) for t in TEACH8 if R[n][(t,'student')]['valid'] and (Tm:=({r['track']: r['lap2'] for r in d['teacher'] if r['valid']})).get(t)]
    print(n, g)
print("\n### teacher tracks (8 R-G): teacher lap2 vs students (alone / +shield)")
T = {r["track"]: r for r in d["teacher"]}
print("| track | teacher | " + " | ".join(f"{n} alone/+sh" for n in names) + " |\n|" + "---|" * (2 + len(names)))
for t, r in T.items():
    row = [f"{r['lap2']:.2f}" if r["valid"] else "X"]
    for n in names:
        a, s = R[n][(t, "student")], R[n][(t, "shield")]
        row.append(f"{f(a)}/{f(s)}")
    print(f"| {t} | " + " | ".join(row) + " |")
print("\n### all training tracks, alone valid (ckpt: tracks)")
for n in names:
    print(n, "alone:", [t for t in TR if R[n][(t, 'student')]['valid']], "| shield invalid:", [t for t in TR if not R[n][(t, 'shield')]['valid']])
