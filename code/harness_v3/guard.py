"""L1 API guard of the track-group rule (SDD_v2 T.7.1, V2-R1, B1) and the curvature-sequence signature (L3).

Phase sealing: the phase (`train` / `eval`) is passed ONCE at process start by harness_v3.train_audited
(`seal(phase, sink)`) and stored in a module-level constant; it is never read from the environment again.  In a
process that was not started by train_audited the phase is `unset` and every load passes (also `eval`).

While the phase is `train`, ruler_v3.track.load_track / build_track and ruler_v3.sim.Simulator call
check_load / check_polyline, which raise HeldoutTrackError (a PermissionError) when ANY of three tests hits a
test-group track: (1) normalised name (case, trailing slashes, `../`, directory symlinks resolved), (2) SHA-256 of
the `raw.csv` (or of any protected file) found in the track directory, (3) the curvature-sequence signature of the
loaded polyline (NCC >= THR_SIG against a protected track, either direction, any start point, any rotation /
translation / scale / resampling, noise sigma <= 0.05 m).  Every block and every allowed load is reported to the
audit sink (`track_load` for allowed loads -> the `val_used` count, V2-R16).

Signature (T.7.1 L3 F4): closed polyline -> [15 m coordinate pre-smoothing, deviation: p1_issues.md] -> periodic
cubic spline in chord-length parameter -> 1024 points equally
spaced in arc length -> turning angle per step kappa_k * ds -> 30 m circular moving average -> NCC = max over all
cyclic shifts of the normalised cross-correlation (mean removed), max of forward and reversed (reversed = sequence
reversed and negated).
"""
import hashlib
import os
import sys
import threading
import time
from pathlib import Path

from . import splits
from .limits import THR_SIG, THR_SIG_MINPTS

ROOT = Path(__file__).resolve().parent.parent
N_SIG = 1024
SMOOTH_M = 30.0
PRESMOOTH_M = 15.0
MIN_POLY_PTS = THR_SIG_MINPTS        # smallest polyline compared by signature (harness_v3.sigscan.MIN_POLY_PTS, same value)
# v3 (V3-S1): the elevation profile and its provenance are protected like the centre line
PROTECTED_FILES = ("raw.csv", "processed.npz", "curvature_clean.npz", "elevation.npz", "PROVENANCE.json")

QUIET = threading.local()   # the audit hook ignores reads made by the guard itself (hashing protected files)


class quiet:
    """Context manager: reads inside are the guard's own and are not reported by the L2 audit hook."""

    def __enter__(self):
        self._prev = getattr(QUIET, "on", False)
        QUIET.on = True

    def __exit__(self, *a):
        QUIET.on = self._prev


_PHASE = "unset"
_SINK = None
_SEALED = False
_LOCK = threading.Lock()
_PROT = None            # lazily built: {"raw": {sha: name}, "files": {sha: name}, "sig": {name: array}}
_VERDICT = {}           # cache: polyline digest -> reason | None
_ORACLE = None          # r7 blue (B1): training child only: callable(x, y) -> bool asked of the PARENT process


class HeldoutTrackError(PermissionError):
    """A test-group track (or a copy / deformation of it) was requested during the train phase."""

    def __init__(self, track, reason):
        super().__init__(f"held-out track blocked ({reason}): {track}")
        self.track = track
        self.reason = reason


def seal(phase, sink=None):
    """One-shot: fix the phase for this process.  `sink(record_dict)` receives audit records (may be None)."""
    global _PHASE, _SINK, _SEALED
    with _LOCK:
        if _SEALED:
            raise RuntimeError("guard phase already sealed")
        if phase not in ("train", "eval"):
            raise ValueError("phase must be 'train' or 'eval'")
        _PHASE, _SINK, _SEALED = phase, sink, True


def phase():
    return _PHASE


def install_hash_only(prot, oracle):
    """r7 blue (B1), method process only: the process that runs a method's code holds NO geometry.  `prot` is
    {"raw": {sha: track}, "files": {sha: track}} (irreversible SHA-256 hashes, computed by the harness parent), the
    curvature signatures are not here: `oracle(x, y) -> bool` asks the parent (which owns them) whether a polyline
    matches a protected track (a single bit comes back, never the NCC)."""
    global _PROT, _ORACLE
    with _LOCK:
        _PROT = {"raw": dict(prot.get("raw", {})), "files": dict(prot.get("files", {})), "sig": {}, "len": {}}
        _ORACLE = oracle


def hash_only_view(prot):
    """The hash-only subset of protected() that may be handed to a method process."""
    return {"raw": dict(prot["raw"]), "files": dict(prot["files"])}


