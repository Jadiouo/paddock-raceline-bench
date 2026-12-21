"""Shared-state snapshots (SDD_v2 V2-S4(8)(9), s7.2 B3): before and after every scoring the scorer records, for the
places a controller could use to pass state between runs, one entry per file / symlink: /tmp (minus the scorer's OWN
private directories), /var/tmp, /dev/shm and the real home directory, RECURSIVELY to any depth (r7; r6 and earlier
stopped at depth 2).  Any added or modified entry that is not one of the scorer's private paths -> `warnings:
cross_run_state`.  With `isolation = landlock` the controller cannot write there at all (s4.3.4); in `detect-only`
mode this comparison is the only line (T.7.1 residual risks).

Entry = (size, mtime_ns, ctime_ns) of lstat (+ the link target of a symlink), kept as one 64-bit hash.  The text of
V2-S4(8) says `(path, size, mtime_ns, sha256)`; hashing every file of a 1.7 M-file home directory on every scoring is
not feasible (report/p1_fixes.md, r7 landlock), so the sha256 is computed only for the files that CHANGED
(`diff`, for the `ignored_paths` disclosure).  Detection is not weaker: a content change always moves ctime, which a
same-uid process cannot set back (utime() only sets mtime / atime), so the (size, mtime_ns) pair of the text is
strictly contained in the comparison.  A ctime-only change (chmod, hard link) also counts as modified.

Private directories are registered by EXACT path (never by name prefix: a controller could otherwise hide
under the prefix).  The home directory is the passwd entry of the user (`real_home`), not `$HOME`: the
leaderboard runs the scorer with a private `$HOME`.
"""
import hashlib
import os
import pwd
import stat

SHA_MAX = 8 << 20
ROOTS_FLAT = ("/tmp", "/var/tmp", "/dev/shm")
ENV_HOME = "PADDOCK_SNAPSHOT_HOME"     # TEST HOOK (harness side only): a fake home for hermetic tests; disclosed in the record

_PRIVATE = set()


def register_private(path):
    """Exclude a scorer-owned directory (and everything below) from the comparison."""
    _PRIVATE.add(os.path.realpath(str(path)))


def _is_private(p):
    for q in _PRIVATE:
        if p == q or p.startswith(q + os.sep):
            return True
    return False


def real_home():
    """The home directory that is snapshotted: the user's passwd entry, or the test hook `PADDOCK_SNAPSHOT_HOME`."""
    h = os.environ.get(ENV_HOME)
    return h if h else pwd.getpwuid(os.getuid()).pw_dir


def _walk(root, out):
    """All regular files and symlinks below `root` (any depth; symlinks are not followed)."""
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            it = os.scandir(d)
        except OSError:
            continue
        with it:
            for e in it:
                p = e.path
                if _is_private(p):
                    continue
                try:
                    st = e.stat(follow_symlinks=False)
                except OSError:
                    continue
                m = st.st_mode
                if stat.S_ISDIR(m):
                    stack.append(p)
                elif stat.S_ISREG(m):
                    out[p] = hash((st.st_size, st.st_mtime_ns, st.st_ctime_ns))
                elif stat.S_ISLNK(m):
                    try:
                        tgt = os.readlink(p)
                    except OSError:
                        tgt = None
                    out[p] = hash((st.st_size, st.st_mtime_ns, st.st_ctime_ns, tgt))


def take(home=None, extra_roots=()):
    """Return {path: entry hash} of the shared places (see the module docstring)."""
    snap = {}
    for r in ROOTS_FLAT + tuple(extra_roots):
        if os.path.isdir(r):
            _walk(r, snap)
    h = real_home() if home is None else home
    if os.path.isdir(h):
        _walk(h, snap)
    return snap


def _sha(p):
    try:
        st = os.lstat(p)
        if not stat.S_ISREG(st.st_mode) or st.st_size > SHA_MAX:
            return None
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return "unreadable"


def ignore_match(path, pattern):
    """SNAPSHOT_IGNORE matcher.  Each `*` / `?` / `[..]` stays inside ONE path segment (plain fnmatch lets `*` swallow
    `/`, so `/home/*/.claude/*` also matched `/home/lex/Documents/x/.claude/y`); the pattern covers the matched
    path and everything below it (the list names tool-scratch directories).  A pattern with fewer segments than
    the path matches when its segments match the path's first segments."""
    from fnmatch import fnmatchcase
    ps = pattern.strip("/").split("/")
    parts = path.strip("/").split("/")
    return len(parts) >= len(ps) and all(fnmatchcase(a, b) for a, b in zip(parts, ps))


def diff(before, after, ignore=()):
    """(added, modified, ignored): sorted path lists of the NOT ignored changes (deleted files are not violations of
    'no new state') and `ignored`, a list of {"path", "change": "added" | "modified", "sha256", "pattern"} for EVERY
    ignored change (disclosure, not only a count: len(ignored) is `ignored_foreign`).  `ignore` is a tuple of
    patterns (harness_v3/limits.SNAPSHOT_IGNORE: known foreign writers on a shared dev host), see `ignore_match`."""
    def hit(p):
        for g in ignore:
            if ignore_match(p, g):
                return g
        return None
    added = [p for p in after if p not in before]
    mod = [p for p in after if p in before and after[p] != before[p]]
    ign = []
    for kind, lst in (("added", added), ("modified", mod)):
        for p in lst:
            g = hit(p)
            if g is not None:
                ign.append({"path": p, "change": kind, "sha256": _sha(p), "pattern": g})
    ign.sort(key=lambda r: (r["path"], r["change"]))
    return (sorted(p for p in added if hit(p) is None), sorted(p for p in mod if hit(p) is None), ign)
