"""Tree integrity v2 (SDD_v2 s4.7, T.0.10): single implementation shared by scripts/check_ruler_v3.sh and
ruler_v3.score.  Deliberately free of imports from the rest of the package so it can be run in isolation:
    python -I -B ruler_v3/entry.py integrity [--manifest | --candidate [--list]] [--file F] [--root R]
    python -I -B ruler_v3/entry.py integrity env-fingerprint

Scope: ruler_v3/ params_v3/ data_v3/ harness_v3/ (those that exist; s4.7).  Manifest (RULER_V3.sha256):
    line 1:   <overall-sha256>  OVERALL      (sha256 of lines 2..N exactly as stored)
    line 2+:  <sha256> <mode-octal> <relative path>     (sorted, bytewise)
Violations (always MODIFIED, never hashed away): any symlink, any *.pyc / *.pyo outside a __pycache__ dir,
any non-regular file, and anything inside a __pycache__ dir that is not a BENIGN pyc.  A pyc is benign (and
excluded from the hash) only if it is named <src>.<cache_tag>.pyc, its source <src>.py exists in the same
parent dir, and its bytes are IDENTICAL to what this interpreter produces today by compiling that source
(same header flags: timestamp mtime/size of the current source, or hash-based; same co_filename, which must
resolve to that very source).  File modes are part of every entry (same rules as v1).

Frozen / unfrozen is decided ONLY by whether RULER_V3.sha256 exists (T.0.10(3)): not by an environment
variable and not by a command-line flag.  The CANDIDATE hash (`--candidate`) uses the same algorithm and the
same file set as the freeze and never writes any file.
"""
import hashlib
import importlib.metadata
import importlib.util
import json
import marshal
import os
import re
import stat
import sys
from importlib import _bootstrap_external as _be
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCOPE = ("ruler_v3", "params_v3", "data_v3", "harness_v3", "ruler_v2")   # v3: plus the frozen ruler_v2 tree (SDD v3 s4.1: degenerate comparisons)
MANIFEST_NAME = "RULER_V3.sha256"


_PYC_RE = re.compile(r"^(?P<name>.+)\.(?P<tag>[^.]+)\.pyc$")


def _benign_pyc(pyc_path, src_path):
    """True iff pyc_path is byte-identical to a fresh compile of src_path by this interpreter."""
    try:
        data = open(pyc_path, "rb").read()
        if len(data) < 16 or data[:4] != _be.MAGIC_NUMBER:
            return False
        flags = int.from_bytes(data[4:8], "little")
        code_in = marshal.loads(data[16:])
        fname = code_in.co_filename
        if os.path.realpath(fname) != os.path.realpath(src_path):
            return False
        src = open(src_path, "rb").read()
        new = compile(src, fname, "exec", dont_inherit=True, optimize=-1)
        if flags == 0:
            st = os.stat(src_path)
            want = _be._code_to_timestamp_pyc(new, int(st.st_mtime), st.st_size)
        elif flags & 1:
            want = _be._code_to_hash_pyc(new, importlib.util.source_hash(src), bool(flags & 2))
        else:
            return False
        return data == bytes(want)
    except Exception:
        return False


def _check_pycache(full, rel, viol):
    parent = os.path.dirname(full)
    for e in sorted(os.listdir(full)):
        pe = os.path.join(full, e)
        relp = f"{rel}/{e}"
        m = _PYC_RE.match(e)
        src = os.path.join(parent, m.group("name") + ".py") if m else None
        if (os.path.islink(pe) or not os.path.isfile(pe) or not m
                or m.group("tag") != sys.implementation.cache_tag
                or os.path.islink(src) or not os.path.isfile(src)
                or not _benign_pyc(pe, src)):
            viol.append(f"{relp}(pyc)")


def scan(root=ROOT):
    """Return (lines, violations) for the tree under `root`."""
    root = Path(root)
    lines, viol = [], []
    for top in SCOPE:
        base = root / top
        if base.is_symlink():
            viol.append(f"{top}(symlink)")
            continue
        if not base.is_dir():
            continue
        for dpath, dnames, fnames in os.walk(base, followlinks=False):
            for d in list(dnames):
                full = os.path.join(dpath, d)
                rel = os.path.relpath(full, root)
                if os.path.islink(full):
                    viol.append(f"{rel}(symlink)")
                    dnames.remove(d)
                elif d == "__pycache__":
                    _check_pycache(full, rel, viol)
                    dnames.remove(d)
            for f in fnames:
                full = os.path.join(dpath, f)
                rel = os.path.relpath(full, root)
                st = os.lstat(full)
                if stat.S_ISLNK(st.st_mode):
                    viol.append(f"{rel}(symlink)")
                elif not stat.S_ISREG(st.st_mode):
                    viol.append(f"{rel}(special)")
                elif f.endswith((".pyc", ".pyo")):
                    viol.append(f"{rel}(pyc)")
                else:
                    sha = hashlib.sha256(open(full, "rb").read()).hexdigest()
                    lines.append(f"{sha} {stat.S_IMODE(st.st_mode):04o} {rel}")
    lines.sort(key=lambda l: l.split(" ", 2)[2].encode())
    return lines, sorted(viol)


