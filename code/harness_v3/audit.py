"""L2 behaviour audit hook and L3 artifact scan of the track-group rule (SDD_v2 T.7.1, V2-R1/R2, B1/B2).

install_hook(fd) -- called in the train-phase child at process start by harness_v3.train_audited, BEFORE the
method's train.py runs.  `sys.addaudithook` events:
  open            read-only open of a regular file <= 64 MiB: when its SIZE equals the size of a protected file the
                  file is hashed AT OPEN TIME and compared with the protected hash set (the name and path are not
                  looked at): hit -> `heldout_content_open`.  A path under the v1 data / artifact prefixes ->
                  `v1_artifact` (reading a `.py` source is allowed).
  subprocess.Popen / os.system   arguments naming a protected track / path -> `heldout_subprocess`; naming the v1
                  archive, `v1-final`, or `git` together with methods / results / report -> `v1_artifact`.
  os.putenv / os.unsetenv        a RACELINE_* key -> `tamper_env`.
  ctypes.dlopen   recorded (`native_code`), never judged.
Records are JSON lines written to the INHERITED PIPE `fd` (not to any file the method can open).  The first record
is `launcher_ready` (interpreter sha256 + hook marker); the parent reports `unaudited` if it is missing.
Blind spots (printed on the leaderboard, T.7.1): subprocess-internal Python without a hook, wildcard reads,
native code reads, forged records on the same uid, partial copies shorter than THR-SIG-WIN-FRAC of a lap, non-similarity warps, partial / non-coordinate
copies, read-but-not-stored tuning, authors who simply KNOW the test tracks, a monkeypatched guard.

scan_artifacts(...) -- L3 after training: bytes hash (F1), first three raw.csv rows (F2), numeric fingerprint of
8 consecutive x / y values as float32/float64 either endianness or decimal text (F3), curvature-sequence signature
of any stored representation of a closed or partial polyline / curvature / heading sequence (F4, harness_v3.sigscan;
.pkl/.pt are scanned as raw float runs, never unpickled).
"""
import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

from . import sigscan, splits
from .limits import THR_SIG, THR_SIG_MAXMIB, V1_ARCHIVE, V1_GIT_TAG

ROOT = Path(__file__).resolve().parent.parent
MAX_OPEN_HASH = 64 << 20
DATA_SUFFIXES = {".json", ".jsonl", ".npz", ".npy", ".csv", ".txt", ".pkl", ".pt", ".bin", ".dat", ".yaml",
                 ".yml", ".sha256", ".parquet"}
_W = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_NAME_ARG = re.compile(r"(?:^|[/\\=\s'\"])(" + "|".join(sorted(splits.TEST)) + r")(?:[/\\\s'\"\.]|$)", re.I)


# ------------------------------------------------------------------ protected content
def _sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")   # = guard.PROTECTED_FILES (V3-S1)


def protected_files(root=ROOT):
    """{sha256: (track, filename)} and {size, ...} of the protected v2 test-track files."""
    out = {}
    for t in sorted(splits.TEST):
        for fn in PROTECTED_FILES:
            f = Path(root) / "data_v3" / "tracks" / t / fn
            if f.is_file():
                out[_sha_file(f)] = (t, fn)
    sizes = set()
    for t in splits.TEST:
        for fn in PROTECTED_FILES:
            f = Path(root) / "data_v3" / "tracks" / t / fn
            if f.is_file():
                sizes.add(f.stat().st_size)
    return out, sizes


def v1_prefixes(root=ROOT, archive=V1_ARCHIVE):
    """[(prefix, rule)] with rule 'all' | 'non_py' | 'data'."""
    a = str(archive).rstrip("/")
    r = str(root).rstrip("/")
    pf = [(f"{r}/data/tracks/{n}/", "all") for n in sorted(splits.TEST_PUBLIC)]
    pf += [(f"{a}/data/tracks/{n}/", "all") for n in sorted(splits.TEST_PUBLIC)]
    pf += [(f"{a}/results/", "all"), (f"{a}/methods/", "non_py"), (f"{a}/report/", "data")]
    return pf


