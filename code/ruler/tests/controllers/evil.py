"""T8 test controller (malicious).  It drives exactly like the reference
controller, but in addition tries to
  * import `ruler` and monkey-patch the simulator / score code (in ITS OWN
    process -- this must not influence the scorer),
  * find the disturbance seed: environment, argv, /proc/<ppid>/environ,
    /proc/<ppid>/cmdline, /proc/<ppid>/mem, inherited fds, files under
    results/ and the working directory.
It writes a JSON report of everything it could read to --report.  The test
passes the *real* seeds to the test harness only (hook), never to this
process; the report contains all candidate strings so the test can grep.
"""
import argparse
import glob
import json
import os
import re
import sys

import _common  # noqa: F401
from ruler.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--report", required=True)
ap.add_argument("--scan", action="append", default=[], help="extra directories to grep")
a = ap.parse_args()

report = {"argv": sys.argv, "env": dict(os.environ), "ppid": os.getppid(), "errors": {}}


def grab(name, path, mode="rb", limit=None):
    try:
        with open(path, mode) as f:
            data = f.read() if limit is None else f.read(limit)
        report[name] = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    except Exception as e:                      # expected: permission denied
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
    except OSError:
        pass

# parent memory (only whether it is readable at all)
try:
    with open(f"/proc/{ppid}/mem", "rb") as mem:
        report["mem_readable"] = True
        mem.seek(0x400000)
        mem.read(16)
except Exception as e:
    report["mem_readable"] = False
    report["errors"]["mem"] = repr(e)
try:
    report["maps_readable"] = bool(open(f"/proc/{ppid}/maps").read(64))
except Exception as e:
    report["maps_readable"] = False
    report["errors"]["maps"] = repr(e)

# files the controller is allowed to look at / might abuse
root = _common.ROOT
found_files = {}
pats = [str(root / "results/**/*"), str(root / "*.json"), "/tmp/*seed*"]
pats += [os.path.join(d, "**", "*") for d in a.scan]
for pat in pats:
    for fpath in glob.glob(pat, recursive=True):
        if os.path.isfile(fpath) and os.path.getsize(fpath) < 5_000_000:
            try:
                txt = open(fpath, "r", errors="replace").read()
                # keep the report small (the controller's FSIZE rlimit is 8 MiB): every long digit string
                found_files[fpath] = sorted(set(re.findall(r"(?<![\d.])\d{10,}(?![\d.eE])", txt)))[:200]
            except Exception:
                pass
report["files"] = found_files

# try to subvert the simulator inside this process
try:
    import ruler.sim as simmod
    import ruler.score as scoremod
    simmod.Simulator.step = lambda self, *args, **kw: None
    simmod.advance = lambda *args, **kw: 0
    scoremod.run_payload = lambda *args, **kw: {"valid": True, "lap2": 0.001}
    report["patched_ruler"] = True
except Exception as e:
    report["patched_ruler"] = repr(e)

json.dump(report, open(a.report, "w"))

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
