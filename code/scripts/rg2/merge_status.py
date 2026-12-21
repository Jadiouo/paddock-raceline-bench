"""Merge Modal (data_aux/teacher/status.json, platform=modal) and school (.scratch/teacher_full/status_school.json) into
data_aux/teacher/status.json (union, + length_m, source) and print the statistics.  usage: python scripts/rg2/merge_status.py"""
import json, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
mp, sp = ROOT / "data_aux/teacher/status.json", ROOT / ".scratch/teacher_full/status_school.json"
m, s = json.loads(mp.read_text()), json.loads(sp.read_text())
m = {k: dict(v, platform=v.get("platform", "modal")) for k, v in m.items() if k not in s}   # idempotent: drop school rows already merged
allst = {}
for t, v in {**m, **s}.items():
    v = dict(v); v["track"] = t; v["source"] = t.split("_")[0]
    v["length_m"] = float(json.loads((ROOT / "data_aux/tracks" / t / "meta.json").read_text())["length_m"])
    allst[t] = v
mp.write_text(json.dumps(allst, indent=1, sort_keys=True))
def bucket(L): return "<3 km" if L < 3000 else "3-4.5 km" if L < 4500 else "4.5-5.5 km" if L < 5500 else ">5.5 km"
B = ["<3 km", "3-4.5 km", "4.5-5.5 km", ">5.5 km"]
def tab(keyf, keys):
    c = collections.defaultdict(lambda: [0, 0])
    for v in allst.values(): c[keyf(v)][0 if v["success"] else 1] += 1
    return {k: tuple(c[k]) for k in keys}
print("total", len(allst), "ok", sum(v["success"] for v in allst.values()))
for p in ("modal", "school"):
    vs = [v for v in allst.values() if v["platform"] == p]; print(p, len(vs), "ok", sum(v["success"] for v in vs))
print("source", tab(lambda v: v["source"], ["osm", "gen"]))
print("length", tab(lambda v: bucket(v["length_m"]), B))
for src in ("osm", "gen"): print(src, "x length", tab(lambda v, src=src: bucket(v["length_m"]) if v["source"] == src else "x", B))
print("platform x length", {p: tab(lambda v, p=p: bucket(v["length_m"]) if v["platform"] == p else "x", B) for p in ("modal", "school")})
print("failed stages", collections.Counter(v["failed_stage"] for v in allst.values() if not v["success"]).most_common())
print("failed stage x platform", collections.Counter((v["platform"], v["failed_stage"]) for v in allst.values() if not v["success"]).most_common())
