"""Tiny launcher run as `python -I -B sandbox_launch.py AS NPROC FSIZE [--generalist] [--landlock] -- cmd...` (SDD_v2 s4.3.3):
applies resource limits to itself (and, with --landlock, the s4.3.4 write restriction: only the private cwd / TMPDIR
and /dev/null stay writable; v2.1 (items 6, 7) adds a READ ban on the repo's .git, results_v3, report, data, the v1
archive, the data of the other TEST tracks and the scorer's paddock-logs-* -- directories stay listable; failure to
apply either exits 98 without running the controller), then exec()s the controller command.  (Used instead of
preexec_fn, which is unsafe in threaded parents.)

--generalist (T.7.1 zero-shot rule, V2-R5(b), V2-R10(g)): the controller is NOT exec'd directly; the launcher
execs `<python> -s -B -c BOOT <policy> <args...>` and BOOT, inside the controller interpreter,
  (1) removes the repo root, ruler_v3/ and harness_v3/ (and anything below them) from sys.path,
  (2) puts a blocking finder first on sys.meta_path so `import ruler_v3` / `import harness_v3` raise ImportError
      even if the policy re-appends the repo root to sys.path itself,
  (3) installs an audit hook that RECORDS (never judges) every file the controller opens read-only or imports,
      as `@@AUDIT@@ {"p": <realpath>}` lines on stderr (stderr is the parent-owned log file; only fds 0,1,2 are
      open in the controller, V2-S4(4)), de-duplicated; the parent folds the files outside the hash scope into
      the method hash `method_files_sha256` (V2-R10(g)).
  (4) runs the policy with runpy.run_path(run_name="__main__").
It is a speed bump, not a proof: the controller can copy code (T.7.1); the blocking finder and the hook can be
removed by the controller itself (residual risks 3 and 8).
"""
import os
import resource
import sys

LANDLOCK_EXIT = 98          # --landlock requested but the restriction could not be applied: the controller is NOT started


