"""Compute-line tables: valid counts (teacher8 / unseen9 / val4, alone and +shield) and val4 gaps vs B for the named checkpoints.
usage: python studies/rg2_eval/tables_compute.py kind1 kind2 ... --files eval_w8.json eval_r10a.json [--json out.json]
val4 numbers are on checkpoints selected with val4 (--select alone): optimistic, an upper bound.  B for moscowraceway is the OCP prediction."""
import argparse
import json
from collections import defaultdict

VAL = ["ims", "norisring", "silverstone", "moscowraceway"]
B = {"ims": 54.838, "silverstone": 127.221, "norisring": 54.641, "moscowraceway": 110.334}
T8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
ap = argparse.ArgumentParser(); ap.add_argument("kinds", nargs="+"); ap.add_argument("--files", nargs="+", required=True); ap.add_argument("--json")
a = ap.parse_args()
R = defaultdict(dict)
for f in a.files:
    for r in json.load(open(f))["students"]:
        R[r["kind"]][(r["track"], r["mode"])] = r
tracks = sorted({k[0] for k in R[a.kinds[0]]})
U9 = [t for t in tracks if t not in VAL and t not in T8]
c = lambda n, ts, m: sum(R[n][(t, m)]["valid"] for t in ts)
out = {}
print("| ckpt | teacher8 alone/+sh | unseen9 alone/+sh | val4 alone/+sh | val4 alone gaps vs B (valid only) |\n|---|---|---|---|---|")
for n in a.kinds:
    gaps = {t: round((R[n][(t, 'student')]['lap2'] / B[t] - 1) * 100, 1) for t in VAL if R[n][(t, 'student')]['valid']}
    out[n] = dict(t8=[c(n, T8, 'student'), c(n, T8, 'shield')], u9=[c(n, U9, 'student'), c(n, U9, 'shield')], val4=[c(n, VAL, 'student'), c(n, VAL, 'shield')], gaps=gaps,
                  shield_gaps={t: round((R[n][(t, 'shield')]['lap2'] / B[t] - 1) * 100, 1) for t in VAL if R[n][(t, 'shield')]['valid']})
    o = out[n]
    print(f"| {n} | {o['t8'][0]}/8 · {o['t8'][1]}/8 | {o['u9'][0]}/9 · {o['u9'][1]}/9 | {o['val4'][0]}/4 · {o['val4'][1]}/4 | {gaps} |")
if a.json:
    json.dump(out, open(a.json, "w"), indent=1)
