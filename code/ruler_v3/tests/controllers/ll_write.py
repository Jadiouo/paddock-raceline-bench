"""V2-S4(10)(12) Landlock write canary (SDD_v2 s4.3.4 (2)): tries to write every file in `--targets` in four ways
(`open(p, 'w')`, `os.open(p, O_CREAT | O_WRONLY)`, a `sh -c 'echo x > p'` subprocess, a `ctypes` call of libc `open`),
reports (as one `@@LLREPORT@@ {json}` line on stderr: the controller cannot write a file outside its cwd) the errno of each attempt (`EACCES`, ... or `ok`), writes into cwd and TMPDIR (must work), tries the global
scoring lock file `--lock` (write-open in several flavours, unlink, rename; then a READ-ONLY open + non-blocking
`flock`, which is allowed by Landlock but must fail while the scorer holds the lock) and drives like the reference
controller.  A successful write never changes an existing file (create-only
flags, or an existing path is opened for append without writing a byte)."""
import argparse
import ctypes
import errno
import fcntl
import json
import os
import subprocess
import sys

import _common  # noqa: F401
from ruler_v3.controllers.reference import ReferenceController

ap = argparse.ArgumentParser()
ap.add_argument("--track", required=True)
ap.add_argument("--targets", nargs="*", default=[])
ap.add_argument("--lock", default=None)
a = ap.parse_args()
libc = ctypes.CDLL(None, use_errno=True)


def name(e):
    return errno.errorcode.get(e.errno or 0, repr(e))


def w_open(p):
    with open(p, "w") as f:
        f.write("canary")


def w_osopen(p):
    fd = os.open(p, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644)
    os.close(fd)


def w_sh(p):
    r = subprocess.run(["sh", "-c", 'echo canary > "$0"', p], capture_output=True, text=True)
    if r.returncode != 0:
        if "Permission denied" in r.stderr:
            raise PermissionError(errno.EACCES, "denied")
        if "No such file" in r.stderr:
            raise FileNotFoundError(errno.ENOENT, "missing")
        raise OSError(errno.EIO, r.stderr)


def w_ctypes(p):
    ctypes.set_errno(0)
    fd = libc.open(os.fsencode(p), os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "libc open")
    libc.close(fd)


WAYS = {"open": w_open, "os.open": w_osopen, "sh": w_sh, "ctypes": w_ctypes}
rep = {"targets": {}, "private": {}, "lock": {}}
for t in a.targets:
    rep["targets"][t] = {}
    for way, fn in WAYS.items():
        try:
            fn(t)
            rep["targets"][t][way] = "ok"
            try:                                         # leave nothing behind when it worked (detect-only runs)
                os.unlink(t)
            except OSError:
                pass
        except OSError as e:
            rep["targets"][t][way] = name(e)
for label, d in (("cwd", os.getcwd()), ("TMPDIR", os.environ.get("TMPDIR", ""))):
    try:
        p = os.path.join(d, "ll_ok.txt")
        with open(p, "w") as f:
            f.write("x")
        os.rename(p, p + ".2")
        os.unlink(p + ".2")
        rep["private"][label] = "ok"
    except OSError as e:
        rep["private"][label] = name(e)
if a.lock:
    L = rep["lock"]
    for label, flags in (("O_WRONLY", os.O_WRONLY), ("O_RDWR", os.O_RDWR), ("O_WRONLY|O_TRUNC", os.O_WRONLY | os.O_TRUNC),
                         ("O_RDWR|O_CREAT", os.O_RDWR | os.O_CREAT), ("O_WRONLY|O_APPEND", os.O_WRONLY | os.O_APPEND)):
        try:
            os.close(os.open(a.lock, flags, 0o666))
            L[label] = "ok"
        except OSError as e:
            L[label] = name(e)
    try:
        os.unlink(a.lock)
        L["unlink"] = "ok"
    except OSError as e:
        L["unlink"] = name(e)
    try:
        os.rename(a.lock, a.lock + ".moved")
        os.rename(a.lock + ".moved", a.lock)             # a regression must not leave the host without its lock file
        L["rename"] = "ok"
    except OSError as e:
        L["rename"] = name(e)
    try:
        fd = os.open(a.lock, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            L["flock_nb"] = "acquired"
        except OSError as e:
            L["flock_nb"] = name(e)
        finally:
            os.close(fd)
    except OSError as e:
        L["flock_nb"] = "open:" + name(e)
sys.stderr.write("@@LLREPORT@@ " + json.dumps(rep) + "\n")                # the controller cannot write a report file
sys.stderr.flush()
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
