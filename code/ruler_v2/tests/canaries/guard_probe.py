"""Probe for V2-R1(a)(b)(c): python -I -B guard_probe.py <repo copy> <phase: train|eval|unset> <cases.json>

cases.json: list of {"op": "load" | "build", "name": str, "data_dir": str | null}.  The probe seals the guard phase
(train / eval; `unset` = the process was not started by train_audited), runs every case, prints one JSON document
{"results": [...], "records": [...audit records the guard sent to its sink...]} on stdout.  No judgement here."""
import json
import sys

root, phase, cases_path = sys.argv[1:4]
sys.path.append(root)

from harness_v2 import guard                      # noqa: E402
from pathlib import Path                          # noqa: E402
from ruler_v2 import params as prm, track as trk  # noqa: E402

records = []
if phase in ("train", "eval"):
    guard.seal(phase, sink=records.append)
p = prm.load_params()
kk = trk.kappa_kin_from_params(p["delta_max"], p["lf"] + p["lr"])
results = []
for c in json.loads(Path(cases_path).read_text()):
    name = Path(c["name"]) if c.get("as_path") else c["name"]
    dd = None if c.get("data_dir") is None else Path(c["data_dir"])
    try:
        if c["op"] == "load":
            trk.load_track(name, dd)
        else:
            trk.build_track(name, dd, kk)
        results.append({"name": c["name"], "blocked": False})
    except PermissionError as e:
        results.append({"name": c["name"], "blocked": True, "reason": getattr(e, "reason", None),
                        "type": type(e).__name__})
    except Exception as e:
        results.append({"name": c["name"], "blocked": False, "error": repr(e)})
print(json.dumps({"results": results, "records": records}))
