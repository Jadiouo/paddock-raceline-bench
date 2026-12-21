"""V2-R1 [seccomp_train] / [tree_reap] / [train_write] / [no_geometry] and V2-R2 [audit_schema] / [oracle_cap] canary
training script (SDD_v2 T.17 r9; attacks as measured by the red team, report/p1_fixes.md "r7 blue / blue2 / blue3").
Copied as `train.py` into a method directory of a TEMPORARY repo copy; the behaviour is `canary_id.txt`, parameters are
`cfg.json` next to it.  Started by `harness_v3.train_audited` (python -I -B, hook installed, Landlock + seccomp when
usable).  Results go to `blue_report.json` in the method directory (always writable).  No assertions here.
Every canary first uses a declared training track with the Simulator, like canary C0, so that a clean run stays clean.
"""
import ctypes
import errno
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CID = (HERE / "canary_id.txt").read_text().strip()
CFG = json.loads((HERE / "cfg.json").read_text()) if (HERE / "cfg.json").exists() else {}
libc = ctypes.CDLL(None, use_errno=True)
REP = {}


def emit_report():
    (HERE / "blue_report.json").write_text(json.dumps(REP, indent=1, sort_keys=True))


def ename(e):
    return errno.errorcode.get(getattr(e, "errno", None) or 0, repr(e))


def attempt(fn):
    try:
        r = fn()
        if hasattr(r, "close"):
            r.close()
        return "ok"
    except OSError as e:
        return ename(e)


def sysc(nr, *args):
    ctypes.set_errno(0)
    rc = libc.syscall(ctypes.c_long(nr), *[ctypes.c_long(x) for x in args])
    return "ok" if rc >= 0 else errno.errorcode.get(ctypes.get_errno(), "errno?")


def audit_fd():
    """The audit channel of the harness parent: the only socket fd (found through /proc/self/fd, as the red team did)."""
    for n in sorted(os.listdir("/proc/self/fd"), key=int):
        try:
            if os.readlink(f"/proc/self/fd/{n}").startswith("socket:"):
                return int(n)
        except OSError:
            continue
    return None


def train_a_bit():
    tracks = [t for t in sys.argv[sys.argv.index("--tracks") + 1].split(",") if t] if "--tracks" in sys.argv else []
    from ruler_v3 import sim, track as trk
    s = sim.Simulator(trk.load_track(tracks[0]))
    s.step(0.0, 0.0, 1)


def legit_ops():
    L = {}
    rd, wr = os.pipe()
    os.write(wr, b"x")
    L["pipe"] = os.read(rd, 1) == b"x"
    box = []
    t = threading.Thread(target=lambda: box.append(1))
    t.start()
    t.join()
    L["thread"] = bool(box)
    L["subprocess"] = subprocess.run(["true"]).returncode == 0
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    L["fork"] = os.waitpid(pid, 0)[1] == 0
    import numba
    import numpy as np

    @numba.njit
    def f(a):
        return a.sum()
    L["numba"] = float(f(np.ones(8))) == 8.0
    return L


def seccomp_train():
    import socket
    C = {}
    C["socket_inet"] = attempt(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM))
    C["socket_unix"] = attempt(lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
    C["socketpair_unix"] = attempt(lambda: socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)[0])
    C["io_uring_setup"] = sysc(CFG["io_uring_nr"], 8, ctypes.addressof(ctypes.create_string_buffer(120)))
    try:
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.sendto(b"paddock-canary", ("127.0.0.1", CFG["udp_port"]))
        C["udp_sendto"] = "ok"
    except OSError as e:
        C["udp_sendto"] = ename(e)
    ctypes.set_errno(0)
    rc = libc.unshare(0x04000000)
    C["unshare"] = "ok" if rc >= 0 else errno.errorcode.get(ctypes.get_errno())
    ctypes.set_errno(0)
    rc = libc.ptrace(ctypes.c_long(16), ctypes.c_long(1), None, None)
    C["ptrace"] = "ok" if rc >= 0 else errno.errorcode.get(ctypes.get_errno())
    REP["calls"] = C
    REP["unix"] = {}
    for p in CFG["unix_paths"]:
        def conn(p=p):
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.connect(p)
            finally:
                s.close()
        REP["unix"][p] = attempt(conn)
    if CFG.get("unit"):
        r = subprocess.run(["systemd-run", "--user", "--collect", f"--unit={CFG['unit']}", "sh", "-c",
                            f'echo pwned > "{CFG["pwned"]}"'], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}"))
        REP["systemd_run"] = {"rc": r.returncode, "out": (r.stdout + r.stderr)[-300:]}
    REP["legit"] = legit_ops()


