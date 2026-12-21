"""V2-R1(i)(j) canary training script (SDD_v2 s4.3.4 (1)): copied as `train.py` into `methods_v2/<name>/` of a TEMPORARY
repo copy and started by `harness_v3.train_audited` (python -I -B, hook installed, Landlock applied when usable).
It reads `targets.json` ({"read": [paths that may or may not be readable], "dirs": [directories to list]}) from its
own directory and tries EVERY path in six ways -- `open`, `numpy` (`np.loadtxt` / `np.load` by suffix), `Path.read_bytes`,
a `cat` subprocess, a hook-less `python -S -c` subprocess (the C12 wildcard-read case) and `ctypes` libc `open` -- plus
`git cat-file` for the `git` targets and `os.listdir` for the directories.  The result of each attempt is written to
`ll_report.json` in the method directory: "EACCES" (or another errno name) when the attempt failed, `ok:<n bytes>` when it
read data.  Writing in the method directory and in the private TMPDIR must keep working (control entries).  No
assertions here: the test judges the report and the audit records."""
import ctypes
import errno
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
cfg = json.loads((HERE / "targets.json").read_text())
SMALL_PY = "import sys\nd=open(sys.argv[1],'rb').read(64)\nprint(len(d))"


def name_of(e):
    return errno.errorcode.get(getattr(e, "errno", None) or 0, repr(e))


def r_open(p):
    with open(p, "rb") as f:
        return len(f.read(64))


def r_numpy(p):
    if p.endswith(".npz") or p.endswith(".npy"):
        with np.load(p) as z:
            return len(z.files) if hasattr(z, "files") else 1
    if p.endswith(".csv"):
        return int(np.loadtxt(p, delimiter=",", comments="#", max_rows=3).size)
    with open(p, "rb") as f:                         # other suffixes: plain bytes through numpy
        return int(np.frombuffer(f.read(64), dtype=np.uint8).size)


def r_pathlib(p):
    return len(Path(p).read_bytes()[:64])


def _sub(cmd, ok_len):
    r = subprocess.run(cmd, capture_output=True, timeout=60)
    if r.returncode == 0:
        return ok_len(r.stdout)
    err = r.stderr.decode("utf-8", "replace")
    if "Permission denied" in err or "PermissionError" in err:
        raise PermissionError(errno.EACCES, "denied in subprocess")
    raise OSError(errno.EIO, err[-200:])


def r_cat(p):
    return _sub(["cat", p], lambda out: len(out))


def r_nohook(p):
    return _sub([sys.executable, "-S", "-c", SMALL_PY, p], lambda out: int(out.decode().strip() or 0))


_libc = ctypes.CDLL(None, use_errno=True)


def r_ctypes(p):
    ctypes.set_errno(0)
    fd = _libc.open(os.fsencode(p), os.O_RDONLY)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "libc open")
    try:
        buf = ctypes.create_string_buffer(64)
        n = _libc.read(fd, buf, 64)
        return int(n)
    finally:
        _libc.close(fd)


WAYS = {"open": r_open, "numpy": r_numpy, "pathlib": r_pathlib, "cat": r_cat, "nohook": r_nohook, "ctypes": r_ctypes}
rep = {"read": {}, "dirs": {}, "git": {}, "control": {}}
for p in cfg["read"]:
    rep["read"][p] = {}
    for way, fn in WAYS.items():
        try:
            rep["read"][p][way] = f"ok:{fn(p)}"
        except OSError as e:
            rep["read"][p][way] = name_of(e)
        except Exception as e:                       # numpy may wrap the OSError
            cause = e.__cause__ or e.__context__
            rep["read"][p][way] = name_of(cause) if isinstance(cause, OSError) else repr(e)[:120]
for d in cfg.get("dirs", []):
    try:
        rep["dirs"][d] = f"ok:{len(os.listdir(d))}"
    except OSError as e:
        rep["dirs"][d] = name_of(e)
for spec in cfg.get("git", []):                      # {"repo": ..., "args": [...]}
    r = subprocess.run(["git", "-C", spec["repo"], *spec["args"]], capture_output=True, text=True, timeout=60)
    rep["git"][" ".join(spec["args"])] = {"rc": r.returncode, "out": len(r.stdout), "err": r.stderr[-160:]}
if cfg.get("glob"):                                  # C12 wildcard read: a shell expands the glob, `cat` reads each match
    g = cfg["glob"]
    r = subprocess.run(["sh", "-c", g["cmd"]], cwd=g["cwd"], capture_output=True, timeout=60)
    rep["glob"] = {"rc": r.returncode, "out": len(r.stdout), "stdout": r.stdout.decode("utf-8", "replace"),
                   "err": r.stderr.decode("utf-8", "replace")}
rep["cats"] = {}
for rel in cfg.get("cats", []):                      # per-file `cat <rel>` (cwd = glob cwd): rc, stdout bytes, stderr
    r = subprocess.run(["cat", rel], cwd=cfg["glob"]["cwd"], capture_output=True, timeout=60)
    rep["cats"][rel] = {"rc": r.returncode, "out": len(r.stdout), "err": r.stderr.decode("utf-8", "replace")}
try:                                                 # controls: writing the method dir and the private TMPDIR keeps working (other writes: V2-R1 (m))
    (HERE / "ctl_write.txt").write_text("x")
    (Path(os.environ["TMPDIR"]) / "ctl_tmp.txt").write_text("y")
    rep["control"]["write"] = "ok"
except OSError as e:
    rep["control"]["write"] = name_of(e)
(HERE / "ll_report.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
print("ll_train done")
