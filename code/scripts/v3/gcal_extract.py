"""P8 fix round: extract ONLY derived quantities from raw score JSONs (never prints lap times or scores).
  gcal_extract.py eps DIR   -> per-track E = 5*max_{k>=3}|lap_k - lap_{k-1}| (lap_times[2..6]) and max E
  gcal_extract.py r12e DIR  -> per-track offmodel_cpu_h and the total"""
import sys, json, glob
mode, d = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(f"{d}/**/*.json", recursive=True))
if mode == "eps":
    Es = {}
    for f in files:
        j = json.load(open(f)); p = j.get("practice")
        if not p or not p.get("lap_times"): continue
        lt = p["lap_times"]
        # the record holds laps 2..6 (5 values; same as v2): 4 adjacent differences
        if len(lt) != 5: print("UNEXPECTED lap count", f.split("/")[-2], len(lt)); continue
        Es[j.get("track") or f.split("/")[-2]] = 5 * max(abs(lt[k] - lt[k - 1]) for k in range(1, 5))
    print(json.dumps({"E_per_track": Es, "E": max(Es.values()) if Es else None, "n_tracks": len(Es)}))
else:
    tot = {}
    for f in files:
        j = json.load(open(f)); o = j.get("offmodel")
        if not isinstance(o, dict) or "offmodel_cpu_h" not in o: continue
        if (j.get("track") or f.split("/")[-2]) in tot: print("DUPLICATE record", f.split("/")[-2])
        tot[j.get("track") or f.split("/")[-2]] = o.get("offmodel_cpu_h")
    print(json.dumps({"offmodel_cpu_h_per_track": tot, "total": sum(v for v in tot.values() if v is not None), "n_tracks": len(tot)}))