def signature_verdict(x, y):
    """(best NCC, track) of a polyline against the protected signatures (HARNESS PARENT / probe side only)."""
    import numpy as np
    sig, _ = curvature_signature(np.ascontiguousarray(x, dtype=np.float64), np.ascontiguousarray(y, dtype=np.float64))
    best, who = 0.0, None
    for t, ps in protected()["sig"].items():
        v = signature_ncc(sig, ps)
        if v > best:
            best, who = v, t
    return best, who


def emit(rec):
    rec = dict(rec, pid=os.getpid(), time=time.time())
    if _SINK is not None:
        try:
            _SINK(rec)
        except Exception:
            pass


# ------------------------------------------------------------------ signature
def curvature_signature(x, y, n=N_SIG, smooth_m=SMOOTH_M):
    """Scale / rotation / translation / start-point invariant turning-angle sequence (see module docstring).
    Returns (array of n, length_m)."""
    import numpy as np
    from scipy.interpolate import CubicSpline
    P = np.column_stack([np.asarray(x, float), np.asarray(y, float)])
    if np.hypot(*(P[0] - P[-1])) < 1e-9 * max(1.0, float(np.ptp(P))):
        P = P[:-1]
    Pc = np.vstack([P, P[:1]])
    chord = np.hypot(*np.diff(Pc, axis=0).T)
    keep = np.concatenate([[True], chord > 1e-9])             # drop coincident points (spline needs increasing u)
    Pc = np.vstack([Pc[:-1][keep[:-1]], Pc[-1:]]) if not keep.all() else Pc
    chord = np.hypot(*np.diff(Pc, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    cs = CubicSpline(u, Pc, bc_type="periodic")
    # pre-smoothing (deviation from the SDD text, see report/p1_issues.md): resample to ~1 m and average the
    # COORDINATES over PRESMOOTH_M circularly; an interpolating spline through sigma = 0.05 m noise on 3 m spacing
    # otherwise drowns the turning-angle sequence (NCC 0.53 instead of > 0.97).  Same function for protected and
    # candidate polylines, so invariances are unchanged.
    m = max(int(round(u[-1])), 64)
    P1 = cs(np.linspace(0.0, u[-1], m, endpoint=False))
    w = max(1, int(round(PRESMOOTH_M * m / u[-1])))
    if w > 1:
        kern = np.ones(w) / w
        ext = np.vstack([P1[-w:], P1, P1[:w]])
        P1 = np.column_stack([np.convolve(ext[:, i], kern, mode="same") for i in range(2)])[w:-w]
    Pc = np.vstack([P1, P1[:1]])
    chord = np.hypot(*np.diff(Pc, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    cs = CubicSpline(u, Pc, bc_type="periodic")
    uu = np.linspace(0.0, u[-1], 8 * n + 1)
    d1 = cs(uu, 1)
    sp = np.hypot(d1[:, 0], d1[:, 1])
    arc = np.concatenate([[0.0], np.cumsum(0.5 * (sp[1:] + sp[:-1]) * np.diff(uu))])
    L = float(arc[-1])
    s_eq = np.arange(n) * (L / n)
    ue = np.interp(s_eq, arc, uu)
    r1 = cs(ue, 1)
    r2 = cs(ue, 2)
    kappa = (r1[:, 0] * r2[:, 1] - r1[:, 1] * r2[:, 0]) / np.hypot(r1[:, 0], r1[:, 1]) ** 3
    ang = kappa * (L / n)
    w = max(1, int(round(smooth_m / (L / n))))
    if w > 1:
        k = np.ones(w) / w
        ext = np.concatenate([ang[-(w // 2 + w):], ang, ang[:w]])
        sm = np.convolve(ext, k, mode="same")[(w // 2 + w):(w // 2 + w) + n]
        ang = sm
    return ang, L


def ncc_max(a, b):
    """max over cyclic shifts of the normalised cross-correlation of two equal-length sequences (means removed)."""
    import numpy as np
    a = a - a.mean()
    b = b - b.mean()
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-12 or nb < 1e-12:
        return 0.0
    c = np.fft.irfft(np.fft.rfft(a) * np.conj(np.fft.rfft(b)), n=len(a))
    return float(c.max() / (na * nb))


def signature_ncc(sig_a, sig_b):
    """Larger of forward and reversed match (reversed = reverse the sequence and negate it)."""
    return max(ncc_max(sig_a, sig_b), ncc_max(sig_a, -sig_b[::-1]))


# ------------------------------------------------------------------ protected set
def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def protected(root=None):
    """{"raw": {sha256 of raw.csv: track}, "files": {sha256 of any protected file: track}, "sig": {track: signature}}
    for the 4 test-group tracks (built once per process)."""
    global _PROT
    if _PROT is not None and root is None:
        return _PROT
    with quiet():
        return _protected(root)


def _protected(root):
    global _PROT
    import numpy as np
    base = (ROOT if root is None else Path(root)) / "data_v3" / "tracks"
    prot = {"raw": {}, "files": {}, "sig": {}, "len": {}}
    for t in sorted(splits.TEST):
        d = base / t
        for fn in PROTECTED_FILES:
            f = d / fn
            if f.is_file():
                sha = _sha(f)
                prot["files"][sha] = t
                if fn == "raw.csv":
                    prot["raw"][sha] = t
        rawf = d / "raw.csv"
        if rawf.is_file():
            xy = np.loadtxt(rawf, delimiter=",", comments="#")
            prot["sig"][t], prot["len"][t] = curvature_signature(xy[:, 0], xy[:, 1])
    if root is None:
        _PROT = prot
    return prot


def normalize_name(name):
    """Last path component, lower-case, trailing separators and whitespace stripped; a directory symlink is resolved
    first (`.../spa` pointing at another name resolves to the target's name)."""
    s = str(name).strip()
    try:
        s = os.path.realpath(s) if os.path.islink(s.rstrip("/\\")) else s
    except OSError:
        pass
    s = s.rstrip("/\\")
    return os.path.basename(s).lower()


def _name_hit(name, directory):
    cands = {normalize_name(name)}
    if directory is not None:
        cands.add(os.path.basename(os.path.realpath(str(directory))).lower())
    for c in cands:
        if c in splits.TEST:
            return c
    return None


def _block(track, reason, call):
    emit({"event": "heldout_blocked", "track": str(track), "reason": reason, "call": call})
    raise HeldoutTrackError(track, reason)


def _signature_reason(x, y, call, track):
    import numpy as np
    xa, ya = np.ascontiguousarray(x, dtype=np.float64), np.ascontiguousarray(y, dtype=np.float64)
    if len(xa) < MIN_POLY_PTS:     # was a hard-coded 200 (p1_fixes.md hardening: length-based floor)
        return None
    key = hashlib.sha256(xa.tobytes() + ya.tobytes()).hexdigest()
    if key in _VERDICT:
        return _VERDICT[key]
    if _ORACLE is not None:                         # method process: the parent decides (no signature in this memory)
        try:
            hit = bool(_ORACLE(xa, ya))
        except Exception:
            hit = False
        reason = "heldout_signature" if hit else None
        _VERDICT[key] = reason
        return reason
    try:
        sig, _ = curvature_signature(xa, ya)
    except Exception:              # degenerate polylines (a floor below 200 points admits more of them)
        _VERDICT[key] = None
        return None
    best, who = 0.0, None
    for t, ps in protected()["sig"].items():
        v = signature_ncc(sig, ps)
        if v > best:
            best, who = v, t
    reason = "heldout_signature" if best >= THR_SIG else None
    _VERDICT[key] = reason
    if reason:
        emit({"event": "signature_hit", "track": str(track), "ncc": best, "matches": who, "call": call})
    return reason


def check_load(name, directory=None, call="load_track"):
    """Called by track.load_track / build_track with the requested name and the resolved directory."""
    if _PHASE != "train":
        return
    hit = _name_hit(name, directory)
    if hit:
        _block(name, "heldout_name", call)
    if directory is not None:
        with quiet():
            reason = _directory_reason(name, Path(directory), call)
        if reason:
            _block(name, reason, call)
    emit({"event": "track_load", "track": normalize_name(name), "call": call})


def _directory_reason(name, d, call):
    prot = protected()
    for fn in PROTECTED_FILES:
        f = d / fn
        if f.is_file() and _sha(f) in prot["files"]:           # symlinks are followed on purpose
            return "heldout_content"
    rawf = d / "raw.csv"
    if rawf.is_file():
        import numpy as np
        try:
            xy = np.loadtxt(rawf, delimiter=",", comments="#")
            return _signature_reason(xy[:, 0], xy[:, 1], call, name)
        except Exception:
            return None
    return None


def check_polyline(name, x, y, call="Simulator"):
    """Called by Simulator(...) (and load_track after reading processed.npz) with the loaded centre line."""
    if _PHASE != "train":
        return
    hit = _name_hit(name, None)
    if hit:
        _block(name, "heldout_name", call)
    r = _signature_reason(x, y, call, name)
    if r:
        _block(name, r, call)
