"""Closed-loop protocol with the controller subprocess (SDD §4.3).

The controller is `<python> -s -B policy.py --track <t>` (no user site; no -I, policies may import
sibling modules; it is started through the trusted `-I -B` rlimit launcher); JSON lines over stdin/stdout.
    ruler -> ctrl : {"type":"init","track":...,"dt":0.02}
    ruler -> ctrl : {"type":"obs","t":...,"X":...,...}   (every 20 ms)
    ctrl  -> ruler: {"delta":...,"Fx":...}               (exactly one line per obs)
    ruler -> ctrl : {"type":"end"}

STRICT REQUEST/RESPONSE RULE (unsolicited output): the controller may write nothing
except exactly one reply line after each obs.  The scorer (a) rejects a reply that is
followed by any further byte already received, and (b) before sending every obs (and
the end message) polls the pipe without waiting: any pending byte is a violation
(malformed_output).  A second line written together with a reply is always caught by (a);
one written later is caught by (b) at the next step at the latest.

Isolation / sandbox (SDD §7 A2/A10, see ruler/README.md):
  * separate process in its own session; only stdin/stdout pipes + a stderr log file
    (close_fds=True); cwd = a fresh empty private temp dir (also HOME and TMPDIR);
    minimal scrubbed environment (no PYTHONPATH, no inherited variables); RACELINE_ROOT
    (not secret) tells the policy where data/ and params/ are;
  * rlimits (via ruler/sandbox_launch.py): address space 4 GiB, NPROC = current user
    tasks + 64, FSIZE 8 MiB (also caps the stderr log), no core files;
  * if `bwrap` works on the host the controller runs under it (repo read-only, private
    /tmp, --unshare-pid, --die-with-parent); otherwise (this host: user namespaces are
    denied) there is no filesystem isolation and ruler.score detects any tampering of the
    frozen tree by re-hashing it after the runs (ruler/integrity.py);
  * after every run the whole process tree is killed (killpg + /proc walk for the session,
    ppid chain and subreaper-adopted orphans);
  * the disturbance seed exists only in the scorer's memory; the scorer sets
    PR_SET_DUMPABLE=0 so /proc/<ppid>/{environ,mem,maps} are unreadable (a failure to do
    so is returned in `warnings` and stored in the result JSON).
Time limits: STEP_TIMEOUT_S per response (also per write), the first response gets
STARTUP_GRACE_S extra (interpreter + numpy import), TOTAL_TIMEOUT_S wall clock enforced
both in the loop and by a watchdog thread that kills the process tree.
"""
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import ROOT
from . import sim as simmod

STEP_TIMEOUT_S = 1.0
STARTUP_GRACE_S = 20.0
TOTAL_TIMEOUT_S = 1800.0
MAX_LINE = 1 << 20
RLIMIT_AS_BYTES = 4 << 30
RLIMIT_FSIZE_BYTES = 8 << 20
NPROC_HEADROOM = 64
LAUNCHER = Path(__file__).resolve().parent / "sandbox_launch.py"


# ------------------------------------------------------------------ hardening / process tree
def harden_process():
    """PR_SET_DUMPABLE=0 (hide /proc/<pid>/environ|mem|maps from same-uid children) and
    PR_SET_CHILD_SUBREAPER=1 (orphaned descendants reparent to us so they can be killed).
    Returns a list of warning strings (empty when everything worked)."""
    warns = []
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(4, 0, 0, 0, 0) != 0:
            warns.append(f"PR_SET_DUMPABLE failed errno={ctypes.get_errno()}")
        if libc.prctl(36, 1, 0, 0, 0) != 0:
            warns.append(f"PR_SET_CHILD_SUBREAPER failed errno={ctypes.get_errno()}")
    except Exception as e:
        warns.append(f"harden_process failed: {e!r}")
    for w in warns:
        sys.stderr.write(f"WARNING ruler.loop: {w}\n")
    return warns


def _stat(pid):
    """(ppid, sid, starttime) from /proc/<pid>/stat or None."""
    try:
        s = open(f"/proc/{pid}/stat").read()
        rest = s[s.rindex(")") + 2:].split()
        return int(rest[1]), int(rest[3]), int(rest[19])
    except Exception:
        return None


def _all_pids():
    return [int(d) for d in os.listdir("/proc") if d.isdigit()]


