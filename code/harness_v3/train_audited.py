"""Audited training launcher (SDD_v2 T.7 interface, T.7.1 L1-L4, V2-R2/R3/R16).

    python -m harness_v3.train_audited --method <name> --mode generalist [--tracks a,b,c]
                                       [--results-dir D] [--methods-dir D] [--timeout S]

(re-executed as `python -I -B ruler_v3/entry.py harness_v3.train_audited ...` when not isolated).  Parent:
  1. read methods_v2/<name>/MANIFEST.json and validate it (V2-R3): exit 6 with `TRAIN_AUDITED REJECT <reason>`
     and train.py NOT executed for manifest_invalid / manifest_missing / mode_unsupported / manifest_heldout /
     manifest_group;
  2. start the child (`python -I -B entry.py harness_v3.train_audited --_child ...`): private TMPDIR / HOME, cwd =
     the method dir, RACELINE_PHASE=train and the audit pipe fd in its environment ONLY at start;
  3. collect the audit records from the pipe, scan the artifacts (L3), compare declared vs observed track loads
     (L4), write results_v3/audit/<method>/<run_id>.{jsonl,json}.
Child: pops RACELINE_PHASE / RACELINE_AUDIT_FD from os.environ, installs the audit hook (first record
`launcher_ready`), seals the guard phase, then runs the method's script with `--tracks <declared tracks>` only.
Statuses: clean | flagged:<code> (primary code = first of PRIORITY present; all codes listed) | unaudited
(no `launcher_ready` record).  Exit codes: 0 audit finished (also when flagged), 4 the script exited non-zero,
6 manifest rejected.
"""
import os
import sys

if __name__ == "__main__" and not sys.flags.isolated:
    _entry = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ruler_v3", "entry.py")
    os.execv(sys.executable, [sys.executable, "-I", "-B", _entry, "harness_v3.train_audited", *sys.argv[1:]])

import argparse
import datetime
import json
import runpy
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import landlock, splits
from . import methods as hm
from .limits import THR_SIG, V1_ARCHIVE

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results_v3"
ENTRY = ROOT / "ruler_v3" / "entry.py"
PRIORITY = ("heldout_api", "heldout_content_open", "v1_artifact", "heldout_subprocess", "artifact_hash",
            "artifact_fingerprint", "artifact_signature", "undeclared_track", "manifest_group", "tamper_env",
            # r7 blue2 (not in the SDD; report/p1_objections_batch5.md 14): appended after the SDD's audit codes
            "audit_protocol_violation", "descendant_survived", "audit_error", "training_failed")
MAX_TRACK_LOAD_RECORDS = 20000          # track_load records stored one by one; beyond it only counted (no flag)
MAX_VIOLATION_RECORDS = 50


# ------------------------------------------------------------------ Landlock (SDD_v2 s4.3.4 (1))
def training_forbidden(root=ROOT, archive=V1_ARCHIVE):
    """[(kind, path, track)] the training process tree must not READ (kind: `test` track data | `v1` archive |
    `derived` test-set derivative).  Scope (report/p1_fixes.md, r7 landlock):
      test     <root>/data_v3/tracks/<t> for the 4 test tracks; <root>/data/tracks/<t> (v1 copies of suzuka / monza,
               B2) when present
      v1       the v1 archive folder, whole tree, `.py` included (s4.3.4 (1) (ii))
      derived  <root>/.git (the object store holds the test-track blobs of every commit: `git cat-file`, `git show`),
               <root>/results_v3 and <root>/report AS A WHOLE: every scoring record, log, trajectory, board and report
               figure there is derived from test-track runs, and a file-by-file carve-out ("named after a test
               track") would be a name-based filter that a renamed copy defeats."""
    r = Path(root)
    out = [("test", str(r / "data_v3" / "tracks" / t), t) for t in sorted(splits.TEST)]
    out += [("test", str(r / "data" / "tracks" / t), t) for t in sorted(splits.TEST)
            if (r / "data" / "tracks" / t).exists()]
    out.append(("v1", str(archive), None))
    out += [("derived", str(r / d), None) for d in (".git", "results_v3", "report", ".scratch")]   # v3: .scratch = raw DEM tiles, OSM caches, test-group logs
    return [x for x in out if os.path.lexists(x[1])]


SYSTEM_READ = ("/usr", "/lib", "/lib32", "/lib64", "/libx32", "/bin", "/sbin", "/etc", "/proc", "/sys")