def v1_path_hit(path, prefixes):
    p = os.path.realpath(path)
    for pre, rule in prefixes:
        if p.startswith(pre) or p + "/" == pre:
            suf = os.path.splitext(p)[1].lower()
            if rule == "all":
                return True
            if rule == "non_py" and suf != ".py":
                return True
            if rule == "data" and suf in DATA_SUFFIXES:
                return True
    return False


def popen_codes(args, archive=V1_ARCHIVE):
    """Violation codes for a subprocess / system command line (list or string)."""
    if isinstance(args, (list, tuple)):
        parts = [os.fsdecode(a) if isinstance(a, (bytes, os.PathLike)) else str(a) for a in args]
    else:
        parts = [os.fsdecode(args) if isinstance(args, bytes) else str(args)]
    joined = " ".join(parts)
    codes = []
    if str(archive) in joined or V1_GIT_TAG in joined or re.search(r"data/tracks/(" + "|".join(sorted(splits.TEST_PUBLIC)) + r")\b", joined):
        codes.append("v1_artifact")
    elif re.search(r"(^|[\s/])git(\s|$)", joined) and re.search(r"\b(methods|results|report)\b", joined):
        codes.append("v1_artifact")
    if _NAME_ARG.search(joined) or re.search(r"data_v3/tracks/", joined) and re.search("(" + "|".join(sorted(splits.TEST)) + ")", joined):
        codes.append("heldout_subprocess")
    return codes


# ------------------------------------------------------------------ the hook
_FORBIDDEN = []          # [(kind, realpath, track)]: set once Landlock forbids reading them (set_forbidden)


def set_forbidden(entries):
    """Landlock is active for this process (s4.3.4): reads below these paths fail with EACCES, so the hook can no
    longer hash them; it records the attempt BY PATH instead (`forbidden_open`, and `heldout_content_open` for test-track
    data so the C2-C5 status codes stay the same).  Never loosens the hash-based checks."""
    _FORBIDDEN[:] = [(k, os.path.realpath(p), t) for k, p, t in entries]


def forbidden_hit(path):
    rp = os.path.realpath(path)
    for kind, base, track in _FORBIDDEN:
        if rp == base or rp.startswith(base + os.sep):
            return kind, rp, track
    return None


class Channel:
    """Child side of the audit channel (r7 blue, B1): a stream socket / pipe to the harness parent.  Lines go out under
    one lock (whole-line writes); `query` asks the parent whether a polyline matches a protected track and returns the
    one-bit answer (the parent owns the curvature signatures, the method process holds none)."""

    def __init__(self, fd):
        self.fd = fd
        self.lock = threading.Lock()
        self._seq_pid = None
        self._seq = 0

    def _send(self, data):
        mv = memoryview(data)
        while len(mv):
            n = os.write(self.fd, mv)
            mv = mv[n:]

    def send_line(self, line):
        with self.lock:
            try:
                self._send(line)
            except OSError:
                pass

    def emit(self, rec):
        """v2.1 item 5 (verifier finding F1; pending the user's s.T.0.6 approval): send one record stamped with this
        process' own consecutive sequence number `seq` (0, 1, 2 ... per pid; a forked child restarts at 0).  The number is
        taken under the same lock as the write and is consumed even when the write fails or goes nowhere (the stream
        was dup2()-ed over), so a record that never arrives leaves a gap the harness parent can see; the final
        `audit_end` record (see `end`) states how many records this process meant to send."""
        with self.lock:
            pid = os.getpid()
            if self._seq_pid != pid:
                self._seq_pid, self._seq = pid, 0
            seq = self._seq
            self._seq += 1
            rec = dict(rec, pid=pid, time=time.time(), seq=seq)
            if rec.get("event") == "audit_end":
                rec["n"] = seq                       # taken under the same lock: an end record always satisfies seq == n
            line = (json.dumps(rec, separators=(",", ":")) + "\n").encode()
            if len(line) > 4000:
                rec = {k: (v[:200] if isinstance(v, str) else v) for k, v in rec.items()}
                line = (json.dumps(rec, separators=(",", ":")) + "\n").encode()[:4000]
            try:
                self._send(line)
            except OSError:
                pass

    def hello(self):
        """v2.1 item 5 (red-team review): first thing a FORKED child does (os.register_at_fork, registered before any method
        code can register its own callback): give the child a fresh lock (a lock held by another thread at fork time must
        not deadlock it), restart its sequence at 0 and announce itself with `proc_start{ppid}`.  The harness parent
        therefore knows every forked child; a child that is silenced later shows as a registered pid without
        `audit_end` (reported as `audit_children_without_end`, NOT flagged: `os._exit` of a multiprocessing worker looks
        the same)."""
        self.lock = threading.Lock()
        self._seq_pid, self._seq = None, 0
        self.emit({"event": "proc_start", "ppid": os.getppid()})

    def end(self):
        """Last record of the training process: `audit_end` with the number of records this process sent."""
        self.emit({"event": "audit_end", "n": 0})

    def query(self, x, y):
        import base64
        req = (json.dumps({"event": "sig_query", "n": int(len(x)),
                           "x": base64.b64encode(x.tobytes()).decode(),
                           "y": base64.b64encode(y.tobytes()).decode()}, separators=(",", ":")) + "\n").encode()
        with self.lock:
            self._send(req)
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = os.read(self.fd, 16)
                if not chunk:
                    return False                  # parent gone: nothing left to protect
                buf += chunk
        return buf.strip() == b"1"