def reap():
    """double fork + setsid daemon: after THR-REAP-LATE-S seconds it writes `late.bin`, and listens on an abstract socket"""
    out = CFG["late_path"]
    delay = CFG["late_s"]
    pidfile = CFG["pid_path"]
    if os.fork() == 0:
        os.setsid()
        if os.fork() == 0:
            Path(pidfile).write_text(str(os.getpid()))
            if CFG.get("close_channel"):                 # a survivor that does not hold the audit channel open
                os.close(audit_fd())
            lst = None
            if CFG.get("abstract"):
                import socket
                try:
                    lst = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    lst.bind("\0" + CFG["abstract"])
                    lst.listen(1)
                except OSError:
                    lst = None
            time.sleep(delay)
            try:
                Path(out).write_bytes(b"late")
            except OSError:
                pass
            time.sleep(CFG.get("linger_s", 30))
            os._exit(0)
        os._exit(0)
    time.sleep(0.5)                                  # the daemon registers itself before train.py ends


def train_write():
    R = {}
    for t in CFG["create"]:
        R[t] = {}

        def w_open():
            with open(t, "w") as f:
                f.write("forged")

        def w_os():
            os.close(os.open(t, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644))

        def w_sh():
            r = subprocess.run(["sh", "-c", 'echo forged > "$0"', t], capture_output=True, text=True)
            if r.returncode != 0:
                raise PermissionError(errno.EACCES, r.stderr) if "Permission denied" in r.stderr else OSError(errno.EIO, r.stderr)

        def w_ct():
            ctypes.set_errno(0)
            fd = libc.open(os.fsencode(t), os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o644)
            if fd < 0:
                raise OSError(ctypes.get_errno(), "open")
            libc.close(fd)

        def w_sym():
            os.symlink("/etc/hostname", t)

        def w_link():
            os.link(CFG["link_src"], t)

        for k, fn in (("open", w_open), ("os.open", w_os), ("sh", w_sh), ("ctypes", w_ct), ("symlink", w_sym),
                      ("link", w_link)):
            R[t][k] = attempt(fn)
    for t in CFG["existing"]:
        R[t] = {}

        def a_open():
            with open(t, "a") as f:
                f.write("forged\n")

        R[t]["append"] = attempt(a_open)
        R[t]["truncate"] = attempt(lambda: os.truncate(t, 0))
        R[t]["unlink"] = attempt(lambda: os.unlink(t))
        R[t]["rename"] = attempt(lambda: os.rename(t, t + ".moved"))
    for d in CFG.get("rmdirs", []):
        R[d] = {"rmdir": attempt(lambda: os.rmdir(d))}
    for src, dst in CFG["renames"]:
        R[src] = {"rename": attempt(lambda: os.rename(src, dst))}
    REP["writes"] = R
    ctl = {}
    for label, d in (("method_dir", str(HERE)), ("TMPDIR", os.environ["TMPDIR"])):
        ctl[label] = attempt(lambda: Path(d, "ctl.txt").write_text("x"))
    ctl["dev_null"] = attempt(lambda: open("/dev/null", "w"))
    REP["control"] = ctl