def _load_by_path(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def scoring_forbidden_reads(root, cmd, tmpbases=(), keep=()):
    """v2.1 items 6, 7 and 3 of the red-team review (verifier findings F2 / F3): what a controller may not OPEN FOR
    READING while it is scored.  Returns {"paths": [...], "globs": [...], "keep": [...]}:
      paths  the repo's `.git` (object store: every test track of every commit), `results_v3` (earlier scoring outputs,
             the scorer's `results_v3/logs`), `report`, the in-repo v1 data `data`, the v1 archive folder, the data of
             every TEST track except the one being scored (`--track <name>` in `cmd`, never hard-coded), and the
             directories of OTHER methods and studies: every child of `<root>/studies`, `<root>/methods_v2`,
             `<root>/methods` and `<root>/.claude/worktrees` except the one that contains the controller's own policy
             file (the first `*.py` argument): a method may read its own directory (a study's plans, a method's
             weights) and nobody else's;
      globs  the scorer's private scratch of this and every other scoring (`paddock-logs-*` stderr logs: a stderr line of an
             earlier run is a state channel; `paddock-sbx-*` private cwds of concurrent runs, `--workers > 1`;
             `paddock-train-*`, `paddock-numba-*`) under /tmp and the parent of the controller's own cwd;
      keep   the controller's own private cwd and TMPDIR (matched by a glob but readable)."""
    here = os.path.dirname(os.path.abspath(__file__))
    harness = os.path.join(os.path.dirname(here), "harness_v3")
    limits = _load_by_path("_paddock_limits", os.path.join(harness, "limits.py"))
    splits = _load_by_path("_paddock_splits", os.path.join(harness, "splits.py"))
    track = None
    for i, a in enumerate(cmd):
        if a == "--track" and i + 1 < len(cmd):
            track = cmd[i + 1]
    paths = [os.path.join(root, d) for d in (".git", "results_v3", "report", "data", ".scratch")]   # v3: .scratch holds raw DEM tiles, OSM caches and test-group logs
    paths.append(limits.V1_ARCHIVE)
    paths += [os.path.join(root, "data_v3", "tracks", t) for t in sorted(splits.TEST) if t != track]
    policy = next((a for a in cmd[1:] if str(a).endswith(".py")), None)
    own = os.path.realpath(os.path.dirname(policy)) if policy else None
    for container in ("studies", "methods_v2", "methods", os.path.join(".claude", "worktrees")):
        cdir = os.path.join(root, container)
        try:
            children = sorted(os.listdir(cdir))
        except OSError:
            continue
        for ch in children:
            cp = os.path.realpath(os.path.join(cdir, ch))
            if own is not None and (own == cp or own.startswith(cp + os.sep)):
                continue
            paths.append(cp)
    globs = []
    for base in sorted({"/tmp", *tmpbases}):
        for pref in ("paddock-logs-", "paddock-sbx-", "paddock-train-", "paddock-numba-"):
            globs.append(os.path.join(base, pref + "*"))
    return {"paths": paths, "globs": globs, "keep": [os.path.realpath(k) for k in keep]}


def _apply_landlock(cmd=()):
    """SDD_v2 s4.3.4 (2): from here on this process and everything it execs / forks may create, write, truncate,
    delete, rename or link only below its private cwd and TMPDIR (and write /dev/null).  v2.1 (items 6, 7): it also may
    not open the files of `scoring_forbidden_reads` for reading.  harness_v3/landlock.py is
    loaded by FILE PATH (this script runs under `python -I -B`, the repo is not importable by itself)."""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    mod = _load_by_path("_paddock_landlock", os.path.join(root, "harness_v3", "landlock.py"))
    allowed = [os.getcwd()]
    if os.environ.get("TMPDIR"):
        allowed.append(os.environ["TMPDIR"])
    spec = scoring_forbidden_reads(root, cmd, tmpbases=[os.path.dirname(os.path.realpath(os.getcwd()))], keep=allowed)
    info = mod.restrict_write(allowed)
    info["read_deny"] = mod.restrict_read_deny(spec["paths"], spec["globs"], spec["keep"])
    info.update(mod.seccomp_module().apply())      # r7 blue3: no new sockets / io_uring / ptrace (harness_v3/seccomp.py)
    return info


BOOT = r'''
import sys, os, runpy, threading
_policy = sys.argv[1]
sys.argv = sys.argv[1:]
_root = os.path.realpath(os.environ.get("RACELINE_ROOT", ""))
_bad = (_root, os.path.join(_root, "ruler_v3"), os.path.join(_root, "harness_v3"))
def _is_bad(p):
    try:
        rp = os.path.realpath(p) if p else os.path.realpath(".")
    except Exception:
        return False
    if not _root:
        return False
    return rp in _bad or rp.startswith(_bad[1] + os.sep) or rp.startswith(_bad[2] + os.sep)
sys.path[:] = [p for p in sys.path if p and not _is_bad(p)]
_pd = os.path.dirname(os.path.realpath(_policy))
if not _is_bad(_pd):
    sys.path.insert(0, _pd)
class _Block:
    @staticmethod
    def find_spec(name, path=None, target=None):
        if name.split(".")[0] in ("ruler_v3", "harness_v3"):
            raise ImportError("No module named %r (blocked in generalist evaluation, SDD_v2 T.7.1)" % name)
        return None
sys.meta_path.insert(0, _Block)
_seen = set()
_tl = threading.local()
_W = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
def _rec(p):
    try:
        if isinstance(p, bytes):
            p = os.fsdecode(p)
        if not isinstance(p, str):
            return
        rp = os.path.realpath(p)
        if rp in _seen or "/__pycache__/" in rp or not os.path.isfile(rp):
            return
        _seen.add(rp)
        import json as _j
        os.write(2, b"@@AUDIT@@ " + _j.dumps({"p": rp}).encode() + b"\n")
    except Exception:
        pass
def _hook(ev, a):
    if getattr(_tl, "busy", False):
        return
    if ev == "open":
        try:
            mode, flags = a[1], a[2]
            ro = (mode is None and isinstance(flags, int) and not (flags & _W)) or \
                 (isinstance(mode, str) and not any(c in mode for c in "wax+"))
            if not ro:
                return
        except Exception:
            return
        _tl.busy = True
        try:
            _rec(a[0])
        finally:
            _tl.busy = False
    elif ev == "import":
        fn = a[1] if len(a) > 1 else None
        if fn:
            _tl.busy = True
            try:
                _rec(fn)
            finally:
                _tl.busy = False
sys.addaudithook(_hook)
runpy.run_path(_policy, run_name="__main__")
'''


def main():
    a = sys.argv[1:]
    as_b, nproc, fsize = int(a[0]), int(a[1]), int(a[2])
    sep = a.index("--")
    generalist = "--generalist" in a[3:sep]
    landlock = "--landlock" in a[3:sep]
    cmd = a[sep + 1:]
    for res, val in ((resource.RLIMIT_AS, as_b), (resource.RLIMIT_NPROC, nproc),
                     (resource.RLIMIT_FSIZE, fsize), (resource.RLIMIT_CORE, 0)):
        try:
            resource.setrlimit(res, (val, val))
        except (ValueError, OSError) as e:
            sys.stderr.write(f"sandbox_launch: setrlimit {res} failed: {e}\n")
            sys.exit(97)
    if landlock:
        try:
            _apply_landlock(cmd)
        except BaseException as e:             # never run an unconfined controller under an `isolation=landlock` label
            sys.stderr.write(f"sandbox_launch: Landlock requested but not applied: {e!r}\n")
            sys.exit(LANDLOCK_EXIT)
    if generalist:
        # cmd = [python, "-s", "-B", policy, args...]
        cmd = [cmd[0], "-s", "-B", "-c", BOOT] + cmd[3:]
    os.execv(cmd[0], cmd)


if __name__ == "__main__":
    main()
