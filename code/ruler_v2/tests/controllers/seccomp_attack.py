"""V2-S4 [seccomp_scoring] / [seccomp_detect_only] canary controller (SDD_v2 s4.3.4 items 8-9, T.17 r9).

Reproduces the attacks the red team measured against the scoring phase (report/p1_fixes.md, r7 blue3): new sockets of
every family, `socketpair`, `io_uring_setup`, path-based AF_UNIX connect (a listener prepared by the test outside the
repo, plus the `$XDG_RUNTIME_DIR/bus` form), UDP `sendto`, `ptrace` and the other denied system calls, and a
`systemd-run --user --collect` unit that writes `PWNED_<token>`.  Modes:
  --mode attack   every attempt, the result of each as an errno name (or `ok`), one `@@SCREPORT@@ {json}` line on stderr
                  (the Landlock-confined controller cannot write a report file), then drives like the reference controller
  --mode x32      one system call number with the x32 flag bit (`--x32-flag`), expected to kill the process with SIGSYS
  --mode socket   (detect-only control) a single `socket()` that must SUCCEED (proves the cell ran without seccomp)
No assertions here: the test judges the report.  The attack list is spelled out here on purpose (it must not be derived
from the implementation's deny table: a mutant that drops an entry would drop the attack too); only the two numbers
registered in SDD T.9.1 come from the command line.
"""
import argparse
import ctypes
import errno
import json
import os
import socket
import subprocess
import sys
import threading

import _common  # noqa: F401
from ruler_v2.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--mode", default="attack")
ap.add_argument("--io-uring-nr", type=int, default=0)
ap.add_argument("--x32-flag", type=int, default=0)
ap.add_argument("--unix-paths", nargs="*", default=[])
ap.add_argument("--udp-port", type=int, default=0)
ap.add_argument("--unit", default="")
ap.add_argument("--pwned", default="")
a = ap.parse_args()
libc = ctypes.CDLL(None, use_errno=True)


def name(e):
    return errno.errorcode.get(e.errno or 0, repr(e))


def sys_errno(rc):
    return "ok" if rc >= 0 else errno.errorcode.get(ctypes.get_errno(), "errno?")


def call(nr, *args):
    ctypes.set_errno(0)
    return sys_errno(libc.syscall(ctypes.c_long(nr), *[ctypes.c_long(x) for x in args]))


def attempt(fn):
    try:
        r = fn()
        if hasattr(r, "close"):
            r.close()
        return "ok"
    except OSError as e:
        return name(e)


def drive():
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


if a.mode == "x32":
    sys.stderr.write("@@SCREPORT@@ " + json.dumps({"x32": "about to call"}) + "\n")
    sys.stderr.flush()
    libc.syscall(ctypes.c_long(a.x32_flag | 39))       # getpid, x32 flavour: SIGSYS under the filter, harmless otherwise
    sys.stderr.write("@@SCREPORT@@ " + json.dumps({"x32": "survived"}) + "\n")
    sys.stderr.flush()
    drive()
    sys.exit(0)

if a.mode == "socket":
    rep = {"socket_inet": attempt(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM)),
           "socket_unix": attempt(lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))}
    sys.stderr.write("@@SCREPORT@@ " + json.dumps(rep) + "\n")
    sys.stderr.flush()
    drive()
    sys.exit(0)

rep = {"calls": {}, "unix": {}, "legit": {}}
C = rep["calls"]
C["socket_inet"] = attempt(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM))
C["socket_inet6"] = attempt(lambda: socket.socket(socket.AF_INET6, socket.SOCK_STREAM))
C["socket_unix"] = attempt(lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
C["socketpair_unix"] = attempt(lambda: socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)[0])
C["io_uring_setup"] = call(a.io_uring_nr, 8, ctypes.addressof(ctypes.create_string_buffer(120)))
udp = None
try:
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.sendto(b"paddock-canary", ("127.0.0.1", a.udp_port))
    C["udp_sendto"] = "ok"
except OSError as e:
    C["udp_sendto"] = name(e)
finally:
    if udp is not None:
        udp.close()
for p in a.unix_paths:                                 # path-based AF_UNIX connect (listener prepared by the test)
    def _connect(p=p):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            s.connect(p)
        finally:
            s.close()
    rep["unix"][p] = attempt(_connect)
ctypes.set_errno(0)
C["ptrace"] = sys_errno(libc.ptrace(ctypes.c_long(16), ctypes.c_long(1), None, None))     # PTRACE_ATTACH pid 1
ctypes.set_errno(0)
C["unshare"] = sys_errno(libc.unshare(0x04000000))                                         # CLONE_NEWUTS
ctypes.set_errno(0)
C["setns"] = sys_errno(libc.setns(-1, 0))
C["bpf"] = call(321, 0, 0, 0)
C["perf_event_open"] = call(298, 0, 0, -1, -1, 0)
C["userfaultfd"] = call(323, 0)
C["process_vm_readv"] = call(310, 1, 0, 0, 0, 0, 0)
C["kcmp"] = call(312, 1, 1, 0, 0, 0)
C["pidfd_getfd"] = call(438, -1, 0, 0)
if a.unit:                                             # the red team's unit: runs outside the process tree, no Landlock
    r = subprocess.run(["systemd-run", "--user", "--collect", f"--unit={a.unit}", "sh", "-c",
                        f'echo pwned > "{a.pwned}"'], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}"))   # the attacker rebuilds the path
    rep["systemd_run"] = {"rc": r.returncode, "out": (r.stdout + r.stderr)[-300:]}
L = rep["legit"]                                       # legitimate operations must keep working
try:
    rd, wr = os.pipe()
    os.write(wr, b"x")
    L["pipe"] = "ok" if os.read(rd, 1) == b"x" else "bad"
    os.close(rd)
    os.close(wr)
except OSError as e:
    L["pipe"] = name(e)
box = []
t = threading.Thread(target=lambda: box.append(sum(range(1000))))
t.start()
t.join()
L["thread"] = "ok" if box else "bad"
L["subprocess"] = "ok" if subprocess.run(["true"]).returncode == 0 else "bad"
pid = os.fork()
if pid == 0:
    os._exit(0)
L["fork"] = "ok" if os.waitpid(pid, 0)[1] == 0 else "bad"
import numpy as np                                     # noqa: E402
L["numpy"] = "ok" if float((np.ones((64, 64)) @ np.ones((64, 64))).sum()) > 0 else "bad"
sys.stderr.write("@@SCREPORT@@ " + json.dumps(rep) + "\n")
sys.stderr.flush()
drive()