def tree_pids(root_pid, root_start=None):
    """pids belonging to the controller tree: session == root_pid, ppid-chain from root_pid,
    or orphans adopted by us (we are a subreaper) that started after the controller."""
    me = os.getpid()
    info = {}
    for p in _all_pids():
        st = _stat(p)
        if st:
            info[p] = st
    out = set()
    for p, (ppid, sid, start) in info.items():
        if p in (me, root_pid):
            continue
        if sid == root_pid:
            out.add(p)
        elif ppid == me and root_start is not None and start >= root_start:
            out.add(p)
    changed = True
    while changed:                      # descendants of anything already in the set / of root
        changed = False
        for p, (ppid, sid, start) in info.items():
            if p not in out and p != me and (ppid in out or ppid == root_pid):
                out.add(p)
                changed = True
    return out


def kill_tree(root_pid, root_start=None):
    try:
        os.killpg(root_pid, signal.SIGKILL)
    except Exception:
        pass
    for _ in range(5):
        pids = tree_pids(root_pid, root_start)
        if not pids:
            break
        for p in pids:
            try:
                os.kill(p, signal.SIGKILL)
            except Exception:
                pass
        time.sleep(0.01)
    for p in list(tree_pids(root_pid, root_start)) + [root_pid]:
        try:
            os.waitpid(p, os.WNOHANG)            # reap only our own children
        except Exception:
            pass


def user_task_count():
    uid = os.getuid()
    n = 0
    for p in _all_pids():
        try:
            if os.stat(f"/proc/{p}").st_uid == uid:
                n += len(os.listdir(f"/proc/{p}/task"))
        except Exception:
            pass
    return n


_BWRAP = None


def bwrap_usable():
    global _BWRAP
    if _BWRAP is None:
        exe = shutil.which("bwrap")
        _BWRAP = False
        if exe:
            try:
                r = subprocess.run([exe, "--ro-bind", "/", "/", "--unshare-pid", "--die-with-parent",
                                    "true"], capture_output=True, timeout=10)
                _BWRAP = r.returncode == 0
            except Exception:
                _BWRAP = False
    return _BWRAP


def clean_env(sandbox_dir):
    return {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": str(sandbox_dir),
        "TMPDIR": str(sandbox_dir),
        "LANG": "C.UTF-8",
        "PYTHONHASHSEED": "0",
        "PYTHONUNBUFFERED": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "NUMBA_CACHE_DIR": str(Path(sandbox_dir) / "numba"),   # never shared with the scorer
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMBA_NUM_THREADS": "1",
        "RACELINE_ROOT": str(ROOT),
    }


class SendTimeout(Exception):
    pass


class ControllerProc:
    def __init__(self, cmd, stderr_path, sandbox_dir):
        self.sandbox_dir = Path(sandbox_dir)
        self.stderr_f = open(stderr_path, "ab")
        lim = [sys.executable, "-I", "-B", str(LAUNCHER), str(RLIMIT_AS_BYTES),
               str(user_task_count() + NPROC_HEADROOM), str(RLIMIT_FSIZE_BYTES), "--"] + list(cmd)
        self.bwrap = bwrap_usable()
        if self.bwrap:
            lim = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
                   "--tmpfs", "/tmp", "--tmpfs", str(ROOT / "results"),
                   "--bind", str(self.sandbox_dir), str(self.sandbox_dir),
                   "--unshare-pid", "--die-with-parent", "--chdir", str(self.sandbox_dir), "--"] + lim
        self.proc = subprocess.Popen(
            lim, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr_f, bufsize=0,
            env=clean_env(self.sandbox_dir), cwd=str(self.sandbox_dir), close_fds=True,
            start_new_session=True)
        st = _stat(self.proc.pid)
        self.start = st[2] if st else None
        self.in_fd = self.proc.stdin.fileno()
        self.fd = self.proc.stdout.fileno()
        os.set_blocking(self.in_fd, False)
        os.set_blocking(self.fd, False)
        self.buf = b""

    def kill(self):
        kill_tree(self.proc.pid, self.start)

    def send(self, obj, timeout):
        data = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
        deadline = time.monotonic() + timeout
        off = 0
        while off < len(data):
            try:
                off += os.write(self.in_fd, data[off:])
            except BlockingIOError:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    raise SendTimeout()
                select.select([], [self.in_fd], [], rem)

    def pending_unsolicited(self):
        """True if the controller has written anything not consumed as a reply."""
        if self.buf:
            return True
        r, _, _ = select.select([self.fd], [], [], 0)
        if r:
            try:
                chunk = os.read(self.fd, 65536)
            except BlockingIOError:
                return False
            if chunk:
                self.buf += chunk
                return True
        return False

    def readline(self, timeout):
        """('line', bytes) | ('timeout', None) | ('eof', None) | ('toolong', None)."""
        deadline = time.monotonic() + timeout
        while True:
            nl = self.buf.find(b"\n")
            if nl >= 0:
                line, self.buf = self.buf[:nl], self.buf[nl + 1:]
                return "line", line
            if len(self.buf) > MAX_LINE:
                return "toolong", None
            rem = deadline - time.monotonic()
            if rem <= 0:
                return "timeout", None
            r, _, _ = select.select([self.fd], [], [], rem)
            if not r:
                return "timeout", None
            try:
                chunk = os.read(self.fd, 65536)
            except BlockingIOError:
                continue
            if not chunk:
                return "eof", None
            self.buf += chunk

    def close(self):
        """Never blocks: best-effort end message, then kill the whole tree."""
        try:
            self.send({"type": "end"}, 0.05)
        except Exception:
            pass
        for f in (self.proc.stdin, self.proc.stdout):
            try:
                f.close()
            except Exception:
                pass
        t0 = time.monotonic()
        while self.proc.poll() is None and time.monotonic() - t0 < 0.3:
            time.sleep(0.005)
        self.kill()
        try:
            self.proc.wait(timeout=2.0)
        except Exception:
            pass
        self.stderr_f.close()