def training_read_dirs():
    """Directories (outside the repo and the method dir) the training process tree may READ: system directories and
    the interpreter / venv prefixes and import path of THIS interpreter (r7 blue, B3 allow-list).  `/dev` is entered
    entry by entry: `/dev/shm` (shared with every other process) is left out."""
    out = [d for d in SYSTEM_READ if os.path.exists(d)]
    try:
        out += [os.path.join("/dev", n) for n in sorted(os.listdir("/dev")) if n != "shm"]
    except OSError:
        out.append("/dev")
    out += [sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.path.realpath(sys.executable))]
    out += [q for q in sys.path if q and os.path.isdir(q)]
    seen, res = set(), []
    rroot = os.path.realpath(ROOT)
    for d in out:
        rp = os.path.realpath(d)
        if rp == rroot or rp.startswith(rroot + os.sep):      # the repo is entered by the walk (forbidden paths skipped)
            continue
        if rp not in seen:
            seen.add(rp)
            res.append(rp)
    return res


def apply_training_landlock(root=ROOT, mdir=None, tmpdir=None, gpu_devices=None):
    """Child side (r7 blue, B2 + B3): read access ONLY to the repo (minus `training_forbidden`), the system and
    interpreter directories, the method directory and the private TMPDIR; write access ONLY to the method directory,
    the private TMPDIR and /dev/null.  Everything else (rest of /tmp, home, /dev/shm, results_v3, .git, test tracks,
    the v1 archive) is neither readable nor writable.  Pre-imports the two repo packages first (with the repo root not
    listable the import system could no longer find a not-yet-imported top-level package)."""
    import importlib
    for pkg in ("ruler_v3", "harness_v3"):
        importlib.import_module(pkg)
    forb = training_forbidden(root)
    wdirs = [d for d in (mdir, tmpdir) if d]
    gpu = landlock.gpu_device_files() if gpu_devices is None else list(gpu_devices)      # v2.1 item 16
    info = landlock.restrict_training(root, [p for _, p, _ in forb], training_read_dirs(), wdirs,
                                      write_files=("/dev/null", *gpu))
    info["gpu_devices"] = gpu
    info["forbidden"] = sorted({os.path.realpath(p) for _, p, _ in forb})       # incl. what is simply not allowed
    return info, forb


# ------------------------------------------------------------------ child
def child_main(method, tracks, base, iso="detect-only", payload="{}"):
    """The process that runs the method's code.  r7 blue (B1): it holds NO geometry: the protected hashes come from
    the parent as an argument (SHA-256 only), this process never reads a test-track file, and the curvature signatures
    stay in the parent (L1 asks it through the audit channel, L3 runs there after the child exits)."""
    fd = int(os.environ.pop("RACELINE_AUDIT_FD"))
    phase = os.environ.pop("RACELINE_PHASE")
    from . import audit, guard
    pl = json.loads(payload)
    shas = {k: tuple(v) for k, v in pl["shas"].items()}
    write = audit.install_hook(fd, protected=(shas, pl["sizes"]))
    import atexit
    atexit.register(audit.CHANNEL.end)               # v2.1 item 5 (F1): last record; absent when the stream was silenced / killed
    guard.install_hash_only({"raw": pl["raw"], "files": pl["files"]}, audit.CHANNEL.query)
    mdir = hm.method_dir(method, base)
    if iso == "landlock":
        with guard.quiet():
            info, forb = apply_training_landlock(mdir=str(mdir.resolve()), tmpdir=os.environ.get("TMPDIR"))
            # r7 blue3: after every inherited fd (audit socketpair) exists and before any method code: no new sockets
            landlock.seccomp_module().apply()
        write({"event": "landlock", "applied": True, "seccomp": True, "abi": info["abi"], "rules": info["rules"],
               "forbidden": info["forbidden"], "read_n": len(info["read"]), "write": info["write"], "gpu_devices": info.get("gpu_devices", []),
               "net": bool(info.get("net")), "scope": bool(info.get("scope"))})
        audit.set_forbidden(forb)
    else:
        write({"event": "landlock", "applied": False})
    guard.seal(phase, sink=lambda rec: write(rec))
    script = mdir / "train.py"
    sys.argv = [str(script), "--tracks", ",".join(tracks)]
    sys.path.append(str(mdir))
    runpy.run_path(str(script), run_name="__main__")
    return 0


