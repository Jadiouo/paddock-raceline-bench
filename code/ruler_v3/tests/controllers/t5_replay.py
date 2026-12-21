"""V2-T9 test controller: open-loop replay of a recorded control sequence (delta, Fx, gear), ignoring the observations."""
import argparse
import json
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--controls", required=True, help="JSON file: [[delta, Fx, gear], ...]")
a = ap.parse_args()
seq = json.load(open(a.controls))
k = 0
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "end":
        break
    if msg["type"] != "obs":
        continue
    d, F, g = seq[min(k, len(seq) - 1)]
    k += 1
    sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
    sys.stdout.flush()
