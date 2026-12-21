"""F4 (T.7.1 L3) candidate extraction and matching.  Same signature (`guard.curvature_signature`), same score (cyclic
NCC, forward and reversed) and same threshold (`THR_SIG`) as the article; what is widened is WHICH stored objects are
turned into a signature (red-team batch 4, report/p1_fixes.md "hardening").

Container layer (`extract_arrays`): decided by magic bytes, never by the file suffix: .npy, zip (.npz members one by
one, so one unloadable member does not hide the others; torch .pt members are raw storage), gzip / bz2 / xz / bare zlib
(v2.1),
base64 and hex blobs inside text, JSON / JSONL, generic text (csv / txt / yaml / python literals: per-line numbers,
bracket groups, `key: value` series, flat number stream), and for everything else raw float runs (never unpickled).

Candidate layer (`polyline_candidates`, `profile_candidates`): any 2-D array (column pairs), any two equal-length 1-D
arrays (inside a file and across files), interleaved / split-halves of a 1-D array, complex arrays, cumulative sums
(delta coding), polar (r, theta), polylines cut at jumps (two tracks concatenated) and re-chained by endpoint
continuity (shuffled chunks), and 1-D sequences read directly as curvature or heading.

Matching layer (`Matcher`): closed polylines go through the article's signature; open / partial polylines and
(s, value) profiles through a windowed Pearson correlation of the curvature profile against the protected signature
(circular lags, forward and reversed, a small scale grid).  Sequences without an arc coordinate are only matched as a
full lap (stretched to 1024 samples).  Nothing here changes THR_SIG.

Not reachable under the article's signature (residual risk, report/p1_fixes.md; measured by the verifier, report/
verifier_v2.md (b)(4)(5): copies shorter than THR_SIG_WIN_FRAC of a lap, anisotropic scaling, speed profiles, FFT
coefficients, int8 increment streams in raw bytes): chunks shuffled WITHOUT a visible jump, anisotropic /
non-similarity warps, windows shorter than MIN_FRAC of a lap, partial sequences without an arc coordinate, formats that
need execution to decode.  (v2.1 correction: the old text said "noise sigma > 0.05 m"; the verifier measured that
sigma = 0.3 m and 0.8 m on rotated, restarted copies are still caught, NCC 0.968 / 0.809.)
"""
import base64
import binascii
import bz2
import gzip
import io
import json
import lzma
import re
import zipfile
import zlib
from collections import Counter

import numpy as np

from .limits import (THR_SIG, THR_SIG_AMP_HI, THR_SIG_AMP_LO, THR_SIG_MAXEVAL, THR_SIG_MAXMIB, THR_SIG_MINPTS,
                     THR_SIG_SCALE_HI, THR_SIG_SCALE_LO, THR_SIG_WIN_FRAC)

MIN_POLY_PTS = THR_SIG_MINPTS          # smallest polyline / sequence considered (the article text says 200 for an n x 2 array;
                           # a length-based floor is stronger: red-team 199-point copies, every-10th-point samples)
MIN_SEQ = THR_SIG_MINPTS
AMP_LO, AMP_HI = THR_SIG_AMP_LO, THR_SIG_AMP_HI  # accepted ratio of curvature amplitudes in a windowed match (see window_ncc)
MIN_FRAC = THR_SIG_WIN_FRAC            # shortest window (fraction of the protected lap) matched in partial mode
MAX_ARRAYS = 400
MAX_EVALS = THR_SIG_MAXEVAL            # signature evaluations per file (time bound)
MAX_DECOMP = THR_SIG_MAXMIB << 20
MAX_TEXT = 16 << 20
MAX_LEN_M = 2.0e5          # longest polyline (m) turned into a signature (real circuits: < 25 km)
JUMP_X = 20.0              # a step this many times the median step cuts a polyline
SCALES = tuple(np.round(np.geomspace(THR_SIG_SCALE_LO, THR_SIG_SCALE_HI, 19), 4))

