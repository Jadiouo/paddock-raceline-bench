"""V2-S4(7) test controller: open-loop and BLIND.  It records every message it receives (one file per run,
`obs_<time_ns>.jsonl` in --out-dir, so the files sort in run order) and replies with a fixed script that
ignores the observations: delta = 0, Fx = 0, gear 1 -> 2 at step 20 -> 3 at step 60.  Any dependence of the
recorded gear / gear_target / shift_left_ms on the disturbance would therefore be a side channel."""
import argparse
import json
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--out-dir", required=True)
a = ap.parse_args()
out = open(Path(a.out_dir) / f"obs_{time.time_ns()}.jsonl", "w", buffering=1)
k = 0
for line in sys.stdin:
    out.write(line)
    msg = json.loads(line)
    if msg["type"] == "end":
        break
    if msg["type"] != "obs":
        continue
    g = 1 if k < 20 else (2 if k < 60 else 3)
    k += 1
    sys.stdout.write(json.dumps({"delta": 0.0, "Fx": 0.0, "gear": g}) + "\n")
    sys.stdout.flush()