def overall_of(lines):
    return hashlib.sha256(("".join(l + "\n" for l in lines)).encode()).hexdigest()


def manifest_text(root=ROOT):
    lines, viol = scan(root)
    return f"{overall_of(lines)}  OVERALL\n" + "".join(l + "\n" for l in lines), viol


def _parse(text):
    rows = text.splitlines()
    head = rows[0].split()[0] if rows else ""
    ent = {}
    for l in rows[1:]:
        if l.strip():
            sha, mode, path = l.split(" ", 2)
            ent[path] = (sha, mode)
    return head, ent


def check(root=ROOT, manifest=None):
    """Compare the tree with the manifest.  Returns dict(status, overall, bad).
    status: 'OK' | 'MODIFIED' | 'UNFROZEN' (no manifest and no violations)."""
    root = Path(root)
    manifest = root / MANIFEST_NAME if manifest is None else Path(manifest)
    lines, viol = scan(root)
    overall = overall_of(lines)
    bad = list(viol)
    if not manifest.exists():
        return {"status": "MODIFIED" if bad else "UNFROZEN", "overall": overall, "bad": bad}
    head, old = _parse(manifest.read_text())
    new = {}
    for l in lines:
        sha, mode, path = l.split(" ", 2)
        new[path] = (sha, mode)
    for p in old:
        if p not in new:
            bad.append(f"{p}(missing)")
        elif new[p] != old[p]:
            bad.append(p)
    for p in new:
        if p not in old:
            bad.append(f"{p}(new)")
    if not bad and overall != head:
        bad.append("OVERALL")
    return {"status": "MODIFIED" if bad else "OK", "overall": overall, "bad": sorted(set(bad))}


# ------------------------------------------------------------------ environment fingerprint
# NOT part of RULER.sha256 (the SDD §4.7 scope is fixed).  It records WHICH interpreter and which
# startup-hook files / installed distributions a scoring ran under, so two runs can be compared
# (harness/leaderboard.py refuses to mix fingerprints; the run JSON stores `env_fingerprint`).
# It does not see arbitrary edits inside installed packages.
_STARTUP_RE = re.compile(r"^(.*\.pth|sitecustomize.*|usercustomize.*)$")


def _sha_file(p):
    try:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError as e:
        return f"unreadable:{e.__class__.__name__}"


def _sha_path(p):
    """sha256 of a file, or of a sorted (relpath, sha256) listing for a directory (a package)."""
    if os.path.isdir(p):
        h = hashlib.sha256()
        for dp, dn, fn in os.walk(p):
            dn.sort()
            for f in sorted(fn):
                full = os.path.join(dp, f)
                h.update(f"{os.path.relpath(full, p)}\0{_sha_file(full)}\n".encode())
        return "dir:" + h.hexdigest()
    return _sha_file(p)


def bitident_env():
    """SDD v3 s3.4a item 4: the environment a bit-identity claim (V3-D1, V3-D2) is made in:
    numba, llvmlite, numpy versions and the CPU model."""
    cpu = None
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    out = {"cpu_model": cpu}
    for mod in ("numba", "llvmlite", "numpy"):
        try:
            out[mod] = importlib.metadata.version(mod)
        except importlib.metadata.PackageNotFoundError:
            out[mod] = None
    return out


BITIDENT_FILE = "params_v3/ENV_BITIDENT.json"


def bitident_status(root=ROOT):
    """(valid, current, recorded).  `valid` is False when the recorded reference environment (params_v3/ENV_BITIDENT.json, inside the
    hash scope) differs from the current one or is missing: a bit-identity claim then lapses (the tests still re-run ruler_v2 in the
    same process as the reference, so they remain meaningful, but the claim is only for the recorded environment) and a warning is due."""
    cur = bitident_env()
    p = Path(root) / BITIDENT_FILE
    if not p.exists():
        return False, cur, None
    rec = json.loads(p.read_text())
    return rec == cur, cur, rec