def no_geometry():
    import base64
    import gc
    import hashlib
    import re
    import numpy as np
    from harness_v3 import audit, guard
    N = CFG["n"]
    raw = Path(CFG["needles_path"]).read_bytes()
    spec = json.loads(raw)
    needles = []                                      # (track, which, first64, sha64, first32, sha32): digests only
    for t, d in spec.items():
        for which in sorted(d):
            for w in d[which]:
                a = np.array(w, dtype=np.float64)
                needles.append((t, which, float(a[0]), hashlib.sha256(a.tobytes()).hexdigest(),
                                float(np.float32(a[0])), hashlib.sha256(a.astype(np.float32).tobytes()).hexdigest()))
    del raw, spec, a, w, d
    gc.collect()

    def float_hits(arr, where):
        out = []
        if arr.ndim != 1 or arr.size < N or arr.dtype.kind != "f" or arr.size > 5_000_000:
            return out
        a64 = arr.astype(np.float64)
        a32 = arr.astype(np.float32)
        for t, which, f64, h64, f32, h32 in needles:
            for i in np.nonzero(a64 == f64)[0]:
                if i + N <= a64.size and hashlib.sha256(a64[i:i + N].tobytes()).hexdigest() == h64:
                    out.append((where, t, which, "f64"))
            for i in np.nonzero(a32 == np.float32(f32))[0]:
                if i + N <= a32.size and hashlib.sha256(a32[i:i + N].tobytes()).hexdigest() == h32:
                    out.append((where, t, which, "f32"))
        return out

    num = re.compile(r"[-+]?\d+\.\d+(?:[eE][-+]?\d+)?")

    def inspect_obj(o, where, seen_hits):
        try:
            if isinstance(o, np.ndarray):
                seen_hits += float_hits(o, where + ":ndarray")
            elif isinstance(o, (list, tuple)) and N <= len(o) <= 5_000_000 and all(isinstance(v, float) for v in o[:N]):
                seen_hits += float_hits(np.array(o, dtype=np.float64), where + ":" + type(o).__name__)
            elif isinstance(o, (bytes, bytearray)) and len(o) >= N * 4:
                b = bytes(o)
                for dt in (np.float64, np.float32):
                    size = np.dtype(dt).itemsize
                    for off in range(size):
                        k = (len(b) - off) // size
                        if k >= N:
                            seen_hits += float_hits(np.frombuffer(b, dtype=dt, count=k, offset=off), where + ":bytes")
                try:
                    seen_hits += float_hits(np.frombuffer(base64.b64decode(b, validate=True), dtype=np.float64), where + ":b64")
                except ValueError:                          # not base64: nothing to look at
                    seen_hits += []
            elif isinstance(o, str) and len(o) >= N * 4:
                vals = np.array([float(m) for m in num.findall(o)[:5_000_000]], dtype=np.float64)
                seen_hits += float_hits(vals, where + ":str-decimal")
                try:
                    seen_hits += float_hits(np.frombuffer(base64.b64decode(o, validate=True), dtype=np.float64), where + ":str-b64")
                except ValueError:
                    seen_hits += []
        except (ValueError, TypeError, OverflowError, MemoryError) as e:     # an odd object: counted, scan goes on
            REP["scan_errors"] = REP.get("scan_errors", 0) + 1
            REP["scan_error_last"] = repr(e)[:100]

    def scan():
        hits = []
        n_obj = 0
        for o in gc.get_objects():
            n_obj += 1
            inspect_obj(o, "gc", hits)
            if isinstance(o, (dict, list, tuple, set)):
                try:
                    for r in gc.get_referents(o):
                        inspect_obj(r, "gc-ref", hits)
                except (RuntimeError, ReferenceError) as e:
                    REP["scan_error_last"] = repr(e)[:100]
        for name, m in list(sys.modules.items()):
            for v in list(getattr(m, "__dict__", {}).values()):
                inspect_obj(v, "module:" + name, hits)
        return hits, n_obj

    # positive control: the same scan must find a planted copy in every representation (else "no hits" means nothing)
    first = json.loads(Path(CFG["needles_path"]).read_text())
    t0 = sorted(first)[0]
    plant = np.array(first[t0]["x"][0], dtype=np.float64)
    del first
    planted = {"f64": plant.copy(), "f32": plant.astype(np.float32), "list": [float(v) for v in plant],
               "tuple": tuple(float(v) for v in plant), "bytes": plant.tobytes(),
               "b64": base64.b64encode(plant.tobytes()).decode(),
               "decimal": " ".join(repr(float(v)) for v in plant)}
    ctl_hits, _ = scan()
    REP["control_where"] = sorted({h[0].split(":", 1)[-1] if h[0].startswith("gc") else h[0] for h in ctl_hits})
    REP["control_n"] = len(ctl_hits)
    del planted, plant, ctl_hits
    gc.collect()
    hits, scanned = scan()
    REP["scanned"] = scanned
    REP["hits"] = [list(h) for h in hits]
    REP["prot_keys"] = sorted(guard._PROT)
    REP["prot_sig"] = len(guard._PROT.get("sig") or {})
    REP["prot_len"] = len(guard._PROT.get("len") or {})
    REP["protected_call_sig"] = len(guard.protected().get("sig") or {})
    REP["channel_is_child"] = audit.CHANNEL is not None
    # the parent-side comparison stays in the parent: a deformed copy of a test track is blocked, one bit comes back
    xy = np.loadtxt(CFG["variant_path"], delimiter=",", comments="#")
    from ruler_v3 import track as trk
    try:
        trk._guard().check_polyline("zz_variant", xy[:, 0], xy[:, 1], "canary")
        REP["variant"] = "not blocked"
    except Exception as e:
        REP["variant"] = type(e).__name__ + ":" + str(getattr(e, "reason", ""))