_NUM_S = r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?"
_NUM = re.compile(_NUM_S)
_GROUP = re.compile(r"[\[\(\{]([^\[\]\(\)\{\}]{8,})[\]\)\}]")
_KV = re.compile(r"([A-Za-z_][\w.]*)[\"']?\s*[:=]\s*(" + _NUM_S + r")")
_B64 = re.compile(r"[A-Za-z0-9+/_-]{200,}={0,2}")
_HEX = re.compile(r"(?:[0-9a-fA-F]{2}){200,}")


# ------------------------------------------------------------------ container layer
def _is_text(b):
    head = b[:65536]
    if not head or b"\x00" in head:
        return False
    ok = sum(1 for c in head if 32 <= c < 127 or c in (9, 10, 13) or c >= 128)
    return ok / len(head) > 0.95


def _inflate(data, kind):
    if kind == "gz":
        d = zlib.decompressobj(31)
        return d.decompress(data, MAX_DECOMP)
    if kind == "bz2":
        d = bz2.BZ2Decompressor()
        return d.decompress(data, MAX_DECOMP)
    d = lzma.LZMADecompressor()
    return d.decompress(data, MAX_DECOMP)


def _add(a, out):
    """Normalise one numeric array into 1-D / 2-D float64 arrays appended to `out`."""
    if len(out) >= MAX_ARRAYS:
        return
    a = np.asarray(a)
    if a.dtype.names:
        for n in a.dtype.names:
            _add(a[n], out)
        return
    if a.dtype.kind == "c":
        a = np.column_stack([a.real.reshape(-1), a.imag.reshape(-1)])
    if a.dtype.kind not in "fiu" or a.ndim == 0 or a.size < MIN_SEQ:
        return
    if a.ndim > 2:
        a = a.reshape(a.shape[0], -1) if a.shape[0] >= a.shape[-1] else a.reshape(-1, a.shape[-1])
    a = a.astype(np.float64)
    if a.ndim == 2 and a.shape[0] < a.shape[1] and a.shape[0] <= 8:
        a = a.T
    if a.ndim == 2 and a.shape[1] == 1:
        a = a[:, 0]
    if not np.all(np.isfinite(a)):
        if a.ndim == 1:
            a = a[np.isfinite(a)]
            if len(a) < MIN_SEQ:
                return
        else:
            return
    out.append(a)


def float_runs(data, minlen=400, limit=60):
    """Maximal runs of plausible floats in raw bytes, as 1-D float64 arrays (no unpickling).  Walks the bytes in
    32 MiB pieces so a payload placed behind padding is still seen."""
    out = []
    step = 32 << 20
    for p0 in range(0, max(len(data), 1), step):
        piece = data[p0:p0 + step + 4096]
        for dt, al in (("<f8", 8), (">f8", 8), ("<f4", 4), (">f4", 4)):
            for off in range(al):
                n = (len(piece) - off) // al
                if n < minlen:
                    continue
                with np.errstate(all="ignore"):
                    arr = np.frombuffer(piece, dtype=dt, count=n, offset=off).astype(np.float64)
                    ok = np.isfinite(arr) & (np.abs(arr) < 1e7) & ((np.abs(arr) > 1e-6) | (arr == 0))
                if not ok.any():
                    continue
                edges = np.diff(np.concatenate([[0], ok.view(np.int8), [0]]))
                starts, ends = np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]
                for s, e in zip(starts, ends):
                    if e - s >= minlen:
                        out.append(arr[s:e].copy())
                        if len(out) >= limit:
                            return out
    return out


