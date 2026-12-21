"""V2-R1 [tree_reap] test double: runs `harness_v2.train_audited.main` of the repo copy `argv[1]` with `os.kill` /
`os.killpg` replaced so that SIGKILL sent to ONE pid (the one in file `argv[4]`, written by the canary's daemon) has no
effect: `kill_tree` cannot get rid of it and must report it as a survivor.  argv: copy method results pidfile.
No assertions here."""
import os
import signal
import sys
from pathlib import Path

copy, method, results, pidfile = sys.argv[1:5]
sys.path.append(copy)
from harness_v2 import train_audited as ta  # noqa: E402

_kill, _killpg = os.kill, os.killpg


def immune():
    try:
        return int(Path(pidfile).read_text())
    except (OSError, ValueError):
        immune_pid = None
        return immune_pid


def fake_kill(pid, sig):
    if sig == signal.SIGKILL and pid == immune():
        return None                                   # the test double: this pid ignores SIGKILL
    return _kill(pid, sig)


def fake_killpg(pg, sig):
    return None                                       # the group kill is skipped; the /proc walk kills one by one


os.kill, os.killpg = fake_kill, fake_killpg
rc = ta.main(["--method", method, "--mode", "generalist", "--results-dir", results])
os.kill, os.killpg = _kill, _killpg
sys.exit(rc)