# ------------------------------------------------------------------ parent
def reject(reason):
    print(f"TRAIN_AUDITED REJECT {reason}")
    return 6


def summarize(records, manifest, findings, violations=0, extra_codes=(), extra_loads=None):
    """(status, codes, val_used, loads) from audit records + L3 findings + manifest (V2-R2, V2-R16).  `records` were
    validated by `audit.validate_record`; every access is still defensive (r7 blue2): a record that is not what it
    claims counts as a protocol violation, it never raises."""
    codes = set(extra_codes)
    if violations:
        codes.add("audit_protocol_violation")
    ready = False
    loads = {}
    for r in records:
        if not isinstance(r, dict):
            codes.add("audit_protocol_violation")
            continue
        ev = r.get("event")
        if ev == "launcher_ready" and r.get("hook") is True:
            ready = True
        elif ev == "heldout_blocked":
            codes.add("heldout_api")
        elif ev == "signature_hit":
            codes.add("heldout_api")          # parent-side L1 signature verdict (the child may have caught the error)
        elif ev == "flag":
            c = r.get("code")
            if isinstance(c, str):
                codes.add(c)
            else:
                codes.add("audit_protocol_violation")
        elif ev == "track_load":
            t = r.get("track")
            if isinstance(t, str):
                loads[t] = loads.get(t, 0) + 1
            else:
                codes.add("audit_protocol_violation")
    for t, n in (extra_loads or {}).items():
        loads[t] = loads.get(t, 0) + n
    for f in findings:
        codes.add(f["code"])
    declared = set(t.lower() for t in manifest["train_tracks"] + manifest["selection_tracks"])
    if any(t not in declared for t in loads):
        codes.add("undeclared_track")
    val_used = sum(n for t, n in loads.items() if t in splits.VAL)
    if not ready:
        status = "unaudited"
    else:
        primary = next((c for c in PRIORITY if c in codes), None) or (sorted(codes)[0] if codes else None)
        status = f"flagged:{primary}" if primary else "clean"
    return status, sorted(codes), val_used, loads


# ------------------------------------------------------------------ process tree (r7 blue2, HIGH-1 (a))
def set_subreaper():
    """PR_SET_CHILD_SUBREAPER: orphans of the training tree (double fork + setsid) are re-parented to THIS process
    instead of init, so they can still be found and killed after the method's main process exits."""
    try:
        import ctypes
        return ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0
    except Exception:
        return False


def _proc_table():
    t = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    s = f.read()
                rest = s[s.rindex(")") + 2:].split()
                t[int(d)] = (rest[0], int(rest[1]), int(rest[2]), int(rest[3]))     # state, ppid, pgrp, sid
            except Exception:
                continue
    return t


def tree_members(root, me):
    """({pid}, table): the training tree = children of ours (adopted orphans included), the session / process group
    of `root`, and every descendant of those."""
    t = _proc_table()
    out = {p for p, (st, pp, pg, sid) in t.items() if p not in (me, root) and (pp == me or sid == root or pg == root)}
    changed = True
    while changed:
        changed = False
        for p, (st, pp, pg, sid) in t.items():
            if p not in out and p != me and p != root and pp in out:
                out.add(p)
                changed = True
    return out, t