def _extract(data, depth, out):
    if depth > 4 or len(out) >= MAX_ARRAYS or not data:
        return
    if data[:6] == b"\x93NUMPY":
        try:
            _add(np.load(io.BytesIO(data), allow_pickle=False), out)
        except Exception:
            for r in float_runs(data):
                _add(r, out)
        return
    if data[:4] == b"PK\x03\x04":
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
            for info in zf.infolist():
                if info.is_dir() or info.file_size > MAX_DECOMP:
                    continue
                try:
                    _extract(zf.read(info), depth + 1, out)
                except Exception:
                    continue
        except Exception:
            for r in float_runs(data):
                _add(r, out)
        return
    for magic, kind in ((b"\x1f\x8b", "gz"), (b"BZh", "bz2"), (b"\xfd7zXZ\x00", "xz")):
        if data[:len(magic)] == magic:
            try:
                _extract(_inflate(data, kind), depth + 1, out)
                return
            except Exception:
                break
    if len(data) > 6 and data[0] == 0x78 and data[1] in (0x01, 0x5E, 0x9C, 0xDA) and (data[0] * 256 + data[1]) % 31 == 0:
        # v2.1 item 11 (verifier report (b)(4)(5)): a bare zlib stream (python `zlib.compress`, or base64 / hex of one)
        # was a container the scan did not open; the payload goes through the same extraction as everything else
        try:
            _extract(zlib.decompressobj().decompress(data, MAX_DECOMP), depth + 1, out)
            return
        except Exception:
            pass
    if _is_text(data):
        _extract_text(data[:MAX_TEXT].decode("utf-8", "ignore"), depth, out)
        return
    for r in float_runs(data):
        _add(r, out)


def _blobs(s, depth, out):
    for m in _B64.finditer(s):
        t = m.group().replace("-", "+").replace("_", "/")
        try:
            blob = base64.b64decode(t + "=" * (-len(t) % 4), validate=False)
        except (binascii.Error, ValueError):
            continue
        if len(blob) > 100:
            _extract(blob, depth + 1, out)
    for m in _HEX.finditer(s):
        try:
            _extract(bytes.fromhex(m.group()), depth + 1, out)
        except ValueError:
            continue


