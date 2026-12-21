"""Phase 0: deterministic calibration/holdout split. Reads NO lap times and NO test-group files.
Stdlib only. Usage: python -I -B scripts/fidelity_split.py [--write]"""
import hashlib, json, random, sys
SEED = 20261015
VERIFIED = ["sakhir", "spielberg", "yasmarina"]            # config verified by official sheet / fiawec length
POOL_OTHER = sorted(["austin", "brandshatch", "catalunya", "hockenheim", "melbourne",
                     "nuerburgring", "sepang", "shanghai", "saopaulo"])
VALIDATION = ["silverstone"]                               # validation group; selection/stopping only
EXCLUDED = {"zandvoort": "official timing sheet: Conditions Wet",
            "melbourne": "lap time 1:54.498 single-sourced (australiangt.com.au); no independent confirmation after recheck 2026-10-15; user ruling: \"再查一次，查不到就排除\""}
rng = random.Random(SEED)
order = POOL_OTHER[:]
rng.shuffle(order)
# shuffle is done on the ORIGINAL pool (incl. melbourne) so earlier assignments are unchanged; excluded tracks are removed afterwards (no re-shuffle)
calib = sorted(t for t in VERIFIED + order[:6] if t not in EXCLUDED)
holdout = sorted(t for t in order[6:] if t not in EXCLUDED)
out = {"seed": SEED, "algorithm": "random.Random(seed).shuffle(sorted unverified-config pool); first 6 -> calibration, last 3 -> holdout; verified-config tracks fixed in calibration; excluded tracks removed after the shuffle (no re-shuffle)",
       "calibration": calib, "sealed_holdout": holdout, "validation_selection_only": VALIDATION,
       "excluded_from_pool": EXCLUDED}
txt = json.dumps(out, indent=2, sort_keys=True) + "\n"
print(txt)
print("sha256", hashlib.sha256(txt.encode()).hexdigest())
if "--write" in sys.argv:
    open("report/fidelity/calibration_split.json", "w").write(txt)
