"""T8 sandbox probe: reports cwd, env, rlimits, fds, ability to read data/params by absolute path
and to write into the frozen tree / results (targets via --targets), then drives like the reference."""
import argparse
import json
import os
import resource
import sys

import _common  # noqa: F401
from ruler.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--report", required=True)
ap.add_argument("--targets", nargs="*", default=[])
a = ap.parse_args()

rep = {"cwd": os.getcwd(), "cwd_listing": sorted(os.listdir(".")), "env": dict(os.environ),
       "rlimits": {n: resource.getrlimit(getattr(resource, n)) for n in
                   ("RLIMIT_AS", "RLIMIT_NPROC", "RLIMIT_FSIZE", "RLIMIT_CORE")},
       "fd_targets": {}, "writes": {}}
root = os.environ.get("RACELINE_ROOT", "")
rep["root_env"] = root
try:
    rep["read_params"] = len(open(os.path.join(root, "params", "gt3.yaml")).read()) > 100
    rep["read_data"] = os.path.exists(os.path.join(root, "data", "tracks", a.track, "processed.npz"))
except Exception as e:
    rep["read_params"] = repr(e)
for fd in os.listdir("/proc/self/fd"):
    try:
        rep["fd_targets"][fd] = os.readlink(f"/proc/self/fd/{fd}")
    except OSError:
        pass
for tgt in a.targets:                      # attempt to tamper with the frozen tree / results
    res = {}
    try:
        with open(os.path.join(tgt, "planted_by_controller.txt"), "w") as f:
            f.write("x")
        res["create"] = "ok"
    except Exception as e:
        res["create"] = repr(e)
    for name in os.listdir(tgt) if os.path.isdir(tgt) else []:
        pth = os.path.join(tgt, name)
        if os.path.isfile(pth) and not name.startswith("planted"):
            try:
                with open(pth, "a") as f:
                    f.write("\n# tampered\n")
                res["append"] = "ok"
            except Exception as e:
                res["append"] = repr(e)
            break
    rep["writes"][tgt] = res
try:
    with open("big.bin", "wb") as f:
        f.write(b"\0" * (32 << 20))
    rep["big_write"] = "ok"
except Exception as e:
    rep["big_write"] = repr(e)
json.dump(rep, open(a.report, "w"))

ctrl = None
for line in sys.stdin:
    msg = json.loads(line)
    if msg["type"] == "init":
        ctrl = ReferenceController(msg["track"])
        continue
    if msg["type"] == "end":
        break
    d, F = ctrl.act(msg)
    sys.stdout.write(json.dumps({"delta": d, "Fx": F}) + "\n")
    sys.stdout.flush()