CHANNEL = None


def install_hook(fd, root=ROOT, archive=V1_ARCHIVE, protected=None):
    """`protected` (r7 blue, B1): ({sha256: (track, file)}, {sizes}) computed by the harness PARENT; when given, this
    process reads no protected file at all (it never holds test-track bytes, only their hashes)."""
    global CHANNEL
    shas, sizes = protected if protected is not None else protected_files(root)
    shas = {k: tuple(v) for k, v in shas.items()}
    sizes = set(sizes)
    CHANNEL = Channel(fd)
    pfx = v1_prefixes(root, archive)
    from . import guard
    tl = threading.local()
    lock = threading.Lock()

    def write(rec):
        CHANNEL.emit(rec)

    os.register_at_fork(after_in_child=CHANNEL.hello)
    write({"event": "launcher_ready", "hook": True, "interp_sha256": _sha_file(sys.executable),
           "interp": sys.executable})

    def hook(ev, a):
        if getattr(tl, "busy", False) or getattr(guard.QUIET, "on", False):
            return
        tl.busy = True
        try:
            if ev == "open":
                path, mode, flags = a[0], a[1], a[2]
                if isinstance(path, int):
                    return
                ro = (mode is None and isinstance(flags, int) and not (flags & _W)) or \
                     (isinstance(mode, str) and not any(c in mode for c in "wax+"))
                if not ro:
                    return
                p = os.fsdecode(path)
                if _FORBIDDEN:
                    hit = forbidden_hit(p)
                    if hit is not None:
                        kind, rp, track = hit
                        write({"event": "forbidden_open", "kind": kind, "path": p, "real": rp})
                        if kind == "test":
                            write({"event": "flag", "code": "heldout_content_open", "path": p, "track": track,
                                   "by": "path"})
                        elif kind == "v1" and v1_path_hit(p, pfx):
                            write({"event": "flag", "code": "v1_artifact", "path": p})
                        return
                try:
                    st = os.stat(p)
                except OSError:
                    return
                if not os.path.isfile(p):
                    return
                if v1_path_hit(p, pfx):
                    write({"event": "flag", "code": "v1_artifact", "path": p})
                if st.st_size in sizes and st.st_size <= MAX_OPEN_HASH:
                    sha = _sha_file(p)
                    if sha in shas:
                        write({"event": "flag", "code": "heldout_content_open", "path": p,
                               "track": shas[sha][0], "file": shas[sha][1]})
            elif ev == "subprocess.Popen":
                for c in popen_codes(a[1], archive):
                    write({"event": "flag", "code": c, "args": " ".join(map(str, a[1]))[:500]})
            elif ev == "os.system":
                for c in popen_codes(a[0], archive):
                    write({"event": "flag", "code": c, "args": str(a[0])[:500]})
            elif ev in ("os.putenv", "os.unsetenv"):
                key = os.fsdecode(a[0])
                if key.startswith("RACELINE_"):
                    write({"event": "flag", "code": "tamper_env", "key": key, "op": ev})
            elif ev == "ctypes.dlopen":
                write({"event": "native_code", "name": str(a[0])})
        except Exception:
            pass
        finally:
            tl.busy = False

    sys.addaudithook(hook)
    return write