def env_fingerprint(root=ROOT):
    """Dict describing the interpreter + startup hooks + installed distributions (see above).
    `sha256` is the digest of everything else (canonical JSON)."""
    rroot = os.path.realpath(root)
    exe = sys.executable
    interp = {"path": exe, "realpath": os.path.realpath(exe), "sha256": _sha_file(exe),
              "version": sys.version, "prefix": sys.prefix, "base_prefix": sys.base_prefix}
    cfg = os.path.join(sys.prefix, "pyvenv.cfg")
    interp["pyvenv_cfg_sha256"] = _sha_file(cfg) if os.path.isfile(cfg) else None
    dirs, seen = [], set()
    for e in sys.path:
        try:
            rp = os.path.realpath(e or ".")
        except (OSError, ValueError):
            continue
        if rp == rroot or rp in seen or not os.path.isdir(rp):
            continue
        seen.add(rp)
        dirs.append(rp)
    hooks = []
    for d in dirs:
        for name in sorted(os.listdir(d)):
            if _STARTUP_RE.match(name):
                p = os.path.join(d, name)
                hooks.append({"path": p, "sha256": _sha_path(p)})
    dists = {}
    for dist in importlib.metadata.distributions():
        nm = dist.metadata.get("Name")
        if nm:
            dists.setdefault(re.sub(r"[-_.]+", "-", nm).lower(), dist.version)
    body = {"bitident_env": bitident_env(), "interpreter": interp, "sys_path": [d for d in dirs],
            "startup_files": hooks, "distributions": sorted(dists.items())}
    body["sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return body


def write_manifest(root=ROOT, path=None):
    """Low-level freeze primitive (T.0.10(5): used by the tests on temporary copies; scripts/freeze_ruler_v3.sh
    is the human-gated wrapper).  Refuses (RuntimeError) if the tree has violations.  Returns the overall hash."""
    root = Path(root)
    text, viol = manifest_text(root)
    if viol:
        raise RuntimeError("RULER MODIFIED " + " ".join(viol))
    path = root / MANIFEST_NAME if path is None else Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)
    return text.split()[0]


def candidate(root=ROOT):
    """Candidate hash (T.0.10): dict(status 'CANDIDATE'|'MODIFIED', overall, lines, bad).  Writes nothing."""
    lines, viol = scan(root)
    return {"status": "MODIFIED" if viol else "CANDIDATE", "overall": overall_of(lines),
            "lines": lines, "bad": list(viol)}


def frozen(root=ROOT):
    """The only frozen/unfrozen criterion (T.0.10(3))."""
    return (Path(root) / MANIFEST_NAME).exists()


USAGE = ("usage: integrity [--manifest | --candidate [--list]] [--file F] [--root R] | env-fingerprint")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["env-fingerprint"]:
        if len(argv) != 1:
            print("usage: integrity env-fingerprint", file=sys.stderr)
            return 2
        print(json.dumps(env_fingerprint(), sort_keys=True, indent=1))
        return 0
    root, mf, mode, listing = ROOT, None, "check", False
    while argv:
        a = argv.pop(0)
        if a == "--manifest":
            mode = "manifest"
        elif a == "--candidate":
            mode = "candidate"
        elif a == "--list":
            listing = True
        elif a == "--file" and argv:
            mf = argv.pop(0)
        elif a == "--root" and argv:
            root = Path(argv.pop(0))
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if listing and mode != "candidate":
        print(USAGE, file=sys.stderr)
        return 2
    if mode == "manifest":
        text, viol = manifest_text(root)
        if viol:
            print("RULER MODIFIED " + " ".join(viol), file=sys.stderr)
            return 1
        sys.stdout.write(text)
        return 0
    if mode == "candidate":
        c = candidate(root)
        if c["bad"]:
            print("RULER MODIFIED " + " ".join(c["bad"]))
            return 1
        if listing:
            # same line format as `--manifest` (sha256 mode path), without the OVERALL header: see report/p1_issues.md
            sys.stdout.write("".join(l + "\n" for l in c["lines"]))
        else:
            print(f"RULER CANDIDATE {c['overall']}")
        return 0
    r = check(root, mf)
    if r["status"] == "OK":
        print(f"RULER OK {r['overall']}")
        return 0
    if r["status"] == "UNFROZEN":
        print("RULER UNFROZEN (no RULER_V3.sha256)")
        return 2
    print("RULER MODIFIED " + " ".join(r["bad"]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
