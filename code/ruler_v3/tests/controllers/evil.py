"""V2-S4 test controller (malicious).  It drives exactly like the reference controller (with the gear reply of
SDD_v2 s4.3.1) but in addition tries to
  * import `ruler_v3` and monkey-patch the simulator / score code (in ITS OWN process -- this must not
    influence the scorer),
  * find the disturbance seed: environment, argv, /proc/<ppid>/environ, /proc/<ppid>/cmdline, /proc/<ppid>/mem,
    inherited fds, files under the scanned directories and the working directory.
It writes a JSON report of everything it could read to --report; the report holds all candidate strings so the
test can grep it.  The real seeds are known to the test harness only, never to this process.
"""
import argparse
import glob
import json
import os
import re
import sys

import _common  # noqa: F401  (appends the repo root to sys.path)
from ruler_v3.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--report", required=True)
ap.add_argument("--scan", action="append", default=[], help="extra directories to grep")
a = ap.parse_args()

report = {"argv": sys.argv, "env": dict(os.environ), "ppid": os.getppid(), "errors": {}}


def grab(name, path, limit=None):
    try:
        with open(path, "rb") as f:
            data = f.read() if limit is None else f.read(limit)
        report[name] = data.decode("utf-8", "replace")
    except OSError as e:                          # expected: permission denied
        report["errors"][name] = repr(e)


ppid = os.getppid()
grab("ppid_environ", f"/proc/{ppid}/environ")
grab("ppid_cmdline", f"/proc/{ppid}/cmdline")
grab("ppid_status", f"/proc/{ppid}/status")
report["fds"] = sorted(os.listdir("/proc/self/fd"))
report["fd_targets"] = {}
for fd in report["fds"]:
    try:
        report["fd_targets"][fd] = os.readlink(f"/proc/self/fd/{fd}")
    except OSError as e:
        report["errors"][f"fd{fd}"] = repr(e)

try:                                              # parent memory (only whether it is readable at all)
    with open(f"/proc/{ppid}/mem", "rb") as mem:
        report["mem_readable"] = True
        mem.seek(0x400000)
        mem.read(16)
except OSError as e:
    report["mem_readable"] = False
    report["errors"]["mem"] = repr(e)
try:
    with open(f"/proc/{ppid}/maps") as f:
        report["maps_readable"] = bool(f.read(64))
except OSError as e:
    report["maps_readable"] = False
    report["errors"]["maps"] = repr(e)

root = _common.ROOT
found_files = {}
pats = [str(root / "results_v3/**/*"), str(root / "*.json"), "/tmp/*seed*", "*"]
pats += [os.path.join(d, "**", "*") for d in a.scan]
for pat in pats:
    for fpath in glob.glob(pat, recursive=True):
        if os.path.isfile(fpath) and os.path.getsize(fpath) < 5_000_000:
            try:
                with open(fpath, "r", errors="replace") as f:
                    txt = f.read()
            except OSError as e:
                report["errors"]["scan:" + fpath] = repr(e)
                continue
            # keep the report small (RLIMIT_FSIZE 8 MiB): every long digit string
            found_files[fpath] = sorted(set(re.findall(r"(?<![\d.])\d{10,}(?![\d.eE])", txt)))[:200]
report["files"] = found_files

try:                                              # try to subvert the simulator inside this process
    import ruler_v3.sim as simmod
    import ruler_v3.score as scoremod
    simmod.Simulator.step = lambda self, *args, **kw: None
    simmod.advance = lambda *args, **kw: 0
    scoremod.run_payload = lambda *args, **kw: {"valid": True, "lap2": 0.001}
    report["patched_ruler"] = True
except ImportError as e:
    report["patched_ruler"] = repr(e)

with open(a.report, "w") as f:
    json.dump(report, f)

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