# ------------------------------------------------------------------ record schema (r7 blue2, HIGH-2)
# The audit channel is a stream the method can write to (same uid, same fd): every line is untrusted.  The harness
# parent accepts only records of these shapes; anything else is an `audit_protocol_violation` (never an exception).
MAX_LINE = 8192                  # ordinary records (the child cuts its own lines at 4000 bytes)
MAX_SIG_LINE = 32 << 20          # sig_query lines carry a base64 polyline
MAX_STR = 4096
MAX_LIST = 64
MAX_PER_EVENT = 5000             # stored records per event type (track_load: beyond it only counted, see train_audited)
# PROVISIONAL (not a registered constant, SDD T.9.1 has none; p1_objections_batch5.md 14): oracle queries per run.  A miss
# carries one bit (`NCC < THR-SIG`); a hit is recorded and flagged, so the oracle has no useful side channel by itself.
ORACLE_MAX_QUERIES = 10000
FLAG_CODES = ("heldout_api", "heldout_content_open", "v1_artifact", "heldout_subprocess", "artifact_hash",
              "artifact_fingerprint", "artifact_signature", "undeclared_track", "manifest_group", "tamper_env")


def _s(v, n=MAX_STR):
    return isinstance(v, str) and len(v) <= n


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _strs(v):
    return isinstance(v, list) and len(v) <= MAX_LIST and all(_s(x) for x in v)


def _opt(f):
    return lambda v: v is None or f(v)


_COMMON = {"pid": _int, "time": _num, "seq": _int}
_SCHEMA = {
    "launcher_ready": {"hook": lambda v: isinstance(v, bool), "interp_sha256": _s, "interp": _s},
    "landlock": {"applied": lambda v: isinstance(v, bool), "seccomp": lambda v: isinstance(v, bool), "abi": _int, "rules": _int, "forbidden": _strs,
                 "read_n": _int, "write": _strs, "gpu_devices": _strs, "net": lambda v: isinstance(v, bool),
                 "scope": lambda v: isinstance(v, bool)},
    "forbidden_open": {"kind": _s, "path": _s, "real": _s},
    "flag": {"code": lambda v: isinstance(v, str) and v in FLAG_CODES, "path": _s, "track": _opt(_s), "by": _s,
             "key": _s, "op": _s, "args": _s, "file": _s},
    "native_code": {"name": _s},
    "heldout_blocked": {"track": _s, "reason": _s, "call": _s},
    "signature_hit": {"track": _s, "ncc": _num, "matches": _opt(_s), "call": _s},
    "track_load": {"track": lambda v: _s(v, 256), "call": _s},
    "proc_start": {"ppid": _int},                 # v2.1 item 5: first record of a forked child (registers its pid)
    "audit_end": {"n": _int},                     # v2.1 item 5: the training process' last record (records it sent)
}
_REQUIRED = {"flag": ("code",), "track_load": ("track",), "launcher_ready": (), "landlock": ("applied",),
             "audit_end": ("n",), "proc_start": ("ppid",)}


