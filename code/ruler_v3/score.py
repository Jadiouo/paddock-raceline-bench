"""Scoring v2 (SDD_v2 s4.6):

    python -m ruler_v3.score --method <name> --track <t> [--disturb [K]] [--offmodel] [--practice N]
                             [--policy p] [--results-dir d] [--seeds-file f] [--generalist] [--workers W]

(Started without -I the scorer first re-execs itself as `python -I -B ruler_v3/entry.py ruler_v3.score ...`,
before importing numpy or anything else from the repo.)  `--disturb` without a value (or absent) uses K from
params_v3/disturbance.yaml, an explicit integer overrides it, 0 = none.  `--practice` together with `--disturb`
(explicit) or `--offmodel` -> exit 2 (V2-R6(f)).  Extra flags (not in the SDD synopsis): `--generalist` (T.7.1
zero-shot evaluation: sys.path purge + import block, CPU / wall caps, audited loaded files, T_ref run) and
`--workers W` (parallel off-model runs, W <= 6; controllers never share a process tree).

stdout: line 1 = the RULER2 summary line (s4.6.5), line 2 = `JSON <path of the written run json>`.
Exit code 0 whenever a scoring completed (even if the lap is invalid); 2 bad arguments; 3 integrity check failed
BEFORE scoring (`RULER_V3 MODIFIED <files>`).  The tree hash (ruler_v3/integrity.py, same code as
scripts/check_ruler_v3.sh) is computed before and after the runs; a change in between marks every run invalid
(reason ruler_modified).  The summary shows `unfrozen:<12 chars of the candidate hash>` while RULER_V3.sha256
does not exist, else the first 12 chars of the computed hash.

Outputs (append-only, never overwritten, opened with mode 'x'; SDD_v2 A7) under
<results-dir>/runs/<method>/<track>/ :
    <run-id>.json           full record (s4.6.6), incl. all seeds, written only AFTER all scoring finished
    <run-id>.standard.json  deterministic payload of the standard run (no timestamps / run id / seeds)
    <run-id>.runs.json      deterministic payload of the disturbed / off-model runs (seed, factors, valid, reason, lap2)
stderr of the controllers goes to <results-dir>/logs/<method>/<track>/.
Seeds are drawn with `secrets` at scoring time (unless --seeds-file).

Shared-state snapshots of /tmp, /var/tmp, /dev/shm and the real home (recursive, r7) are compared before / after the
whole scoring (ruler_v3/snapshot.py): any difference outside the scorer's private dirs -> warning `cross_run_state`.
The record carries `isolation` ("landlock" | "detect-only", s4.3.4) and `official`; `--official` (exit 8 when refused)
requires harness_v3/limits.SNAPSHOT_IGNORE to be empty and then uses no ignore list.
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    # Re-exec into isolated mode BEFORE any other import (numpy etc. could be shadowed via cwd / user site).
    from . import _drop_numba_tmp
    _drop_numba_tmp()
    _entry = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "ruler_v3.score", *sys.argv[1:]])

import argparse
import datetime
import json
import math
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

from . import ROOT, PARAMS_DIR
from . import integrity, loop, snapshot, track as trk
from . import params as prm
from . import disturb as dst
from .disturb import sample_disturbance, sample_offmodel, wilson_lower, aggregate_offmodel
from harness_v3 import landlock, limits, methods as hmeth, residue

RESULTS_DIR = ROOT / "results_v3"
SCHEMA = 2
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
MAX_WORKERS = 6
REFERENCE_POLICY = ROOT / "ruler_v3" / "controllers" / "reference_policy.py"
INCOMPLETE_OFF = "incomplete:cpu_budget_offmodel"


class OfficialRefused(RuntimeError):
    """An official scoring (leaderboard, G-CAL, G1; SDD_v2 s4.3.4 (3), V2-S4(12)) was requested while
    `harness_v3/limits.SNAPSHOT_IGNORE` is not empty (or a test hook that weakens the snapshot is set)."""


def check_official(ignore=None):
    """Raise OfficialRefused unless an official scoring is allowed on this host."""
    ign = limits.SNAPSHOT_IGNORE if ignore is None else ignore
    if tuple(ign):
        raise OfficialRefused("official scoring requires harness_v3/limits.SNAPSHOT_IGNORE to be empty "
                              f"(it lists {len(tuple(ign))} pattern(s)); the list is for unofficial scorings on a shared dev host")
    if os.environ.get(snapshot.ENV_HOME):
        raise OfficialRefused(f"official scoring does not accept the test hook {snapshot.ENV_HOME}")


def snapshot_ignore_for(official):
    """v2.1 item 1: the ignore list a scoring uses.  An official scoring uses NO ignore list; an unofficial one uses
    the (empty) official list plus the development-host list of known foreign writers (`SNAPSHOT_IGNORE_DEV`)."""
    if official:
        return ()
    return tuple(limits.SNAPSHOT_IGNORE) + tuple(limits.SNAPSHOT_IGNORE_DEV)


class ResidueRefused(RuntimeError):
    """A process of this uid that looks like a method (training daemon, orphaned controller) is still running and no
    live audit owns it (r7 blue2, MED-2): a scoring would not be isolated from the earlier phase."""

    def __init__(self, found):
        super().__init__("RESIDUAL METHOD PROCESSES " + "; ".join(f"pid {p} ({why}): {cmd}" for p, why, cmd in found))
        self.found = found


class IntegrityError(RuntimeError):
    def __init__(self, files):
        super().__init__("RULER_V3 MODIFIED " + " ".join(files))
        self.files = files


def policy_cmd(policy_path, track_name, extra_args=()):
    return [sys.executable, "-s", "-B", str(policy_path), "--track", track_name, *map(str, extra_args)]


def default_policy(method):
    return REFERENCE_POLICY if method == "reference" else hmeth.METHODS_DIR / method / "policy.py"


# ------------------------------------------------------------------ payloads
def resample_lap2(log, cols, L):
    """Lap-2 channels every 1 m of s (s = 0..floor(L)).  Continuous channels: linear interpolation of the 20 ms
    control-step log against unwrapped progress; `gear` (engaged gear): previous sample.  Every column has
    len(s) entries: s, v, n, a_x, a_y, use_f, use_r, X, Y, gear, Fz_FL, Fz_FR, Fz_RL, Fz_RR, F_r (+ ds_m, t)."""
    ix = {c: i for i, c in enumerate(cols)}
    sunw = np.maximum.accumulate(log[:, ix["s_unw"]])
    grid = np.arange(0, int(math.floor(L)) + 1, dtype=np.float64)
    q = L + grid
    out = {"ds_m": 1.0, "s": grid.tolist()}
    for key, c in (("X", "X"), ("Y", "Y"), ("n", "n"), ("a_x", "ax"), ("a_y", "ay"), ("use_f", "use_f"),
                   ("use_r", "use_r"), ("F_r", "F_r"), ("Fz_FL", "Fz_FL"), ("Fz_FR", "Fz_FR"),
                   ("Fz_RL", "Fz_RL"), ("Fz_RR", "Fz_RR")):
        out[key] = np.interp(q, sunw, log[:, ix[c]]).tolist()
    vx = np.interp(q, sunw, log[:, ix["vx"]])
    vy = np.interp(q, sunw, log[:, ix["vy"]])
    out["v"] = np.hypot(vx, vy).tolist()
    idx = np.clip(np.searchsorted(sunw, q, side="right") - 1, 0, len(sunw) - 1)
    out["gear"] = [int(g) for g in log[idx, ix["gear"]]]
    t = log[:, ix["t"]]
    out["t"] = (np.interp(q, sunw, t) - np.interp([L], sunw, t)[0]).tolist()
    return out


def run_payload(res, L):
    keys = ["valid", "reason", "t_violation", "s_violation", "lap2", "t_cross", "t_end",
            "min_margin", "min_margin_lap2", "steps", "track_length"]
    p = {k: res[k] for k in keys}
    p["resampled"] = (resample_lap2(res["log"], res["log_cols"], L)
                      if res["valid"] and res["log"] is not None else None)
    return p


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def _invalid_payload(reason, L):
    return {"valid": False, "reason": reason, "t_violation": None, "s_violation": None, "lap2": None,
            "t_cross": [None, None], "t_end": None, "min_margin": None, "min_margin_lap2": None,
            "steps": 0, "track_length": L, "resampled": None}


def _fmt(v, nd):
    return "n/a" if v is None else f"{v:.{nd}f}"


def summary_line(sha, track, method, std, runs, off=None, practice=None):
    parts = [f"RULER2 sha256={sha}", f"track={track}", f"method={method}", f"valid={std['valid']}"]
    if std["valid"]:
        parts.append(f"lap2={std['lap2']:.3f} s")
    else:
        tv, sv = std["t_violation"], std["s_violation"]
        parts.append(f"reason={std['reason']} t={_fmt(tv, 3)} s s={_fmt(sv, 1)} m")
    if runs is not None:
        ok = [r for r in runs if r["valid"]]
        if ok:
            laps = [r["lap2"] for r in ok]
            parts.append(f"disturb {len(ok)}/{len(runs)} mean={sum(laps) / len(laps):.2f} worst={max(laps):.2f}")
        else:
            parts.append(f"disturb 0/{len(runs)} mean=n/a worst=n/a")
    if off is not None:
        slow = "n/a" if off["R_slow"] is None else f"{100 * off['R_slow']:+.1f}%"
        if off["status"] == "complete":
            parts.append(f"offmodel {off['valid']}/{off['n']} R_lo={_fmt(off['R_lo'], 2)} slow={slow}")
        else:
            parts.append(f"offmodel {off['status']} {off['valid']}/{off['n']} R_lo={_fmt(off['R_lo'], 2)}(partial) "
                         f"slow={slow}")
    if practice is not None:
        if practice["gain_N"] is None:
            parts.append(f"practice N={practice['N']} invalid")
        else:
            parts.append(f"practice N={practice['N']} gain={practice['gain_N']:.2f} s")
    mm = std["min_margin"]
    parts.append(f"min_margin={mm:.2f} m" if mm is not None else "min_margin=n/a")
    return " | ".join(parts)


# ------------------------------------------------------------------ one run (in-process or in a worker)
def run_task(spec):
    """Execute one closed-loop run described by a JSON-able `spec`; return a small JSON-able result.  Used both
    in-process and by the worker subprocesses (so the numbers are identical either way)."""
    track = trk.load_track(spec["track"])
    t_cpu0 = time.process_time()
    r = loop.run_closed_loop(spec["cmd"], track, None, spec.get("disturb"), stderr_path=spec["stderr"],
                             record=bool(spec.get("record")), total_timeout=spec["total_timeout"],
                             generalist=bool(spec.get("generalist")), cpu_limit=spec.get("cpu_limit"),
                             laps=int(spec.get("laps", 2)))
    out = {k: r[k] for k in ("valid", "reason", "t_violation", "s_violation", "lap2", "t_cross", "t_end",
                             "min_margin", "min_margin_lap2", "steps", "wall_s", "cpu_time_s", "cpu_exceeded",
                             "max_rss_kb", "warnings", "bwrap", "pid", "lap_times", "sandbox", "isolation")}
    out["scorer_cpu_s"] = time.process_time() - t_cpu0
    if "audit_files" in r:
        out["audit_files"] = r["audit_files"]
    if spec.get("record"):
        out["_res"] = r                       # in-process only (numpy log); never crosses the worker pipe
    return out


def worker_main():
    """`--worker`: read one JSON task per stdin line, write one JSON result per stdout line."""
    out = os.fdopen(os.dup(1), "w", buffering=1)
    os.dup2(2, 1)                              # stray prints of the library go to stderr, not into the protocol
    for line in sys.stdin:
        spec = json.loads(line)
        try:
            res = run_task(spec)
        except Exception as e:                 # a failing run must not kill the worker
            res = {"error": repr(e)}
        out.write(json.dumps(res) + "\n")
    return 0


class WorkerPool:
    """W worker subprocesses (`python -I -B entry.py ruler_v3.score --worker`), one task at a time each,
    results returned in submission order."""

    def __init__(self, n):
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
               "NUMBA_CACHE_DIR": os.environ.get("NUMBA_CACHE_DIR", ""), "NUMBA_NUM_THREADS": "1",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        if not env["NUMBA_CACHE_DIR"]:
            del env["NUMBA_CACHE_DIR"]
        for hook in (landlock.ENV_ABI, snapshot.ENV_HOME):        # harness-side test hooks (never reach a controller)
            if os.environ.get(hook) is not None:
                env[hook] = os.environ[hook]
        self.procs = [subprocess.Popen(
            [sys.executable, "-I", "-B", str(ROOT / "ruler_v3" / "entry.py"), "ruler_v3.score", "--worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, env=env, cwd="/",
            close_fds=True) for _ in range(n)]

    def map(self, specs, stop_check=None):
        """Run all specs; `stop_check(result)` -> True stops handing out new tasks (the running ones finish).
        Returns a list aligned with specs (None for tasks never started)."""
        results = [None] * len(specs)
        nxt = [0]
        lock = threading.Lock()
        stop = [False]

        def feed(p):
            while True:
                with lock:
                    if stop[0] or nxt[0] >= len(specs):
                        return
                    i = nxt[0]
                    nxt[0] += 1
                p.stdin.write(json.dumps(specs[i]) + "\n")
                p.stdin.flush()
                line = p.stdout.readline()
                res = json.loads(line) if line else {"error": "worker died"}
                with lock:
                    results[i] = res
                    if stop_check is not None and stop_check(results):
                        stop[0] = True

        ths = [threading.Thread(target=feed, args=(p,)) for p in self.procs]
        for t in ths:
            t.start()
        for t in ths:
            t.join()
        return results

    def close(self):
        for p in self.procs:
            try:
                p.stdin.close()
                p.wait(timeout=5)
            except Exception:
                p.kill()


# ------------------------------------------------------------------ seeds file
def load_seeds_file(path):
    """--seeds-file: JSON; accepted shapes: {"disturbance": [seeds], "offmodel": {scenario: [seeds]}} (documented
    shape), or a previous run record (disturbance.runs[*].seed, offmodel.runs[*].{scenario, seed}).
    Returns (disturb_seeds | None, offmodel_seeds {scenario: [..]} | None)."""
    d = json.loads(Path(path).read_text())
    dist = off = None
    if isinstance(d, dict):
        x = d.get("disturbance")
        if isinstance(x, dict) and "runs" in x:
            dist = [int(r["seed"]) for r in x["runs"]]
        elif isinstance(x, list):
            dist = [int(v) for v in x]
        y = d.get("offmodel")
        if isinstance(y, dict) and "runs" in y:
            off = {}
            for r in y["runs"]:
                off.setdefault(r["scenario"], []).append(int(r["seed"]))
        elif isinstance(y, dict):
            off = {k: [int(v) for v in vs] for k, vs in y.items()}
    return dist, off


# ------------------------------------------------------------------ full scoring
SCORE_LOCK_PATH = "/tmp/paddock-score.lock"   # fixed path OUTSIDE the repo; shared by every scoring on this host
_LOCK_STATE = threading.local()


def _open_score_lock(path):
    """v2.1 item 3 (docs/SDD_v2_1_changes.md; pending the user's s.T.0.6 approval): open the shared lock file so that
    every account on the host can use it, whoever created it first.
      * try WITHOUT O_CREAT first: with `fs.protected_regular` (2 on Ubuntu) the kernel refuses O_CREAT on an existing
        regular file owned by another user in a sticky world-writable directory (/tmp) even when its mode allows the
        access; that was the lex <-> paddock deadlock;
      * only when the file does not exist: create it exclusively and `fchmod` it 0666 (the umask must not narrow it);
      * a file that exists but cannot be opened read-write is opened read-only: a flock does not need write access.
    Returns an open (close-on-exec) descriptor."""
    for _ in range(16):
        try:
            return os.open(path, os.O_RDWR)
        except FileNotFoundError:
            pass
        except PermissionError:
            try:
                return os.open(path, os.O_RDONLY)
            except FileNotFoundError:
                continue
        try:
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o666)
        except FileExistsError:
            continue
        try:
            os.fchmod(fd, 0o666)
        except OSError:
            pass
        return fd
    raise OSError(f"cannot open the scoring lock {path}")


def _lock_is_current(fd, path):
    """True when `fd` still refers to the file now at `path` (nobody deleted or replaced it while we waited)."""
    try:
        a, b = os.stat(path), os.fstat(fd)
    except OSError:
        return False
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


class _score_lock:
    """Global exclusive flock: scorings on one host run one after another.  Two overlapping scorings otherwise see
    each other's scorer-private scratch (`/tmp/paddock-logs-*`, `/tmp/paddock-numba-*`) as `cross_run_state` in their
    own before / after snapshot (red-team batch 4).  Re-entrant within a process; the descriptor is close-on-exec,
    so a controller never inherits it.  v2.1 (item 3): see `_open_score_lock`; once the flock is won the file is
    compared with the path again, and when it was deleted or replaced meanwhile (a removed lock file would let two
    scorings hold 'the' lock on two different inodes) the descriptor is dropped and the waiter queues again on the
    file now at the path.  A holder whose file is removed under it cannot be protected (residual, SDD_v2_1_changes.md)."""

    def __enter__(self):
        import fcntl
        self.fd = None
        depth = getattr(_LOCK_STATE, "depth", 0)
        _LOCK_STATE.depth = depth + 1
        if depth == 0:
            while True:
                fd = _open_score_lock(SCORE_LOCK_PATH)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    print(f"[score] waiting for the global scoring lock {SCORE_LOCK_PATH}", file=sys.stderr, flush=True)
                    fcntl.flock(fd, fcntl.LOCK_EX)
                if _lock_is_current(fd, SCORE_LOCK_PATH):
                    self.fd = fd
                    break
                os.close(fd)                      # the file we waited on is gone: queue again on the one at the path
        return self

    def __exit__(self, *a):
        _LOCK_STATE.depth -= 1
        if self.fd is not None:
            os.close(self.fd)                     # closing releases the flock
            self.fd = None


def score_policy(*args, **kwargs):
    """Serialised entry point; see `_score_policy` for the arguments."""
    with _score_lock():
        return _score_policy(*args, **kwargs)


def _score_policy(policy_path, track_name, method, k=10, results_dir=None, seeds=None, params=None,
                 write=True, extra_args=(), integrity_root=None, manifest=None, *, offmodel=False,
                 practice=None, off_seeds=None, generalist=False, workers=1, off_cpu_budget_s=None,
                 cpu_limit_s=None, twall_s=None, snapshot_roots=(), with_t_ref=None, official=False,
                 snapshot_home=None):
    """Full scoring.  `seeds`, `off_seeds` ({scenario: [seeds]}), `extra_args`, `integrity_root`, `manifest`,
    `cpu_limit_s`, `twall_s`, `off_cpu_budget_s`, `snapshot_roots`, `snapshot_home` are TEST HOOKS (production draws the seeds with
    `secrets`, passes only `--track`, checks ROOT, uses harness_v3/limits.py).  `k` = K disturbed runs (0 = none).
    `official` (leaderboard, G-CAL, G1; s4.3.4 (3), V2-S4(12)): refused (OfficialRefused) unless SNAPSHOT_IGNORE is
    empty; an official scoring never uses an ignore list."""
    if not NAME_RE.match(str(method)) or not NAME_RE.match(str(track_name)):
        raise ValueError("method and track must match [A-Za-z0-9_-]+")
    if practice is not None and (offmodel or (k and k > 0)):
        raise ValueError("practice cannot be combined with disturb / offmodel")
    if official:
        check_official()
    mdirs = [hmeth.METHODS_DIR]
    pp = Path(policy_path).resolve().parent.parent
    if pp.name == "methods_v2":
        mdirs.append(pp)
    found = residue.find(mdirs)                         # r7 blue2 (MED-2): the global scoring lock is already held
    if found:
        raise ResidueRefused(found)
    snap_ignore = snapshot_ignore_for(official)
    results_dir = Path(RESULTS_DIR if results_dir is None else results_dir).resolve()
    iroot = ROOT if integrity_root is None else Path(integrity_root)
    pre = integrity.check(iroot, manifest)
    if pre["status"] == "MODIFIED":
        raise IntegrityError(pre["bad"])
    cfg = dst.load_disturbance_cfg()
    ocfg = dst.load_offmodel_cfg()
    track = trk.load_track(track_name)
    cmd = policy_cmd(policy_path, track_name, extra_args)
    now = datetime.datetime.now(datetime.timezone.utc)
    run_id = secrets.token_hex(8)                       # random; never visible to the controller
    tmplogs = Path(tempfile.mkdtemp(prefix="paddock-logs-"))
    snapshot.register_private(tmplogs)
    snapshot.register_private(os.environ.get("NUMBA_CACHE_DIR", "/nonexistent-numba"))
    snapshot.register_private(results_dir)
    snap_home = snapshot.real_home() if snapshot_home is None else str(snapshot_home)
    snap0 = snapshot.take(home=snap_home, extra_roots=tuple(snapshot_roots))
    warnings = []
    cpu_cap = limits.THR_CPU_GEN if cpu_limit_s is None else cpu_limit_s
    twall = limits.THR_TWALL_GEN if twall_s is None else twall_s
    n_laps = 2 if practice is None else int(practice) + 2
    scale = n_laps / 2.0

    def spec(stderr, disturb=None, laps=2, record=False, capped=None):
        capped = generalist if capped is None else capped
        return {"cmd": cmd, "track": track_name, "disturb": disturb, "stderr": str(stderr), "record": record,
                "laps": laps, "generalist": generalist,
                "total_timeout": (twall * (laps / 2.0)) if capped else loop.TOTAL_TIMEOUT_S,
                "cpu_limit": (cpu_cap * (laps / 2.0)) if capped else None}

    # ---- standard (or practice) run: in-process, recorded
    std_spec = spec(tmplogs / "std.stderr.log", laps=n_laps, record=True)
    std = run_task(std_spec)
    res = std.pop("_res")
    isos = [std["isolation"]]
    warnings += std["warnings"]
    payload = run_payload(res, track.length)
    flags = []
    if std["cpu_exceeded"]:
        flags.append("cpu_budget")
    audit_files = list(std.get("audit_files", []))
    sandboxes = [std.get("sandbox")]
    resources = {"cpu_time_s": std["cpu_time_s"], "wall_s": std["wall_s"], "max_rss_kb": std["max_rss_kb"],
                 "scorer_cpu_s": std["scorer_cpu_s"], "pid": std["pid"]}

    # ---- in-model disturbed runs
    runs = None
    run_resources = []
    if k and k > 0 and practice is None:
        if seeds is None:
            seeds = [secrets.randbits(63) for _ in range(k)]
        runs = []
        for i, seed in enumerate(seeds):
            d = sample_disturbance(seed, cfg)
            r = run_task(spec(tmplogs / f"d{i:02d}.stderr.log", disturb=d))
            warnings += r["warnings"]
            if r["cpu_exceeded"] and "cpu_budget" not in flags:
                flags.append("cpu_budget")
            audit_files += r.get("audit_files", [])
            sandboxes.append(r.get("sandbox"))
            isos.append(r["isolation"])
            runs.append({"index": i, "seed": int(seed), "disturbance": d, "valid": r["valid"],
                         "reason": r["reason"], "t_violation": r["t_violation"],
                         "s_violation": r["s_violation"], "lap2": r["lap2"], "min_margin": r["min_margin"]})
            run_resources.append({"index": i, "cpu_time_s": r["cpu_time_s"], "wall_s": r["wall_s"]})

    # ---- off-model suite
    off = None
    if offmodel and practice is None:
        off = _run_offmodel(ocfg, cfg, spec, tmplogs, off_seeds, payload.get("lap2"), workers,
                            limits.THR_OFF_CPU_H * 3600.0 if off_cpu_budget_s is None else off_cpu_budget_s,
                            warnings, flags, audit_files, sandboxes, isos)

    # ---- T_ref (generalist): the reference controller on the same track, standard mode, same invocation
    t_ref = None
    if (generalist if with_t_ref is None else with_t_ref) and method != "reference":
        rs = run_task({"cmd": policy_cmd(REFERENCE_POLICY, track_name), "track": track_name, "disturb": None,
                       "stderr": str(tmplogs / "ref.stderr.log"), "record": False, "laps": 2,
                       "generalist": False, "total_timeout": loop.TOTAL_TIMEOUT_S, "cpu_limit": None})
        t_ref = rs["lap2"]
        isos.append(rs["isolation"])

    # ---- integrity after, shared-state diff
    post = integrity.check(iroot, manifest)
    tampered = post["status"] == "MODIFIED" or post["overall"] != pre["overall"]
    snap1 = snapshot.take(home=snap_home, extra_roots=tuple(snapshot_roots))
    added, modified, ignored_paths = snapshot.diff(snap0, snap1, snap_ignore)
    del snap0, snap1
    cross = bool(added or modified)
    if cross:
        warnings.append("cross_run_state")
        flags.append("cross_run_state")
    if tampered:
        payload = _invalid_payload("ruler_modified", track.length)
        if runs is not None:
            for r in runs:
                r.update(valid=False, reason="ruler_modified", lap2=None)
        if off is not None:
            for r in off["runs"]:
                r.update(valid=False, reason="ruler_modified", lap2=None)
            _finish_off(off, None)
    practice_rec = None
    if practice is not None:
        lt = res["lap_times"] if (res["valid"] and not tampered) else None
        practice_rec = {"N": int(practice), "lap_times": lt,
                        "gain_N": (lt[0] - min(lt)) if lt else None}
    # seed-range overlap mechanism (V2-R16(c)): injected seeds meeting the method's tuning range
    rng_decl = hmeth.seed_ranges(method)
    if rng_decl is not None and rng_decl["tuning"]:
        inj = list(seeds or []) if seeds is not None else []
        if off_seeds:
            inj += [s for v in off_seeds.values() for s in v]
        if any(lo <= s <= hi for s in inj for lo, hi in rng_decl["tuning"]):
            warnings.append("seed_overlap")
    cand = post["overall"]
    if tampered:
        sha_short = f"modified:{cand[:12]}"
        status = "MODIFIED"
    elif pre["status"] == "UNFROZEN":
        sha_short = f"unfrozen:{cand[:12]}"
        status = "UNFROZEN"
    else:
        sha_short = cand[:12]
        status = "FROZEN"
    method_hash, ext_files = (None, [])
    if generalist:
        method_hash, ext_files = hmeth.method_files_sha256(
            method, hmeth.external_files(audit_files, [x for x in sandboxes if x]))
    std_doc = {"schema": SCHEMA, "method": method, "track": track_name, "standard": payload}
    line = summary_line(sha_short, track_name, method, payload, runs, off, practice_rec)
    record = {
        "schema": SCHEMA, "run_id": run_id, "created_utc": now.isoformat(),
        "ruler_sha256": cand, "ruler_sha256_short": sha_short, "ruler_status": status,
        "method": method, "track": track_name,
        "policy": str(policy_path), "params_sha256": hmeth._sha_file(PARAMS_DIR / "gt3.yaml"),
        "integrity": {"pre": pre["status"], "post": post["status"], "pre_overall": pre["overall"],
                      "post_overall": post["overall"], "tampered": tampered, "bad": post["bad"]},
        "isolated": bool(sys.flags.isolated), "env_fingerprint": integrity.env_fingerprint(),
        "warnings": sorted(set(warnings)), "flags": sorted(set(flags)),
        "sandbox": {"bwrap": bool(res.get("bwrap"))},
        # s4.3.4 (4): `landlock` only when EVERY controller run of this scoring ran under the Landlock write
        # restriction; anything else (ABI too low, hook-injected) is the detection-only configuration
        "isolation": "landlock" if all(i == "landlock" for i in isos) else "detect-only",
        "official": bool(official), "snapshot_ignore_used": list(snap_ignore),
        "generalist": bool(generalist), "summary_line": line, "standard": payload,
        "resources": resources, "T_ref": t_ref,
        "method_files_sha256": method_hash, "external_files": ext_files,
        "cross_run_state": {"detected": cross, "home": snap_home, "added": added[:50], "modified": modified[:50],
                                                 "ignored_foreign": len(ignored_paths),
                                                 "ignored_paths": ignored_paths},
        "disturbance": None if runs is None else {
            "ok": sum(1 for r in runs if r["valid"]), "K": len(runs),
            "mean": _mean([r["lap2"] for r in runs if r["valid"]]),
            "worst": max([r["lap2"] for r in runs if r["valid"]], default=None),
            "runs": runs, "resources": run_resources},
        "offmodel": off, "practice": practice_rec,
    }
    paths = {}
    if write:
        d = results_dir / "runs" / method / track_name
        if not str(d.resolve()).startswith(str(results_dir) + os.sep):
            raise ValueError("results path escapes results dir")
        d.mkdir(parents=True, exist_ok=True)
        ld = results_dir / "logs" / method / track_name
        ld.mkdir(parents=True, exist_ok=True)
        with open(d / f"{run_id}.standard.json", "x") as f:   # 'x': never overwrite
            f.write(canon(std_doc))
        det = {"disturbance": None if runs is None else [
                   {k2: r[k2] for k2 in ("index", "seed", "disturbance", "valid", "reason", "lap2")} for r in runs],
               "offmodel": None if off is None else off["runs"]}
        with open(d / f"{run_id}.runs.json", "x") as f:
            f.write(canon(det))
        with open(d / f"{run_id}.json", "x") as f:
            f.write(json.dumps(record, sort_keys=True, indent=1, allow_nan=False) + "\n")
        for lf in sorted(tmplogs.iterdir()):
            shutil.move(str(lf), str(ld / f"{run_id}.{lf.name}"))
        paths = {"json": d / f"{run_id}.json", "standard": d / f"{run_id}.standard.json",
                 "runs": d / f"{run_id}.runs.json"}
    shutil.rmtree(tmplogs, ignore_errors=True)
    return {"line": line, "record": record, "standard_doc": std_doc, "paths": paths,
            "controls": res.get("controls")}


def _mean(v):
    return (sum(v) / len(v)) if v else None


def _finish_off(off, lap2_std):
    agg = aggregate_offmodel(off["runs"], lap2_std, off["scenarios"])
    off.update({"n": agg["n"], "valid": agg["valid"], "R_valid": agg["R_valid"], "R_lo": agg["R_lo"],
                "R_slow": agg["R_slow"], "per_scenario": agg["per_scenario"]})


def _run_offmodel(ocfg, dcfg, spec, tmplogs, off_seeds, lap2_std, workers, budget_s, warnings, flags, audit_files,
                  sandboxes, isos=None):
    """7 scenarios x THR_KOFF runs.  Each run is capped (CPU / wall) as a generalist run (V2-R12(b)); the
    TOTAL CPU (controller tree + scorer side) is limited by `budget_s` (V2-R12(c)): after the run that crosses it
    the remaining runs are not started, completed runs are kept, status incomplete:cpu_budget_offmodel."""
    scen = list(ocfg["scenarios"].keys())
    kper = int(ocfg.get("runs_per_scenario", limits.THR_KOFF))
    plan = []                                           # (scenario, index, seed, factors, disturb)
    for sc in scen:
        given = (off_seeds or {}).get(sc)
        if given is not None and len(given) != kper:
            raise ValueError(f"seeds for {sc}: expected {kper}")
        for i in range(kper):
            seed = int(given[i]) if given is not None else secrets.randbits(63)
            factors, disturb = sample_offmodel(seed, sc, ocfg, dcfg)
            plan.append((sc, i, seed, factors, disturb))
    specs = [spec(tmplogs / f"o{j:03d}.stderr.log", disturb=p[4], capped=True) for j, p in enumerate(plan)]
    cpu_total = [0.0]

    def stop_check(results):
        tot = sum((r.get("cpu_time_s", 0.0) + r.get("scorer_cpu_s", 0.0)) for r in results if r and "error" not in r)
        cpu_total[0] = tot
        return tot > budget_s

    if workers > 1:
        pool = WorkerPool(min(workers, MAX_WORKERS))
        try:
            results = pool.map(specs, stop_check)
        finally:
            pool.close()
    else:
        results = [None] * len(specs)
        for j, sp in enumerate(specs):
            results[j] = run_task(sp)
            if stop_check(results):
                break
    runs, res_list = [], []
    for j, (p, r) in enumerate(zip(plan, results)):
        if r is None:
            continue                                    # never started (budget)
        if "error" in r:
            r = {"valid": False, "reason": "scorer_error", "lap2": None, "cpu_time_s": 0.0, "wall_s": 0.0,
                 "scorer_cpu_s": 0.0, "cpu_exceeded": False, "warnings": [], "audit_files": []}
        warnings.extend(r["warnings"])
        if r["cpu_exceeded"] and "cpu_budget" not in flags:
            flags.append("cpu_budget")
        audit_files.extend(r.get("audit_files", []))
        sandboxes.append(r.get("sandbox"))
        if isos is not None:
            isos.append(r.get("isolation", "detect-only"))
        runs.append({"scenario": p[0], "index": p[1], "seed": p[2], "factors": p[3], "valid": bool(r["valid"]),
                     "reason": r["reason"], "lap2": r["lap2"]})
        res_list.append({"scenario": p[0], "index": p[1], "cpu_time_s": r["cpu_time_s"],
                         "scorer_cpu_s": r["scorer_cpu_s"], "wall_s": r["wall_s"]})
    total = sum(x["cpu_time_s"] + x["scorer_cpu_s"] for x in res_list)
    incomplete = len(runs) < len(plan)
    off = {"scenarios": scen, "k_per_scenario": kper, "planned": len(plan), "status": INCOMPLETE_OFF if incomplete else "complete",
           "partial": incomplete, "runs": runs, "resources": res_list, "offmodel_cpu_h": total / 3600.0,
           "cpu_budget_h": budget_s / 3600.0}
    _finish_off(off, lap2_std)
    return off


# ------------------------------------------------------------------ CLI
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--worker"]:
        loop.harden_process()
        return worker_main()
    ap = argparse.ArgumentParser(description="Score a method on the ruler v2")
    ap.add_argument("--method", required=True)
    ap.add_argument("--track", required=True)
    ap.add_argument("--disturb", nargs="?", type=int, const=-1, default=None,
                    help="K disturbed runs; no value / absent = K from params_v3/disturbance.yaml; 0 = none")
    ap.add_argument("--offmodel", action="store_true", help="off-model (robustness) suite, 7 x 40 runs")
    ap.add_argument("--practice", type=int, default=None, help="N: practice run of N + 2 laps")
    ap.add_argument("--policy", default=None, help="policy path (default methods_v2/<method>/policy.py)")
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--seeds-file", default=None)
    ap.add_argument("--generalist", action="store_true", help="T.7.1 zero-shot evaluation mode")
    ap.add_argument("--workers", type=int, default=1, help=f"parallel off-model runs (1..{MAX_WORKERS})")
    ap.add_argument("--official", action="store_true",
                    help="official scoring (s4.3.4 (3)): refused (exit 8) unless harness_v3/limits.SNAPSHOT_IGNORE is empty")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if not NAME_RE.match(a.method) or not NAME_RE.match(a.track):
        print("method and track must match [A-Za-z0-9_-]+", file=sys.stderr)
        return 2
    if not (ROOT / "data_v3" / "tracks" / a.track / "processed.npz").exists():
        print(f"unknown track {a.track}", file=sys.stderr)
        return 2
    if a.practice is not None and (a.practice < 0 or a.offmodel or a.disturb is not None):
        print("--practice cannot be combined with --disturb / --offmodel (and N >= 0)", file=sys.stderr)
        return 2
    if not 1 <= a.workers <= MAX_WORKERS:
        print(f"--workers must be 1..{MAX_WORKERS}", file=sys.stderr)
        return 2
    if a.official:
        try:
            check_official()
        except OfficialRefused as e:
            print(f"OFFICIAL REFUSED: {e}")
            return 8
    policy = Path(a.policy) if a.policy else default_policy(a.method)
    if not policy.exists():
        print(f"policy not found: {policy}", file=sys.stderr)
        return 2
    seeds = off_seeds = None
    if a.seeds_file:
        try:
            seeds, off_seeds = load_seeds_file(a.seeds_file)
        except Exception as e:
            print(f"bad --seeds-file: {e}", file=sys.stderr)
            return 2
    if a.practice is not None:
        k = 0
    elif a.disturb is None or a.disturb < 0:
        k = dst.load_disturbance_cfg()["K"]
    else:
        k = a.disturb
    if a.practice is None and a.disturb is None and a.offmodel is False:
        k = dst.load_disturbance_cfg()["K"]
    if seeds is not None and k and len(seeds) != k:
        k = len(seeds)
    try:
        out = score_policy(policy, a.track, a.method, k, a.results_dir, seeds=seeds, offmodel=a.offmodel,
                           practice=a.practice, off_seeds=off_seeds, generalist=a.generalist, workers=a.workers,
                           official=a.official)
    except IntegrityError as e:
        print(str(e))
        return 3
    except ResidueRefused as e:
        print(f"RESIDUE REFUSED: {e}")
        return 9
    print(out["line"])
    print(f"JSON {out['paths']['json']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