def parse_response(line):
    """Return ((delta, Fx), None) or (None, reason).  Rejects non-objects, missing keys,
    bool / str / null, non-finite and un-representable (huge int) numbers."""
    try:
        msg = json.loads(line.decode("utf-8"))
    except Exception:
        return None, "malformed_output"
    if not isinstance(msg, dict) or "delta" not in msg or "Fx" not in msg:
        return None, "malformed_output"
    out = []
    for key in ("delta", "Fx"):
        v = msg[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None, "malformed_output"
        try:
            f = float(v)
        except (OverflowError, ValueError):
            return None, "malformed_output"
        if not math.isfinite(f):
            return None, "malformed_output"
        out.append(f)
    return (out[0], out[1]), None


def run_closed_loop(cmd, track, params=None, disturb=None, stderr_path=os.devnull, record=False,
                    step_timeout=STEP_TIMEOUT_S, total_timeout=TOTAL_TIMEOUT_S,
                    startup_grace=STARTUP_GRACE_S, sim_factory=None):
    """Run one simulation with the controller subprocess `cmd` (argv list, must start with the
    python executable).  Returns the Simulator.result() dict plus 'wall_s' and 'warnings'.
    `sim_factory` is a test hook."""
    warnings = harden_process()
    simmod.warmup(track, params)                       # compile before any controller exists
    sim = (sim_factory or simmod.Simulator)(track, params, disturb, record=True if record else False)
    t_start = time.monotonic()
    sandbox = tempfile.mkdtemp(prefix="rl-sbx-")
    ctl = ControllerProc(cmd, stderr_path, sandbox)
    watchdog_fired = []

    def _wd():
        watchdog_fired.append(True)
        ctl.kill()

    wd = threading.Timer(total_timeout + 1.0, _wd)
    wd.daemon = True
    wd.start()
    try:
        try:
            ctl.send({"type": "init", "track": track.name, "dt": simmod.DT}, step_timeout + startup_grace)
        except Exception:
            sim.invalidate("controller_exited")
        first = True
        while not sim.finished:
            if watchdog_fired or time.monotonic() - t_start > total_timeout:
                sim.invalidate("timeout_total")
                break
            if ctl.pending_unsolicited():
                sim.invalidate("malformed_output")
                break
            try:
                ctl.send(sim.obs(), step_timeout + (startup_grace if first else 0.0))
            except SendTimeout:
                sim.invalidate("timeout_step")
                break
            except Exception:
                sim.invalidate("controller_exited")
                break
            kind, line = ctl.readline(step_timeout + (startup_grace if first else 0.0))
            first = False
            if watchdog_fired:
                sim.invalidate("timeout_total")
                break
            if kind == "timeout":
                sim.invalidate("timeout_step")
                break
            if kind == "eof":
                sim.invalidate("controller_exited")
                break
            if kind == "toolong":
                sim.invalidate("malformed_output")
                break
            cmd_or_none, bad = parse_response(line)
            if bad:
                sim.invalidate(bad)
                break
            if ctl.buf:                                # strict request/response
                sim.invalidate("malformed_output")
                break
            sim.step(*cmd_or_none)
    finally:
        wd.cancel()
        ctl.close()
        shutil.rmtree(sandbox, ignore_errors=True)
    res = sim.result()
    res["wall_s"] = time.monotonic() - t_start
    res["warnings"] = warnings
    res["bwrap"] = ctl.bwrap
    return res