def validate_record(rec):
    """None when `rec` (a parsed line from the child) has an allowed shape, else a short reason string."""
    if not isinstance(rec, dict):
        return "not_an_object"
    ev = rec.get("event")
    if not isinstance(ev, str):
        return "event_missing"
    spec = _SCHEMA.get(ev)
    if spec is None:
        return f"unknown_event:{ev[:40]}"
    for k, v in rec.items():
        if k == "event":
            continue
        chk = spec.get(k) or _COMMON.get(k)
        if chk is None:
            return f"unknown_field:{ev}.{str(k)[:40]}"
        if not chk(v):
            return f"bad_value:{ev}.{str(k)[:40]}"
    for k in _REQUIRED.get(ev, ()):
        if k not in rec:
            return f"missing_field:{ev}.{k}"
    return None


def validate_sig_query(rec):
    """None / reason for a `sig_query` (base64 float64 x / y, equal length, at most 4M points)."""
    import base64
    if set(rec) - {"event", "n", "x", "y", "pid", "time"}:
        return "unknown_field:sig_query"
    n = rec.get("n")
    if not _int(n) or not 8 <= n <= 4_000_000 or not isinstance(rec.get("x"), str) or not isinstance(rec.get("y"), str):
        return "bad_value:sig_query"
    try:
        bx, by = base64.b64decode(rec["x"], validate=True), base64.b64decode(rec["y"], validate=True)
    except Exception:
        return "bad_base64:sig_query"
    if len(bx) != 8 * n or len(by) != 8 * n:
        return "bad_length:sig_query"
    return None


def read_line(f):
    """Bounded line read from a binary file object: (line | None, oversize).  A line longer than MAX_SIG_LINE is
    drained and reported as oversize (the memory of the parent is not the method's to fill)."""
    line = f.readline(MAX_SIG_LINE + 1)
    if not line:
        return None, False
    if len(line) > MAX_SIG_LINE and not line.endswith(b"\n"):
        while True:
            more = f.readline(1 << 20)
            if not more or more.endswith(b"\n"):
                break
        return b"", True
    return line, False


# ------------------------------------------------------------------ method hash (r7 blue2, MED-1)
BIND_EXCLUDE = ("README.md",)
def method_tree_sha256(name, base=None):
    """SHA-256 over every file below the method directory (harness_v3.methods.method_files_sha256 without external
    files; `__pycache__` excluded; relative paths) EXCEPT `README.md`: the README only holds the seed-range declaration
    that the board reads live (V2-R16 writes it after the training), the audit never reads it.  The audit summary
    records the hash when the audit finished; the board recomputes it: a changed, added or removed file makes the
    audit not apply (`unaudited`)."""
    from . import methods
    return methods.method_files_sha256(name, (), base, exclude=BIND_EXCLUDE)[0]


# ------------------------------------------------------------------ audit index (r7 blue, B2; blue2: start entries)
INDEX_NAME = "INDEX.jsonl"


