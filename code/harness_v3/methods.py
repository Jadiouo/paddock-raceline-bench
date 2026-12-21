"""Method directories (SDD_v2 s6.6, T.7.1, V2-R3, V2-R10(g), V2-R16): manifest validation, the README seed ranges
and the method hash `method_files_sha256`.  Pure helpers, no ruler_v3 imports."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METHODS_DIR = ROOT / "methods_v2"
MANIFEST_KEYS = ("mode", "train_tracks", "selection_tracks", "uses_offmodel_ranges")
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
SCOPE_DIRS = ("ruler_v3", "params_v3", "data_v3", "harness_v3")
# opened-file prefixes that are never "external" (system / interpreter); the repo scope dirs and .venv are
# excluded by path below.
_SYSTEM_PREFIXES = ("/usr/", "/lib/", "/lib64/", "/etc/", "/proc/", "/sys/", "/dev/", "/bin/", "/sbin/", "/opt/")


def method_dir(name, base=None):
    return (METHODS_DIR if base is None else Path(base)) / name


def load_manifest(name, base=None):
    """(manifest dict | None, error | None).  Missing file -> (None, 'manifest_missing')."""
    f = method_dir(name, base) / "MANIFEST.json"
    if not f.is_file():
        return None, "manifest_missing"
    try:
        m = json.loads(f.read_text())
    except Exception:
        return None, "manifest_invalid"
    if not isinstance(m, dict):
        return None, "manifest_invalid"
    return m, None


def validate_manifest(m, groups=None):
    """Return None if acceptable for train_audited, else the reason code (exit code 6 in the caller), V2-R3:
    manifest_invalid (a key missing / wrong type), mode_unsupported (mode != generalist),
    manifest_heldout (a test-group track in train_tracks or selection_tracks), manifest_group (a validation-group
    track in train_tracks).  Order of the checks: invalid, mode, heldout, group."""
    from . import splits
    if not isinstance(m, dict) or any(k not in m for k in MANIFEST_KEYS):
        return "manifest_invalid"
    if (not isinstance(m["train_tracks"], list) or not isinstance(m["selection_tracks"], list)
            or not isinstance(m["uses_offmodel_ranges"], bool)
            or not all(isinstance(t, str) for t in m["train_tracks"] + m["selection_tracks"])):
        return "manifest_invalid"
    if m["mode"] != "generalist":
        return "mode_unsupported"
    for t in m["train_tracks"] + m["selection_tracks"]:
        if t.strip().lower() in splits.TEST:
            return "manifest_heldout"
    for t in m["train_tracks"]:
        if t.strip().lower() in splits.VAL:
            return "manifest_group"
    return None


_RANGE_RE = re.compile(r"^\s*(tuning_seeds|holdout_seeds)\s*:\s*\[\s*(-?\d+)\s*,\s*(-?\d+)\s*\]\s*$")


def seed_ranges(name, base=None):
    """README `## 已用種子範圍` section -> {'tuning': [(lo, hi)...], 'holdout': [...]} or None if the section is
    absent (V2-R16(b))."""
    f = method_dir(name, base) / "README.md"
    if not f.is_file():
        return None
    out = {"tuning": [], "holdout": []}
    inside = False
    found = False
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("#"):
            inside = line.strip().lstrip("#").strip() == "已用種子範圍"
            found = found or inside
            continue
        if inside:
            m = _RANGE_RE.match(line)
            if m:
                out["tuning" if m.group(1) == "tuning_seeds" else "holdout"].append((int(m.group(2)), int(m.group(3))))
    return out if found else None


def ranges_overlap(a, b):
    return any(lo1 <= hi2 and lo2 <= hi1 for lo1, hi1 in a for lo2, hi2 in b)


def _sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def external_files(paths, sandbox=None, root=ROOT):
    """From the files a generalist controller opened/imported (sandbox_launch audit lines), keep those that must
    enter the method hash: not in the RULER_V3 hash scope dirs, not .venv, not the interpreter / stdlib, not
    system paths, not inside the controller's own private sandbox dir (exact path)."""
    root = os.path.realpath(root)
    skip = [os.path.join(root, d) for d in SCOPE_DIRS] + [os.path.join(root, ".venv"), os.path.join(root, ".git")]
    skip += [os.path.realpath(sys.prefix), os.path.realpath(sys.base_prefix)]
    if sandbox:
        for sb in ([sandbox] if isinstance(sandbox, (str, os.PathLike)) else sandbox):
            skip.append(os.path.realpath(sb))
    out = []
    for p in sorted(set(paths)):
        rp = os.path.realpath(p)
        if rp.startswith(_SYSTEM_PREFIXES) or not os.path.isfile(rp):
            continue
        if any(rp == s or rp.startswith(s + os.sep) for s in skip):
            continue
        out.append(rp)
    return out


def method_files_sha256(name, extra_files=(), base=None, exclude=()):
    """sha256 over the sorted (path, file sha256) list of (i) everything under methods_v2/<name>/ (recursive,
    `__pycache__` excluded; relative paths) and (ii) `extra_files` (absolute paths of files outside the repo scope
    loaded by the evaluation-time controller).  `exclude`: relative paths (method-dir top level) left out; used only
    by the audit binding (`audit.method_tree_sha256`).  Returns (hex digest, external_file_list)."""
    d = method_dir(name, base)
    items = []
    if d.is_dir():
        for dp, dn, fn in os.walk(d):
            dn[:] = sorted(x for x in dn if x != "__pycache__")
            for f in sorted(fn):
                full = os.path.join(dp, f)
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                rel = os.path.relpath(full, d)
                if rel in exclude:
                    continue
                items.append((rel, _sha_file(full)))
    own = os.path.realpath(d)
    ext = []
    for p in sorted(set(os.path.realpath(x) for x in extra_files)):
        if p == own or p.startswith(own + os.sep) or not os.path.isfile(p):
            continue
        items.append(("EXTERNAL:" + p, _sha_file(p)))
        ext.append(p)
    items.sort(key=lambda t: t[0].encode())
    h = hashlib.sha256()
    for rel, sha in items:
        h.update(f"{rel}\0{sha}\n".encode())
    return h.hexdigest(), ext