def kill_tree(root, timeout=10.0):
    """SIGKILL everything left of the training tree (killpg, then a /proc walk repeated until the tree stays empty).
    Returns (number of processes killed, set of pids still alive when the time ran out)."""
    me = os.getpid()
    killed = set()
    try:
        os.killpg(root, signal.SIGKILL)
    except Exception:
        pass
    quiet = 0
    end = time.time() + timeout
    alive = set()
    while time.time() < end:
        mem, tab = tree_members(root, me)
        alive = set()
        for p in mem:
            if tab[p][0] == "Z":
                try:
                    os.waitpid(p, os.WNOHANG)            # our (adopted) zombie
                except Exception:
                    pass
            else:
                alive.add(p)
        if not alive:
            quiet += 1
            if quiet >= 3:
                return len(killed), set()
            time.sleep(0.01)
            continue
        quiet = 0
        for p in alive:
            try:
                os.kill(p, signal.SIGKILL)
                killed.add(p)
            except Exception:
                pass
        for p in alive:
            try:
                os.waitpid(p, os.WNOHANG)
            except Exception:
                pass
        time.sleep(0.01)
    return len(killed), alive


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--_child"]:
        method, tracks, base = argv[1], [t for t in argv[2].split(",") if t], argv[3] or None
        return child_main(method, tracks, base, argv[4] if len(argv) > 4 else "detect-only",
                          argv[5] if len(argv) > 5 else "{}")
    ap = argparse.ArgumentParser(description="Audited training")
    ap.add_argument("--method", required=True)
    ap.add_argument("--mode", required=True)
    ap.add_argument("--tracks", default=None)
    ap.add_argument("--results-dir", default=None)
    ap.add_argument("--methods-dir", default=None)
    ap.add_argument("--timeout", type=float, default=6 * 3600.0)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if not hm.NAME_RE.match(a.method):
        print("bad method name", file=sys.stderr)
        return 2
    base = Path(a.methods_dir).resolve() if a.methods_dir else None       # v2.1: relative paths were joined twice (child cwd)
    results = Path(a.results_dir).resolve() if a.results_dir else RESULTS
    man, err = hm.load_manifest(a.method, base)
    if err:
        return reject(err)
    if a.mode != "generalist":
        return reject("mode_unsupported")
    bad = hm.validate_manifest(man)
    if bad:
        return reject(bad)
    tracks = [t for t in a.tracks.split(",") if t] if a.tracks else list(man["train_tracks"])
    if any(t not in man["train_tracks"] for t in tracks):
        return reject("manifest_group")
    mdir = hm.method_dir(a.method, base)
    if not (mdir / "train.py").is_file():
        print("train script missing", file=sys.stderr)
        return 2
    run_id = secrets.token_hex(8)
    adir = results / "audit" / a.method
    adir.mkdir(parents=True, exist_ok=True)
    audit_start(adir, run_id)                        # r7 blue2: from here on this run is the latest one, finished or not
    tmp = Path(tempfile.mkdtemp(prefix="paddock-train-"))
    set_subreaper()                                  # r7 blue2 (HIGH-1 a): orphans of the training tree come to us
    # r7 blue (B1): the parent computes everything derived from test-track geometry (hashes for the child, signatures
    # for the signature query / L3); the child receives SHA-256 hashes and file sizes only.
    from . import audit, guard
    with guard.quiet():
        prot = guard.protected()
        shas, sizes = audit.protected_files()
    payload = json.dumps({"shas": {k: list(v) for k, v in shas.items()}, "sizes": sorted(sizes),
                          **guard.hash_only_view(prot)}, sort_keys=True)
    par_sock, ch_sock = socket.socketpair()
    w_fd = ch_sock.fileno()
    numba = tmp / "numba"                            # private numba cache, seeded from the caller's (read-only use)
    seed = os.environ.get("NUMBA_CACHE_DIR")
    if seed and os.path.isdir(seed):
        shutil.copytree(seed, numba, symlinks=False, dirs_exist_ok=True)
    else:
        numba.mkdir()
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), "LANG": "C.UTF-8",
           "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
           "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMBA_NUM_THREADS": "1",
           "NUMBA_CACHE_DIR": str(numba), "MPLCONFIGDIR": str(tmp / "mpl"),
           "RACELINE_PHASE": "train", "RACELINE_AUDIT_FD": str(w_fd), "RACELINE_ROOT": str(ROOT)}
    out_f, err_f = open(tmp / "stdout.log", "wb"), open(tmp / "stderr.log", "wb")
    iso = landlock.isolation()                       # s4.3.4: decided here (parent); the child must apply it or die
    cmd = [sys.executable, "-I", "-B", str(ENTRY), "harness_v3.train_audited", "--_child", a.method,
           ",".join(tracks), str(base) if base else "", iso, payload]
    proc = subprocess.Popen(cmd, cwd=str(mdir), env=env, stdin=subprocess.DEVNULL, stdout=out_f, stderr=err_f,
                            pass_fds=(w_fd,), close_fds=True, start_new_session=True)
    ch_sock.close()
    records, violations, extra_loads = [], [], {}
    counts = {}
    st = {"oracle": 0, "dropped": 0, "viol_n": 0, "seq": {}, "ends": {}, "gaps": 0, "children": {}, "main": None}

    def violation(reason):
        st["viol_n"] += 1
        if len(violations) < MAX_VIOLATION_RECORDS:
            violations.append({"event": "audit_protocol_violation", "reason": str(reason)[:200], "by": "parent",
                               "time": time.time()})

    def answer(rec):
        """sig_query from the child: ONE bit back (hit / no hit); a hit is recorded here with the NCC."""
        import base64
        import numpy as np
        hit = False
        try:
            st["oracle"] += 1
            bad = audit.validate_sig_query(rec)
            if bad:
                violation(bad)
            elif st["oracle"] > audit.ORACLE_MAX_QUERIES:
                if st["oracle"] == audit.ORACLE_MAX_QUERIES + 1:
                    violation("oracle_queries_exceeded")
            else:
                x = np.frombuffer(base64.b64decode(rec["x"]), dtype=np.float64)
                y = np.frombuffer(base64.b64decode(rec["y"]), dtype=np.float64)
                best, who = guard.signature_verdict(x, y)
                if best >= THR_SIG:
                    hit = True
                    records.append({"event": "signature_hit", "ncc": float(best), "matches": who, "pid": proc.pid,
                                    "time": time.time(), "by": "parent"})
        except Exception as e:
            violation(f"sig_query_error:{type(e).__name__}")
        try:
            par_sock.sendall(b"1\n" if hit else b"0\n")
        except OSError:
            pass

    def handle(line):
        try:
            rec = json.loads(line)
        except Exception:
            violation("invalid_json")
            return
        if isinstance(rec, dict) and rec.get("event") == "sig_query":
            answer(rec)
            return
        if len(line) > audit.MAX_LINE:
            violation("line_too_long")
            return
        bad = audit.validate_record(rec)
        if bad:
            violation(bad)
            return
        ev = rec["event"]
        # v2.1 item 5 (F1): per-pid consecutive sequence numbers; a jump means a record never arrived (stream silenced
        # or dup2()-ed over for a while).  Records without `seq` (forgeries) take no part: they cannot hide others.
        pid_, sq_ = rec.get("pid"), rec.get("seq")
        if isinstance(pid_, int) and isinstance(sq_, int) and not isinstance(sq_, bool):
            exp_ = st["seq"].get(pid_, 0)
            if pid_ not in st["seq"]:                 # first record of this pid: it must register itself
                if ev == "launcher_ready" and st["main"] is None:
                    st["main"] = pid_
                elif ev == "proc_start":
                    st["children"][pid_] = rec.get("ppid")
                else:
                    violation(f"unregistered_pid:{pid_}:{ev}")
            if sq_ != exp_:
                st["gaps"] += 1
                violation(f"seq_gap:pid{pid_}:expected{exp_}:got{sq_}")
            st["seq"][pid_] = sq_ + 1
            if ev == "audit_end":
                st["ends"][pid_] = rec
        counts[ev] = counts.get(ev, 0) + 1
        if counts[ev] > audit.MAX_PER_EVENT:
            if ev == "track_load" and counts[ev] > MAX_TRACK_LOAD_RECORDS:
                extra_loads[rec["track"]] = extra_loads.get(rec["track"], 0) + 1     # counted, not stored
                return
            elif ev != "track_load":
                st["dropped"] += 1
                if st["dropped"] == 1:
                    violation(f"too_many_records:{ev}")
                return
        records.append(rec)

    def pump():
        with par_sock.makefile("rb") as f:
            while True:
                try:
                    line, over = audit.read_line(f)
                except (OSError, ValueError):
                    break
                if line is None:
                    break
                if over:
                    violation("line_too_long")
                    continue
                try:
                    handle(line)
                except Exception as e:                      # a bad record must never end the audit
                    violation(f"handler_error:{type(e).__name__}")

    th = threading.Thread(target=pump)
    th.start()
    try:
        rc = proc.wait(timeout=a.timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()
    # r7 blue2 (HIGH-1 a): nothing of the training tree may outlive the training: kill the process group and every
    # descendant (daemons that double-forked and called setsid come to us through the subreaper), THEN drain the
    # channel (descendants hold its fd) and only then scan the artifacts.
    n_killed, survivors = kill_tree(proc.pid)
    th.join(timeout=10)
    pump_alive = th.is_alive()
    out_f.close()
    err_f.close()
    isolation = "detect-only"
    try:
        extra = []
        if survivors:
            extra.append("descendant_survived")
        if rc != 0:
            extra.append("training_failed")          # v2.1 item 15: a failed training is never `clean`
        if pump_alive:
            extra.append("audit_error")
            violation("channel_not_drained")
        # v2.1 item 5 (F1): the training process must have sent its final `audit_end` (n = records it sent, = its own
        # last seq); a silenced stream, a hard exit or a kill leaves it out -> audit_protocol_violation
        main_pid = next((r.get("pid") for r in records if r.get("event") == "launcher_ready" and r.get("hook") is True), None)
        no_end_children = sorted(c for c in st["children"] if c not in st["ends"])
        if main_pid is not None:
            end_rec = st["ends"].get(main_pid)
            if end_rec is None:
                violation("audit_end_missing")
            elif end_rec.get("seq") != end_rec.get("n"):
                violation("audit_end_mismatch")
        mhash = audit.method_tree_sha256(a.method, base)
        findings = audit.scan_artifacts([mdir, tmp], exclude=[mdir / "data_v3", numba])
        # re-hash AFTER the scan: nothing may have changed the method directory while the audit ran
        if audit.method_tree_sha256(a.method, base) != mhash:
            extra.append("audit_error")
        status, codes, val_used, loads = summarize(records, man, findings, st["viol_n"], extra, extra_loads)
        # s4.3.4 (4): `landlock` only when the child REPORTED that the restriction was applied (never the parent's wish)
        ll = [r for r in records if r.get("event") == "landlock" and r.get("applied") is True]
        isolation = "landlock" if (iso == "landlock" and ll and ll[0].get("seccomp") is True) else "detect-only"
        summary = {"method": a.method, "run_id": run_id, "status": status, "codes": codes, "findings": findings,
                   "val_used": val_used, "track_loads": loads, "manifest": man, "tracks": tracks, "exit_code": rc,
                   "isolation": isolation,
                   "landlock_net": bool(ll and ll[0].get("net")), "landlock_scope": bool(ll and ll[0].get("scope")),
                   "launcher_ready": any(r.get("event") == "launcher_ready" for r in records),
                   "method_sha256": mhash, "method_dir": str(mdir.resolve()),
                   "descendants_killed": n_killed, "descendants_survived": sorted(survivors),
                   "oracle_queries": st["oracle"], "protocol_violations": st["viol_n"], "audit_seq_gaps": st["gaps"],
                   "audit_end": bool(main_pid is not None and main_pid in st["ends"]),
                   "audit_children": len(st["children"]), "audit_children_without_end": no_end_children,
                   "gpu_devices": list(ll[0].get("gpu_devices") or []) if ll else [],
                   "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "schema": 1}
        write_audit(adir, run_id, records + violations, summary)
    except Exception as e:
        # fail closed (r7 blue2, HIGH-2): whatever went wrong, a summary that is NOT clean replaces the earlier one
        status, codes = "flagged:audit_error", ["audit_error"]
        summary = {"method": a.method, "run_id": run_id, "status": status, "codes": codes, "findings": [],
                   "val_used": None, "track_loads": {}, "manifest": man, "tracks": tracks, "exit_code": rc,
                   "isolation": isolation, "launcher_ready": False, "method_sha256": None,
                   "audit_error": f"{type(e).__name__}: {str(e)[:200]}",
                   "descendants_survived": sorted(survivors),
                   "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "schema": 1}
        try:
            safe = [r for r in records if isinstance(r, dict)]
            json.dumps(safe)
        except Exception:
            safe = []
        write_audit(adir, run_id, safe + violations, summary, overwrite=True)
        val_used = None
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"TRAIN_AUDITED method={a.method} status={status} codes={','.join(codes) or '-'} "
          f"val_used={val_used} isolation={isolation} run_id={run_id}")
    return 0 if rc == 0 else 4


def audit_start(adir, run_id):
    from . import audit
    audit.index_start(adir, run_id)


def write_audit(adir, run_id, records, summary, overwrite=False):
    """Harness parent only: `<run_id>.jsonl`, `<run_id>.json`, then the index entry that makes them trusted."""
    from . import audit
    mode = "w" if overwrite else "x"
    with open(adir / f"{run_id}.jsonl", mode) as f:
        for r in records:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    with open(adir / f"{run_id}.json", mode) as f:
        f.write(json.dumps(summary, sort_keys=True, indent=1) + "\n")
    audit.index_append(adir, run_id)                 # B2: only summaries listed here are trusted by the leaderboard


if __name__ == "__main__":
    sys.exit(main())
