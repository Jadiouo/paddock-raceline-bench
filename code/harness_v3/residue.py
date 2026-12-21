"""Residual method processes (r7 blue2, MED-2; SDD_v2 s6.2 / s7.2 B1, B3 intent: training state must not reach a scoring).

A training that left a process behind (daemon after a double fork + setsid) could relay data from the scoring phase to
a later training.  `train_audited` now kills the whole training tree when it ends (subreaper + killpg + /proc walk), and
a scoring refuses to start while any process of the SAME uid still looks like a method process that no running
audit owns:
  * its command line has an argument inside a `methods_v2` directory (a method's script, a controller `policy.py`), or
    names `harness_v3.train_audited`, or its working directory is inside a `methods_v2` directory;
  * and no ancestor of it is a live `train_audited` audit parent (a training that is running right now is legitimate;
    its tree is killed by its own parent when it ends).
Heuristic and same-uid only: a process that renames itself, changes its cwd and rewrites argv is not seen (s7.3).
The caller holds the global scoring lock, so no other scoring's controller exists at this moment.
"""
import os
from pathlib import Path


def _cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return None


def _stat(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            s = f.read()
        rest = s[s.rindex(")") + 2:].split()
        return rest[0], int(rest[1])
    except Exception:
        return None


SHELLS = {"bash", "sh", "dash", "zsh", "fish", "ksh", "tmux", "screen", "sudo", "env", "timeout", "nohup", "script"}


def _is_train_audited(cmd):
    """exact argument tokens only (`entry.py harness_v3.train_audited ...`, `-m harness_v3.train_audited`, or the file):
    a shell whose command STRING mentions the name is not a training process."""
    return any(a == "harness_v3.train_audited" or a.endswith("harness_v3/train_audited.py") for a in cmd)


def _is_audit_parent(cmd):
    return _is_train_audited(cmd) and "--_child" not in cmd


def _inside(path, dirs):
    p = os.path.realpath(path) if path.startswith("/") else path
    return any(p == d or p.startswith(d + os.sep) for d in dirs) or "/methods_v2/" in p or p.endswith("/methods_v2")


def find(methods_dirs=()):
    """[(pid, reason, cmdline)] of residual method processes of this uid (see the module docstring)."""
    uid, me = os.getuid(), os.getpid()
    dirs = [os.path.realpath(str(d)) for d in methods_dirs]
    info = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        pid = int(d)
        try:
            if os.stat(f"/proc/{pid}").st_uid != uid:
                continue
        except OSError:
            continue
        st, cmd = _stat(pid), _cmdline(pid)
        if st is None or cmd is None:
            continue
        info[pid] = (st[0], st[1], cmd)
    mine = set()
    p = me
    while p in info and p not in mine:
        mine.add(p)
        p = info[p][1]
    out = []
    for pid, (state, ppid, cmd) in info.items():
        if pid in mine or state in ("Z", "X") or not cmd:
            continue
        reason = None
        if os.path.basename(cmd[0]) in SHELLS:
            continue
        if _is_train_audited(cmd):
            reason = "train_audited"
        elif any(_inside(a, dirs) for a in cmd if "/" in a and not any(c.isspace() for c in a)):
            reason = "cmdline_in_methods_dir"
        else:
            try:
                if _inside(os.readlink(f"/proc/{pid}/cwd"), dirs):
                    reason = "cwd_in_methods_dir"
            except OSError:
                pass
        if reason is None:
            continue
        a, owned, seen = pid, False, set()           # a live audit parent in the ancestry owns the process
        while a in info and a not in seen:
            seen.add(a)
            if _is_audit_parent(info[a][2]):
                owned = True
                break
            a = info[a][1]
        if not owned:
            out.append((pid, reason, " ".join(cmd)[:200]))
    return sorted(out)
