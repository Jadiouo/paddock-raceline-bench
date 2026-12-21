"""Summarise studies/aux_eval/run/eval_aux_alone.json as in PREREG.md 'What is reported'. Prints markdown; numbers come only from the raw file
(and data_aux/teacher/legality_ramp.json for the teacher second lap)."""
import json
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[2]
raw = json.loads((R / "studies/aux_eval/run/eval_aux_alone.json").read_text())
rows = raw["students"]
teach = json.loads((R / "data_aux/teacher/legality_ramp.json").read_text())
SEEDS = [("s0", "V-w8 seed 0"), ("s1", "V-w8 seed 1"), ("s2", "V-w8 seed 2")]
reason_names = {"off_track", "vx_below_5", "ERROR"}


def q(v):
    return "n/a" if not len(v) else "%.1f / %.1f / %.1f" % tuple(np.percentile(v, [50, 25, 75]))


def stats(rs, with_ratio):
    n = len(rs); val = [r for r in rs if r["valid"]]
    c = {}
    for r in rs:
        if not r["valid"]:
            c[r["reason"]] = c.get(r["reason"], 0) + 1
    other = {k: v for k, v in c.items() if k not in ("off_track", "vx_below_5")}
    te = [r["s_end"] for r in rs if r["s_end"] is not None]
    ratio = [r["lap2"] / teach[r["track"]]["lap2"] for r in val] if with_ratio else None
    return n, len(val), c.get("off_track", 0), c.get("vx_below_5", 0), other, q(te), (None if ratio is None else (len(ratio), float(np.median(ratio)) if ratio else None))


def table(prefix, title):
    out = [f"#### {title}", "", "| seed | group | valid / total | off_track | vx_below_5 | other failures | termination time s: median / Q1 / Q3 | median lap2 ratio to teacher (n valid) |", "|---|---|---|---|---|---|---|---|"]
    for k, nm in SEEDS:
        for g in ("AUX-TRAINED", "AUX-HELDOUT"):
            rs = [r for r in rows if r["kind"] == k and r["group"] == g and r["track"].startswith(prefix)]
            if not rs:
                continue
            n, v, o, x, other, tq, ra = stats(rs, g == "AUX-TRAINED")
            rt = "not computed (no teacher lap)" if ra is None else ("n/a (0 valid)" if ra[1] is None else "%.3f (%d)" % (ra[1], ra[0]))
            out.append(f"| {nm} | {g} | {v} / {n} | {o} | {x} | {other or 0} | {tq} | {rt} |")
    return "\n".join(out)


print(table("", "All auxiliary tracks (generated + map data)"))
print()
print(table("gen_", "Generated tracks (gen_)"))
print()
print(table("osm_", "Map-data tracks (osm_)"))
print()
print("#### Reading (A = valid fraction on AUX-TRAINED, student alone)\n")
for k, nm in SEEDS:
    rs = [r for r in rows if r["kind"] == k and r["group"] == "AUX-TRAINED"]
    v = sum(r["valid"] for r in rs)
    print(f"- {nm}: A = {v}/{len(rs)} = {100*v/len(rs):.1f}%")
print("\nrows:", len(rows), "errors:", sum(1 for r in rows if r.get("error")), "reasons:", sorted({str(r["reason"]) for r in rows}))
print("group sizes per seed:", {g: sum(1 for r in rows if r["kind"] == "s0" and r["group"] == g) for g in sorted({r["group"] for r in rows})})