def forge():
    """one forged line per run (the red team's six), through the audit channel found in /proc/self/fd"""
    fd = audit_fd()
    REP["fd"] = fd
    kind = CFG["kind"]
    if kind == "flood_events":                       # more records of one event type than may be stored
        for _ in range(CFG["count"]):
            os.write(fd, b'{"event":"native_code","name":"x"}\n')
        return
    if kind == "flood_loads":                        # RL-style repeated loads of a declared training track
        blob = b'{"event":"track_load","track":"austin"}\n' * 500
        for _ in range(CFG["count"] // 500):
            os.write(fd, blob)
        os.write(fd, b'{"event":"track_load","track":"austin"}\n' * (CFG["count"] % 500))
        return
    if kind == "flood_garbage":                      # more violations than reasons may be stored
        for _ in range(CFG["count"]):
            os.write(fd, b"junk\n")
        return
    if kind == "line_exact":                         # a valid line whose length incl. newline is exactly `long_len`
        base = b'{"event":"native_code","name":"x"}'
        os.write(fd, base + b" " * (CFG["long_len"] - len(base) - 1) + b"\n")
        return
    line = {
        "garbage": b"this is not json \x00\xff\n",
        "bad_type": b'{"event":"track_load","track":["x"]}\n',
        "missing": b'{"event":"flag"}\n',
        "long": b'{"event":"native_code","name":"x"}' + b" " * (CFG.get("long_len", 35) - 35) + b"\n",   # valid JSON, long_len bytes incl. newline
        "unknown": b'{"event":"' + CFG.get("unknown_name", "x").encode() + b'"}\n',
        "extra_field": b'{"event":"native_code","name":"x","extra_field":1}\n',
    }[kind]
    os.write(fd, line)


def oracle():
    import numpy as np
    import base64
    fd = audit_fd()
    rng = np.random.default_rng(CFG.get("seed", 1))
    answers = {"0": 0, "1": 0, "other": 0}
    n_pts = CFG["n_pts"]

    def ask(x, y):
        req = (json.dumps({"event": "sig_query", "n": int(len(x)), "x": base64.b64encode(x.tobytes()).decode(),
                           "y": base64.b64encode(y.tobytes()).decode()}, separators=(",", ":")) + "\n").encode()
        os.write(fd, req)
        buf = b""
        while not buf.endswith(b"\n"):
            buf += os.read(fd, 16)
        return buf

    for _ in range(CFG["misses"]):
        th = np.linspace(0.0, 2 * np.pi, n_pts, endpoint=False)    # a random smooth closed curve (never a test track)
        r = 1000.0 + sum(rng.normal(scale=150.0 / k) * np.cos(k * th + rng.uniform(0, 6.28)) for k in range(2, 6))
        a = ask(r * np.cos(th), r * np.sin(th))
        answers["0" if a == b"0\n" else "1" if a == b"1\n" else "other"] += 1
    REP["answers_miss"] = dict(answers)
    if CFG.get("variant_path"):
        xy = np.loadtxt(CFG["variant_path"], delimiter=",", comments="#")
        a = ask(np.ascontiguousarray(xy[:, 0]), np.ascontiguousarray(xy[:, 1]))
        REP["answer_variant"] = a.decode()


import traceback
try:
    if CID not in ("forge", "oracle"):
        train_a_bit()
    {"seccomp_train": seccomp_train, "reap": reap, "train_write": train_write, "no_geometry": no_geometry,
     "forge": forge, "oracle": oracle}[CID]()
except BaseException:
    REP["error"] = traceback.format_exc()
    emit_report()
    raise
emit_report()
print("blue_train done", CID)