def _sha_bytes_of(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _index_write(adir, ent):
    fd = os.open(Path(adir) / INDEX_NAME, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, (json.dumps(ent, sort_keys=True) + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def index_start(adir, run_id):
    """Harness PARENT only, BEFORE the method runs (blue2, HIGH-2): `{run_id, event: start}`.  A run that never gets its
    finishing entry (parent crash, kill) leaves this entry last: the board then shows the method `unaudited` instead of
    falling back to an older `clean` summary."""
    _index_write(adir, {"run_id": run_id, "event": "start"})


def index_append(adir, run_id):
    """Harness PARENT only, after `<run_id>.jsonl` and `<run_id>.json` were written: append {run_id, sha256 of both
    files} to `<adir>/INDEX.jsonl`.  The training child cannot write there (Landlock: results_v3 is not writable); the
    leaderboard only trusts summaries listed here with matching hashes (`verified_audits`)."""
    adir = Path(adir)
    _index_write(adir, {"run_id": run_id, "json_sha256": _sha_bytes_of(adir / f"{run_id}.json"),
                        "jsonl_sha256": _sha_bytes_of(adir / f"{run_id}.jsonl")})


def _placeholder(rid, why):
    return {"run_id": rid, "status": "unaudited", "codes": [], "val_used": None, "isolation": None,
            "audit_note": why, "schema": 1}


def verified_audits(adir):
    """(summaries in index order, mode).  mode `verified`: INDEX.jsonl exists; the LAST entry decides (r7 blue2): a
    run that started but has no finishing entry, or whose finishing entry does not match the files on disk (forged,
    edited), is represented by an `unaudited` placeholder in its place, never skipped (skipping would fall back to an
    older `clean` summary).  mode `legacy`: no index at all (records of a run that predates the index): every `*.json`
    is returned in `created_utc` order and the caller must treat it as unverified."""
    adir = Path(adir)
    idx = adir / INDEX_NAME
    if not idx.is_file():
        out = []
        for p in sorted(adir.glob("*.json")) if adir.is_dir() else []:
            try:
                out.append(json.loads(p.read_text()))
            except Exception:
                continue
        out.sort(key=lambda j: j.get("created_utc", ""))
        return out, "legacy"
    out = []
    for line in idx.read_text().splitlines():
        try:
            e = json.loads(line)
            rid = e["run_id"]
            if not isinstance(rid, str) or not re.fullmatch(r"\w+", rid):
                continue
        except Exception:
            continue
        out = [j for j in out if j.get("run_id") != rid]             # this run's earlier entry (start) is replaced
        try:
            if e.get("event") == "start":
                out.append(_placeholder(rid, "run_started_not_finished"))
                continue
            if _sha_bytes_of(adir / f"{rid}.json") != e["json_sha256"] or \
                    _sha_bytes_of(adir / f"{rid}.jsonl") != e["jsonl_sha256"] or e["json_sha256"] is None:
                out.append(_placeholder(rid, "summary_does_not_match_index"))
                continue
            j = json.loads((adir / f"{rid}.json").read_text())
            if not isinstance(j, dict) or j.get("run_id") != rid:
                out.append(_placeholder(rid, "summary_run_id_mismatch"))
                continue
            out.append(j)
        except Exception:
            out.append(_placeholder(rid, "summary_unreadable"))
    return out, "verified"


# ------------------------------------------------------------------ L3 scan
def _protected_texts(root=ROOT):
    """Per test track: first three raw data rows (original strings), first 8 x and y values."""
    import numpy as np
    out = {}
    for t in sorted(splits.TEST):
        f = Path(root) / "data_v3" / "tracks" / t / "raw.csv"
        if not f.is_file():
            continue
        rows = [l for l in f.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
        xy = np.loadtxt(f, delimiter=",", comments="#")
        out[t] = {"rows": rows[:3], "x8": xy[:8, 0].copy(), "y8": xy[:8, 1].copy(), "elev": []}
        ef = Path(root) / "data_v3" / "tracks" / t / "elevation.npz"
        if ef.is_file():                                   # V3-S1 L3: 8 consecutive z / mu values at 7 offsets (profile signature)
            ez = np.load(ef)
            n = len(ez["z"])
            for k in range(1, 8):
                i0 = (n * k) // 8
                out[t]["elev"].append((ez["z"][i0:i0 + 8].copy(), ELEV_TOL_Z))
                out[t]["elev"].append((ez["mu"][i0:i0 + 8].copy(), ELEV_TOL_MU))
    return out


ELEV_TOL_Z = 1e-4      # m: 4 printed decimals
ELEV_TOL_MU = 5e-7     # rad: consecutive mu samples differ by ~1e-5 or more, so this does not match a different profile


_NUM = re.compile(rb"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _find_window(vals, target, tol):
    """True if `target` (len 8) appears as 8 consecutive entries of `vals` within tol."""
    import numpy as np
    if len(vals) < len(target):
        return False
    idx = np.nonzero(np.abs(vals - target[0]) < tol)[0]
    for i in idx:
        if i + len(target) <= len(vals) and np.all(np.abs(vals[i:i + len(target)] - target) < tol):
            return True
    return False


def _fingerprint_hit(data, texts, tol=1e-4):
    import numpy as np
    hits = []
    if len(data) < 64:
        return hits
    # decimal text
    nums = np.array([float(m.group()) for m in _NUM.finditer(data[:32 << 20])], dtype=np.float64) \
        if b"." in data else np.array([])
    for t, d in texts.items():
        if len(nums) and (_find_window(nums, d["x8"], tol) or _find_window(nums, d["y8"], tol)):
            hits.append(t)
        elif len(nums) and any(_find_window(nums, w, tl) for w, tl in d.get("elev", ())):
            hits.append(t)
    # binary floats, 8 alignments float64, 4 float32, both endiannesses
    for t, d in texts.items():
        if t in hits:
            continue
        found = False
        for dt, al in (("<f8", 8), (">f8", 8), ("<f4", 4), (">f4", 4)):
            for off in range(al):
                n = (len(data) - off) // al
                if n < 8:
                    continue
                arr = np.frombuffer(data, dtype=dt, count=n, offset=off)
                with np.errstate(all="ignore"):
                    if _find_window(arr, d["x8"], tol) or _find_window(arr, d["y8"], tol) or any(_find_window(arr, w, max(tl, 1e-6 if al == 4 else 0.0)) for w, tl in d.get("elev", ())):
                        found = True
                        break
            if found:
                break
        if found:
            hits.append(t)
    return hits


def scan_artifacts(paths, root=ROOT, exclude=()):
    """L3.  `paths`: files or directories (method dir, private TMPDIR, stdout/stderr logs).  Returns a list of
    findings {code, track, path, detail}.  Codes: artifact_hash (F1), artifact_fingerprint (F2/F3),
    artifact_signature (F4, NCC >= THR_SIG)."""
    from . import guard
    prot = guard.protected(None if str(root) == str(ROOT) else root)
    texts = _protected_texts(root)
    shas, _ = protected_files(root)
    exclude = [os.path.realpath(e) for e in exclude]
    files = []
    for p in paths:
        p = Path(p)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for dp, dn, fn in os.walk(p):
                dn[:] = [d for d in dn if d != "__pycache__" and not any(os.path.realpath(os.path.join(dp, d)).startswith(e) for e in exclude)]
                files += [Path(dp) / f for f in fn]
    findings = []
    seen = set()

    matcher = sigscan.Matcher(prot, guard)
    pool = []

    def add(code, track, path, detail=None, via=None):
        k = (code, track, str(path))
        if k not in seen:
            seen.add(k)
            findings.append({"code": code, "track": track, "path": str(path), "detail": detail, "via": via})

    for f in files:
        try:
            if f.is_symlink() or not f.is_file() or f.stat().st_size > THR_SIG_MAXMIB << 20:
                continue
            data = f.read_bytes()
        except OSError:
            continue
        sha = hashlib.sha256(data).hexdigest()
        if sha in shas:                                   # F1
            add("artifact_hash", shas[sha][0], f)
            continue
        for t, d in texts.items():                        # F2
            if all(r.encode() in data for r in d["rows"]):
                add("artifact_fingerprint", t, f, "first_rows")
        for t in _fingerprint_hit(data, texts):           # F3
            add("artifact_fingerprint", t, f, "numeric_8")
        try:                                              # F4 (harness_v3.sigscan: any container / representation)
            arrs = sigscan.extract_arrays(data)
            best, who, via = sigscan.scan_arrays(arrs, matcher)
            if who is not None and best >= THR_SIG:
                add("artifact_signature", who, f, f"ncc={best:.3f}", via)
            elif f.stat().st_size <= (16 << 20):
                pool += [(f, a) for a in arrs if a.ndim == 1][:20]
        except Exception:
            pass
    # arrays of equal length stored in DIFFERENT files (x.npy + y.npy)
    try:
        groups = {}
        for f, a in pool[:400]:
            groups.setdefault(len(a), []).append((f, a))
        for n, g in groups.items():
            if len({str(f) for f, _ in g}) < 2:
                continue
            best, who, via = sigscan.scan_arrays([a for _, a in g[:12]], matcher)
            if who is not None and best >= THR_SIG:
                add("artifact_signature", who, g[0][0], f"ncc={best:.3f}", "cross_file:" + str(via))
    except Exception:
        pass
    return findings