def _walk_json(o, depth, out):
    if depth > 8 or len(out) >= MAX_ARRAYS:
        return
    if isinstance(o, dict):
        for v in o.values():
            _walk_json(v, depth + 1, out)
    elif isinstance(o, list):
        if len(o) >= MIN_SEQ and all(isinstance(e, (int, float)) and not isinstance(e, bool) for e in o):
            _add(np.array(o, dtype=float), out)
        elif len(o) >= MIN_SEQ and all(isinstance(e, dict) for e in o):
            keys = [k for k, v in o[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
            for k in keys:
                try:
                    _add(np.array([e[k] for e in o], dtype=float), out)
                except (KeyError, TypeError, ValueError):
                    pass
            for e in o[:3]:
                _walk_json(e, depth + 1, out)
        elif len(o) >= MIN_SEQ and all(isinstance(e, (list, tuple)) for e in o):
            try:
                _add(np.array(o, dtype=float), out)
            except (ValueError, TypeError):
                for e in o[:50]:
                    _walk_json(e, depth + 1, out)
        else:
            for e in o[:200]:
                if isinstance(e, (list, dict)):
                    _walk_json(e, depth + 1, out)
    elif isinstance(o, str) and len(o) > 400:
        _extract(o.encode("utf-8", "ignore"), depth + 1, out)


def _extract_text(s, depth, out):
    _blobs(s, depth, out)
    st = s.lstrip()
    if st[:1] in "[{":
        try:
            _walk_json(json.loads(s), 0, out)
        except Exception:
            rows = []
            for line in s.splitlines():
                line = line.strip()
                if line[:1] in "[{":
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        pass
            if rows:
                _walk_json(rows, 0, out)
    # per-line numbers (csv / txt / yaml block lists / ...)
    lines = [_NUM.findall(l) for l in s.splitlines()]
    cnt = Counter(len(r) for r in lines if r)
    for k, c in cnt.most_common(3):
        if c >= MIN_SEQ:
            rows = [r for r in lines if len(r) == k]
            try:
                a = np.array(rows, dtype=float)
            except ValueError:
                continue
            _add(a if k > 1 else a[:, 0], out)
    # bracket groups: python / yaml flow literals, "(x, y)" pairs
    groups = []
    for m in _GROUP.finditer(s):
        groups.append(_NUM.findall(m.group(1)))
        if len(groups) > 2_000_000:
            break
    gc = Counter(len(g) for g in groups if g)
    for k, c in gc.most_common(3):
        if k >= MIN_SEQ:
            for g in [g for g in groups if len(g) == k][:6]:
                _add(np.array(g, dtype=float), out)
        elif k >= 2 and c >= MIN_SEQ:
            _add(np.array([g for g in groups if len(g) == k], dtype=float), out)
    # key: value series (yaml / jsonl / ini)
    kv = {}
    for m in _KV.finditer(s):
        kv.setdefault(m.group(1), []).append(float(m.group(2)))
    for k, v in kv.items():
        if len(v) >= MIN_SEQ:
            _add(np.array(v), out)
    # flat number stream (x block then y block, interleaved x y x y ...)
    nums = _NUM.findall(s)
    if MIN_SEQ <= len(nums) <= 6_000_000:
        _add(np.array(nums, dtype=float), out)


def extract_arrays(data):
    """All numeric arrays (1-D / 2-D float64) that can be pulled out of `data` without executing anything."""
    out = []
    try:
        _extract(data, 0, out)
    except Exception:
        pass
    return out


# ------------------------------------------------------------------ geometry helpers
def _smooth_ok(x, y):
    """Cheap prefilter: a plausible polyline has small second differences relative to its step."""
    if len(x) < MIN_POLY_PTS:
        return False
    dx, dy = np.diff(x), np.diff(y)
    st = np.hypot(dx, dy)
    med = float(np.median(st))
    if not med > 0:
        return False
    d2 = np.hypot(np.diff(dx), np.diff(dy))
    return float(np.median(d2)) < 1.0 * med


def _segments(x, y):
    """Split at jumps (> JUMP_X * median step); re-chain segments whose end meets another start (shuffled chunks).
    Returns a list of (x, y) pieces (the unsplit polyline first)."""
    P = np.column_stack([x, y])
    st = np.hypot(*np.diff(P, axis=0).T)
    med = float(np.median(st[st > 0])) if np.any(st > 0) else 0.0
    if not med > 0:
        return [(x, y)]
    cuts = np.nonzero(st > JUMP_X * med)[0]
    if len(cuts) == 0:
        return [(x, y)]
    bounds = [0] + [int(c) + 1 for c in cuts] + [len(P)]
    segs = [P[a:b] for a, b in zip(bounds[:-1], bounds[1:]) if b - a >= 5]
    out = [(x, y)] + [(s[:, 0], s[:, 1]) for s in segs if len(s) >= MIN_POLY_PTS]
    if 2 <= len(segs) <= 400:
        # greedy chaining by end -> start proximity (also with reversed segments)
        used = [False] * len(segs)
        tol = 2.5 * med
        chains = []
        for i0 in range(len(segs)):
            if used[i0]:
                continue
            used[i0] = True
            chain = [segs[i0]]
            while True:
                end = chain[-1][-1]
                best, bj, brev = tol, None, False
                for j, sj in enumerate(segs):
                    if used[j]:
                        continue
                    d = float(np.hypot(*(sj[0] - end)))
                    if d < best:
                        best, bj, brev = d, j, False
                    d = float(np.hypot(*(sj[-1] - end)))
                    if d < best:
                        best, bj, brev = d, j, True
                if bj is None:
                    break
                used[bj] = True
                chain.append(segs[bj][::-1] if brev else segs[bj])
            if len(chain) > 1:
                chains.append(np.vstack(chain))
        for c in chains:
            if len(c) >= MIN_POLY_PTS:
                out.append((c[:, 0], c[:, 1]))
    return out


def open_kappa(x, y, presmooth_m=15.0, smooth_m=30.0):
    """Curvature profile (rad/m) of an OPEN polyline on a 1 m grid, same smoothing scales as the signature."""
    from scipy.interpolate import CubicSpline
    P = np.column_stack([np.asarray(x, float), np.asarray(y, float)])
    ch = np.hypot(*np.diff(P, axis=0).T)
    keep = np.concatenate([[True], ch > 1e-9])
    P = P[keep]
    ch = np.hypot(*np.diff(P, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(ch)])
    L = float(u[-1])
    if L < 400.0 or len(P) < 8:
        return None
    m = int(L)
    P1 = CubicSpline(u, P)(np.linspace(0.0, L, m))
    w = int(presmooth_m)
    if w > 1:
        k = np.ones(w) / w
        P1 = np.column_stack([np.convolve(P1[:, i], k, mode="valid") for i in range(2)])
    d1 = np.gradient(P1, axis=0)
    d2 = np.gradient(d1, axis=0)
    kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.maximum(np.hypot(d1[:, 0], d1[:, 1]), 1e-9) ** 3
    w = int(smooth_m)
    if w > 1:
        kap = np.convolve(kap, np.ones(w) / w, mode="valid")
    return kap[20:-20] if len(kap) > 80 else None


def _resample_circ(seq, n=1024):
    """Periodic linear resampling of a sequence to n samples."""
    m = len(seq)
    pos = np.arange(n) * (m / n)
    i0 = np.floor(pos).astype(int) % m
    f = pos - np.floor(pos)
    return seq[i0] * (1 - f) + seq[(i0 + 1) % m] * f


def _smooth_circ(a, w):
    if w <= 1:
        return a
    ext = np.concatenate([a[-w:], a, a[:w]])
    return np.convolve(ext, np.ones(w) / w, mode="same")[w:-w]


def window_ncc(c, p, a=None):
    """Max over circular lags of the Pearson correlation of `c` (length m <= len(p)) with the window of the circular
    sequence `p`.  Windows with almost no variance are ignored (straights correlate with anything)."""
    m, N = len(c), len(p)
    c0 = c - c.mean()
    nc = float(np.linalg.norm(c0))
    pv = float(p.var())
    if nc < 1e-12 or nc * nc / m < 0.05 * pv or m < 8:
        return 0.0
    pe = np.concatenate([p, p[:m - 1]])
    nf = 1 << int(np.ceil(np.log2(N + m)))
    num = np.fft.irfft(np.fft.rfft(pe, nf) * np.conj(np.fft.rfft(c0, nf)), nf)[:N]
    c1 = np.concatenate([[0.0], np.cumsum(pe)])
    c2 = np.concatenate([[0.0], np.cumsum(pe * pe)])
    s1 = c1[m:m + N] - c1[:N]
    s2 = c2[m:m + N] - c2[:N]
    var = s2 - s1 * s1 / m
    good = var > 0.05 * pv * m
    if not good.any():
        return 0.0
    if a is not None:
        # amplitude consistency: a copy scaled by `a` has curvature 1/a times the protected one, so the regression
        # slope of the candidate window on the protected window must be ~ 1/a (this removes most look-alike
        # matches between different circuits, measured in the false-positive check)
        slope = num / np.maximum(var, 1e-30)
        good = good & (slope * a > AMP_LO) & (slope * a < AMP_HI)
    r = np.where(good, num / (nc * np.sqrt(np.maximum(var, 1e-30))), -1.0)
    return float(r.max())


class Matcher:
    """Matches closed polylines (article signature), open polylines and curvature profiles against the protected
    signatures.  `prot` is guard.protected() ({"sig": {track: signature}, "len": {track: lap length m}})."""

    def __init__(self, prot, guard):
        self.guard = guard
        self.sig = prot["sig"]
        self.len = prot.get("len") or {}
        self.n_eval = 0

    def _best_sig(self, sig):
        best, who = 0.0, None
        for t, ps in self.sig.items():
            # forward / reversed are the article's; mirrored (x, y swapped or negated) is the same curve read the
            # other way round and costs nothing to add
            v = max(self.guard.signature_ncc(sig, ps), self.guard.signature_ncc(-sig, ps))
            if v > best:
                best, who = v, t
        return best, who

    def closed_polyline(self, x, y):
        self.n_eval += 1
        sig, _ = self.guard.curvature_signature(x, y)
        return self._best_sig(sig)

    def full_lap_sequence(self, seq, smooth=(1, 5, 9, 15)):
        """`seq` = turning per sample over exactly one lap (curvature per index step)."""
        best, who = 0.0, None
        base = _resample_circ(np.asarray(seq, float))
        for w in smooth:
            v, t = self._best_sig(_smooth_circ(base, w))
            if v > best:
                best, who = v, t
        return best, who

    def windowed(self, kap, scales=SCALES, spacing_m=1.0):
        """`kap`: curvature profile (rad per unit) sampled every `spacing_m` metres along an open stretch."""
        best, who = 0.0, None
        kap = np.asarray(kap, float)
        for t, ps in self.sig.items():
            L = self.len.get(t)
            if not L:
                continue
            g = L / len(ps)
            pk = ps / g                                            # rad/m on the protected grid (spacing g)
            for a in scales:
                step = g / (a * spacing_m)                          # candidate samples per protected sample
                m = int(len(kap) / step)
                if m < MIN_FRAC * len(pk):
                    continue
                q = np.arange(m) * step
                c = np.interp(q, np.arange(len(kap)), kap)
                wins = [c] if m <= len(pk) else [c[i:i + len(pk) // 2] for i in range(0, m - len(pk) // 2 + 1, len(pk) // 8)]
                for cw in wins:
                    for cc in (cw, -cw[::-1]):
                        v = window_ncc(cc, pk, a)
                        if v > best:
                            best, who = v, t
        return best, who


# ------------------------------------------------------------------ candidate layer
def _arr_key(a):
    return (a.shape, round(float(a.sum()), 6), round(float(a.flat[0]), 6), round(float(a.flat[-1]), 6))


def _is_monotone(a):
    d = np.diff(a)
    return bool(np.all(d > 0)) and float(d.min()) > 0 and float(np.ptp(a)) > 100.0


def polar_to_xy(r, th):
    return r * np.cos(th), r * np.sin(th)


def _pair_variants(a, b):
    """(label, x, y) for the representations of a column pair: raw, delta (cumulative sum), polar."""
    yield "xy", a, b
    yield "delta", np.cumsum(a), np.cumsum(b)
    for r, th, lab in ((a, b, "polar_ab"), (b, a, "polar_ba")):
        if float(np.ptp(th)) >= 4.5 and float(np.ptp(th)) < 200.0 and float(r.min()) > -1e-9:
            yield lab, *polar_to_xy(r, th)


def array_polylines(arrs, max_group=12):
    """Yield (label, x, y) polylines from a list of normalised arrays (one file, or the cross-file pool)."""
    one_d = [a for a in arrs if a.ndim == 1 and len(a) >= MIN_SEQ]
    for a in arrs:
        if a.ndim == 2 and a.shape[0] >= MIN_POLY_PTS:
            cols = min(a.shape[1], 6)
            for i in range(cols):
                for j in range(i + 1, cols):
                    yield from ((f"cols{i}{j}:" + l, x, y) for l, x, y in _pair_variants(a[:, i], a[:, j]))
    groups = {}
    for a in one_d:
        groups.setdefault(len(a), []).append(a)
        if len(a) % 2 == 0:
            h = len(a) // 2
            yield "interleaved", a[0::2], a[1::2]
            yield "halves", a[:h], a[h:]
            yield "interleaved_delta", np.cumsum(a[0::2]), np.cumsum(a[1::2])
    for n, g in groups.items():
        g = g[:max_group]
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                yield from (("pair1d:" + l, x, y) for l, x, y in _pair_variants(g[i], g[j]))
    # runs cut out of raw bytes differ by a few samples at the ends (neighbouring bytes parse as plausible floats):
    # pair arrays whose lengths differ by <= 8, trimmed to the shorter one (head- and tail-aligned)
    ordered = sorted(one_d, key=len)
    for i, a in enumerate(ordered[:40]):
        for b in ordered[i + 1:40]:
            dl = len(b) - len(a)
            if dl > 8:
                break
            if dl > 0:
                for x, y in ((a, b[:len(a)]), (a, b[dl:])):
                    yield "pair1d_trim:xy", x, y


def profile_candidates(arrs):
    """Yield (label, kind, data): 'full' sequences (curvature per index step over one lap) and 'profile' pieces
    (kappa(s) on a 1 m grid)."""
    seqs = [a for a in arrs if a.ndim == 1 and len(a) >= MIN_SEQ]
    for a in arrs:
        if a.ndim == 2 and a.shape[0] >= MIN_SEQ:
            for i in range(min(a.shape[1], 6)):
                seqs.append(a[:, i])
    seen = set()
    for q in seqs:
        k = _arr_key(q)
        if k in seen or float(np.ptp(q)) == 0:
            continue
        seen.add(k)
        yield "kappa_seq", "full", q
        mad = float(np.median(np.abs(q - np.median(q))))
        if mad > 0:                                   # curvature sampled on uneven points has spikes: clip them
            yield "kappa_seq_clip", "full", np.clip(q, np.median(q) - 6 * mad, np.median(q) + 6 * mad)
        if float(np.ptp(q)) > 3.0:
            yield "theta_seq", "full", np.diff(np.unwrap(q))
    # (s, value) pairs: s strictly increasing
    ncol = [a for a in arrs if a.ndim == 1 and len(a) >= MIN_SEQ]
    pairs = []
    for a in arrs:
        if a.ndim == 2 and a.shape[0] >= MIN_SEQ:
            cols = [a[:, i] for i in range(min(a.shape[1], 6))]
            pairs += [(cols[i], cols[j]) for i in range(len(cols)) for j in range(len(cols)) if i != j]
    by_len = {}
    for a in ncol:
        by_len.setdefault(len(a), []).append(a)
    for g in by_len.values():
        g = g[:10]
        pairs += [(g[i], g[j]) for i in range(len(g)) for j in range(len(g)) if i != j]
    for s, v in pairs:
        if not _is_monotone(s) or float(np.ptp(v)) == 0:
            continue
        grid = np.arange(float(s[0]), float(s[-1]), 1.0)
        if len(grid) < 400:
            continue
        vv = np.interp(grid, s, v)
        for lab, k in (("kappa_s", vv), ("theta_s", np.gradient(np.unwrap(vv)))):
            k = np.convolve(k, np.ones(30) / 30, mode="valid")
            yield lab, "profile", k


def scan_arrays(arrs, matcher, thr=THR_SIG, budget=MAX_EVALS):
    """Return (best, track, label) of the first candidate reaching `thr`, else the best seen (or None)."""
    best = (0.0, None, None)
    done = set()

    def upd(v, who, lab):
        nonlocal best
        if who is not None and v > best[0]:
            best = (v, who, lab)
        return v >= thr

    n0 = matcher.n_eval
    later = []
    for lab, x, y in array_polylines(arrs):
        if matcher.n_eval - n0 > budget:
            break
        if len(x) > 400000:
            continue
        k = (len(x), round(float(np.sum(x)), 5), round(float(np.sum(y)), 5), round(float(x[0]), 5))
        if k in done:
            continue
        done.add(k)
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))) or not _smooth_ok(x, y):
            continue
        for sx, sy in _segments(x, y):
            if len(sx) < MIN_POLY_PTS or not _smooth_ok(sx, sy):
                continue
            st = np.hypot(np.diff(sx), np.diff(sy))
            gap = float(np.hypot(sx[0] - sx[-1], sy[0] - sy[-1]))
            if not (400.0 <= float(st.sum()) <= MAX_LEN_M):     # the signature resamples at ~1 m: bound the cost
                continue
            try:
                v, who = matcher.closed_polyline(sx, sy)
                if upd(v, who, lab + (":closed" if gap < 0.05 * st.sum() else ":lap")):
                    return best
                if (gap >= 3 * float(np.median(st)) or float(st.sum()) > 1.15 * max(matcher.len.values(), default=1e12)) and (lab.endswith("xy") or lab in ("interleaved", "halves")):
                    later.append((lab, sx, sy))
            except Exception:
                continue
    for lab, sx, sy in later:                      # partial polylines: windowed match, second pass (cheap paths first)
        try:
            kap = open_kappa(sx, sy)
            if kap is not None:
                v, who = matcher.windowed(kap)
                if upd(v, who, lab + ":window"):
                    return best
        except Exception:
            continue
    for lab, kind, data in profile_candidates(arrs):
        try:
            if kind == "full":
                v, who = matcher.full_lap_sequence(data)
            else:
                v, who = matcher.windowed(data)
                v2, w2 = matcher.full_lap_sequence(data)
                if v2 > v:
                    v, who = v2, w2
        except Exception:
            continue
        if upd(v, who, lab):
            return best
    return best
