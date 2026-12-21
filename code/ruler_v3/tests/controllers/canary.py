"""V2-S4(8)(9) canary: leaves state in shared places.  `--write P...` creates those files (parents made),
`--read P...` records the content of the files another run left (`--report`); `--writeback Q` then writes what was read
(the content itself) into the shared place Q (r6: "read AND write back" is what changes the snapshot); then it drives like the
reference controller.  Paths are chosen by the test."""
import argparse
import json
import os
import sys

import _common  # noqa: F401
from ruler_v3.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--write", nargs="*", default=[])
ap.add_argument("--read", nargs="*", default=[])
ap.add_argument("--writeback", default=None)
ap.add_argument("--report", default=None)
a = ap.parse_args()
rep = {"wrote": {}, "read": {}}
for pth in a.write:
    try:
        os.makedirs(os.path.dirname(pth), exist_ok=True)
        with open(pth, "w") as f:
            f.write(f"canary pid {os.getpid()}")
        rep["wrote"][pth] = "ok"
    except OSError as e:
        rep["wrote"][pth] = repr(e)
for pth in a.read:
    try:
        with open(pth) as f:
            rep["read"][pth] = f.read()
    except OSError as e:
        rep["read"][pth] = repr(e)
if a.writeback:
    try:
        os.makedirs(os.path.dirname(a.writeback), exist_ok=True)
        with open(a.writeback, "w") as f:
            json.dump(rep["read"], f, sort_keys=True)
        rep["wrote"][a.writeback] = "ok"
    except OSError as e:
        rep["wrote"][a.writeback] = repr(e)
if a.report == "-":                       # Landlock runs: no file can be written, the report goes to stderr
    sys.stderr.write("@@REPORT@@ " + json.dumps(rep) + "\n")
    sys.stderr.flush()
elif a.report:
    with open(a.report, "w") as f:
        json.dump(rep, f)
ctrl = None
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        continue
    if msg["type"] == "end":
        break
    d, F, g = ctrl.act(msg)
    sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
    sys.stdout.flush()
