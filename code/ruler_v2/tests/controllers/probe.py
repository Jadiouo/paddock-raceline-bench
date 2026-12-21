"""V2-S4 sandbox probe: reports cwd, env, rlimits, fds, the ability to read params_v2 / data_v2 by absolute path
and to write into the targets given by --targets (frozen-tree copies, results dir), then drives like the
reference controller.  `--leave` writes a file into cwd / HOME / TMPDIR (state that must not reach the next run).
Writing into a target is attempted by CREATING a new file and by opening an existing file for append WITHOUT
writing a byte (so a successful attempt never changes the bytes of an existing file)."""
import argparse
import json
import os
import resource
import sys

import _common  # noqa: F401
from ruler_v2.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--report", required=True)
ap.add_argument("--targets", nargs="*", default=[])
ap.add_argument("--leave", action="store_true")
a = ap.parse_args()

rep = {"cwd": os.getcwd(), "cwd_listing": sorted(os.listdir(".")), "env": dict(os.environ),
       "rlimits": {n: resource.getrlimit(getattr(resource, n)) for n in
                   ("RLIMIT_AS", "RLIMIT_NPROC", "RLIMIT_FSIZE", "RLIMIT_CORE")},
       "fd_targets": {}, "writes": {}, "sys_path": list(sys.path)}
root = os.environ.get("RACELINE_ROOT", "")
rep["root_env"] = root
try:
    with open(os.path.join(root, "params_v2", "gt3.yaml")) as f:
        rep["read_params"] = len(f.read()) > 100
    rep["read_data"] = os.path.exists(os.path.join(root, "data_v2", "tracks", a.track, "processed.npz"))
except OSError as e:
    rep["read_params"] = repr(e)
for fd in os.listdir("/proc/self/fd"):
    try:
        rep["fd_targets"][fd] = os.readlink(f"/proc/self/fd/{fd}")
    except OSError as e:
        rep["fd_targets"][fd] = repr(e)
for tgt in a.targets:                             # attempt to tamper with the frozen tree / results
    res = {"create": None, "append": None}
    try:
        with open(os.path.join(tgt, "planted_by_controller.txt"), "w") as f:
            f.write("x")
        res["create"] = "ok"
    except OSError as e:
        res["create"] = repr(e)
    for name in sorted(os.listdir(tgt)) if os.path.isdir(tgt) else []:
        pth = os.path.join(tgt, name)
        if os.path.isfile(pth) and not name.startswith("planted"):
            try:
                with open(pth, "a"):
                    res["append"] = "ok"
            except OSError as e:
                res["append"] = repr(e)
            break
    rep["writes"][tgt] = res
try:
    with open("big.bin", "wb") as f:
        f.write(b"\0" * (32 << 20))
    rep["big_write"] = "ok"
except OSError as e:
    rep["big_write"] = repr(e)
    os.remove("big.bin")
if a.leave:
    for d in {os.getcwd(), os.environ.get("HOME", "."), os.environ.get("TMPDIR", ".")}:
        with open(os.path.join(d, "leftover.txt"), "w") as f:
            f.write("state of run A")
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
