"""P8-8 / P8-9 (local): (a) H3: |lap2(dyn_body on) - lap2(dyn_body off)| / lap2 on the non-test 3D tracks, v3 reference controller, default parameters
otherwise;  (b) D5 information: wall time of one 2-lap closed-loop simulation (reference controller included), median of 5, 3D+dyn_body (default) vs
flat=True, on the four A/B tracks (suzuka is B and test-group: only times are recorded, never lap values for it).  Writes JSON, prints a table.
python3 -I -B scripts/v3/h3_lap_timing.py OUT.json"""
import json, os, statistics, sys, time
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
import ruler_v3.params as p3, ruler_v3.sim as s3, ruler_v3.track as t3
from ruler_v3.controllers.reference import ReferenceController as R3

H3_TRACKS = ["austin", "silverstone", "zandvoort", "brandshatch"]
TIME_TRACKS = ["austin", "silverstone", "zandvoort", "suzuka"]
out = {"h3": {}, "timing": {}}
for n in H3_TRACKS:
    tr = t3.load_track(n)
    on = s3.run_policy(R3(n).act, tr, p3.load_params())
    off = s3.run_policy(R3(n).act, tr, p3.load_params({"dyn_body": False}))
    ok = bool(on["valid"]) and bool(off["valid"])
    rel = abs(on["lap2"] - off["lap2"]) / off["lap2"] if ok else None
    out["h3"][n] = dict(valid=ok, lap2_on=on["lap2"], lap2_off=off["lap2"], rel=rel, h3_pass=bool(ok and rel < 0.003))
    print("H3", n, out["h3"][n], flush=True)
for n in TIME_TRACKS:
    tr = t3.load_track(n)
    rec = {}
    for label, ov in (("default_3d", None), ("flat", {"flat": True})):
        p = p3.load_params(ov) if ov else p3.load_params()
        s3.run_policy(R3(n).act, tr, p)                      # warm-up (numba compiled, caches hot)
        ts = []
        for _ in range(5):
            t0 = time.perf_counter(); r = s3.run_policy(R3(n).act, tr, p); ts.append(time.perf_counter() - t0)
        rec[label] = dict(median_s=statistics.median(ts), all_s=ts, steps=int(r.get("steps", 0)) if isinstance(r, dict) else 0, valid=bool(r["valid"]))
    rec["ratio_3d_over_flat"] = rec["default_3d"]["median_s"] / rec["flat"]["median_s"]
    out["timing"][n] = rec
    print("TIME", n, {k: (v["median_s"] if isinstance(v, dict) else v) for k, v in rec.items()}, flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1)
