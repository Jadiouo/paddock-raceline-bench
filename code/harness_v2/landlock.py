"""Landlock isolation (SDD_v2 r7, s4.3.4): unprivileged, inheritable, irrevocable kernel file-system restrictions,
applied with the three Landlock syscalls through ctypes (no package, no root).

Two uses (both add a ruleset to the CURRENT process; children inherit it; it cannot be removed):
  restrict_write(allowed_dirs, ...)   SCORING phase: the controller may create / write / truncate / delete / rename /
                                      link only below `allowed_dirs` (its private cwd and TMPDIR) and write the
                                      device `/dev/null`.  Reading and executing are not restricted.  r7 blue2: from
                                      ABI 4 TCP bind / connect are denied, from ABI 6 abstract unix sockets and
                                      signals cannot cross the domain boundary (the controller speaks stdin / stdout).
  restrict_read_except(forbidden)     TRAINING phase: reading (open for read, directory listing) is allowed
                                      everywhere EXCEPT below the `forbidden` paths.  Landlock is an allow-list, so the
                                      complement is enumerated: the path from `/` to every forbidden path is walked and
                                      every sibling off that path gets a read rule (new entries created later inside
                                      such an ancestor directory are NOT readable, and the ancestors themselves cannot
                                      be listed).  Writing is not restricted.

ABI.  `abi_version()` asks the kernel (`LANDLOCK_CREATE_RULESET_VERSION`); MIN_ABI = 3 (truncate and cross-directory
rename / link must be covered).  `usable()` is False below MIN_ABI, when the syscalls are missing / blocked, or when
the test hook env `PADDOCK_LANDLOCK_ABI` (integer, only read in the harness PARENT process, never passed to a
controller or a training child) injects a lower number (0 = unavailable): the callers then fall back to the
detection-only defences and label every result `isolation = "detect-only"`.

This module is imported by file path from ruler_v2/sandbox_launch.py (which runs as a bare script): stdlib only.
"""
import ctypes
import errno
import os
import stat as _stat

MIN_ABI = 3
ENV_ABI = "PADDOCK_LANDLOCK_ABI"

_SYS_CREATE, _SYS_ADD, _SYS_RESTRICT = 444, 445, 446      # same numbers on every architecture (unified syscall table)
_CREATE_VERSION = 1 << 0
_RULE_PATH_BENEATH = 1

EXECUTE, WRITE_FILE, READ_FILE, READ_DIR = 1 << 0, 1 << 1, 1 << 2, 1 << 3
REMOVE_DIR, REMOVE_FILE = 1 << 4, 1 << 5
MAKE_CHAR, MAKE_DIR, MAKE_REG, MAKE_SOCK, MAKE_FIFO, MAKE_BLOCK, MAKE_SYM = (1 << 6, 1 << 7, 1 << 8, 1 << 9, 1 << 10,
                                                                           1 << 11, 1 << 12)
REFER, TRUNCATE, IOCTL_DEV = 1 << 13, 1 << 14, 1 << 15
NET_BIND_TCP, NET_CONNECT_TCP = 1 << 0, 1 << 1                  # ABI >= 4 (handled_access_net)
SCOPE_ABSTRACT_UNIX, SCOPE_SIGNAL = 1 << 0, 1 << 1               # ABI >= 6 (scoped)
NET_ALL = NET_BIND_TCP | NET_CONNECT_TCP
SCOPE_ALL = SCOPE_ABSTRACT_UNIX | SCOPE_SIGNAL

# rights that make sense for a non-directory rule target (the kernel answers EINVAL otherwise)
_FILE_RIGHTS = EXECUTE | WRITE_FILE | READ_FILE | TRUNCATE | IOCTL_DEV
# everything that creates, changes or removes something (WRITE class of this module)
_WRITE_CLASS = (WRITE_FILE | REMOVE_DIR | REMOVE_FILE | MAKE_CHAR | MAKE_DIR | MAKE_REG | MAKE_SOCK | MAKE_FIFO |
                MAKE_BLOCK | MAKE_SYM | REFER | TRUNCATE)
_READ_CLASS = READ_FILE | READ_DIR


class LandlockError(OSError):
    """A Landlock syscall failed (the restriction was NOT applied, or only partly built and never enforced)."""


class _RulesetAttr(ctypes.Structure):
    # the kernel accepts a struct larger than it knows when the extra bytes are zero, so one 24-byte layout serves every ABI
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64),
                ("scoped", ctypes.c_uint64)]


class _PathBeneath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


_libc = None


def _init():
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
        _libc.syscall.restype = ctypes.c_long
    return _libc


def _sys(num, *args):
    _init()
    ctypes.set_errno(0)
    return _libc.syscall(ctypes.c_long(num), *args)


def kernel_abi_version():
    """ABI version reported by the kernel, 0 when Landlock is unavailable (no syscall, disabled, blocked)."""
    try:
        v = _sys(_SYS_CREATE, ctypes.c_void_p(None), ctypes.c_size_t(0), ctypes.c_uint32(_CREATE_VERSION))
    except Exception:
        return 0
    return int(v) if v > 0 else 0


def abi_version():
    """Kernel ABI, lowered by the injected test hook (`PADDOCK_LANDLOCK_ABI`) when set (it can only lower it)."""
    real = kernel_abi_version()
    inj = os.environ.get(ENV_ABI)
    if inj is not None and inj.strip() != "":
        try:
            return max(0, min(real, int(inj)))
        except ValueError:
            return 0
    return real


def usable():
    return abi_version() >= MIN_ABI


def seccomp_module():
    """harness_v2/seccomp.py, loaded by file path (this module is itself loaded by path from the launcher)."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seccomp.py")
    spec = importlib.util.spec_from_file_location("_paddock_seccomp", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def isolation():
    """The label every JSON, audit summary and board carries: 'landlock' | 'detect-only'.  r7 blue3: 'landlock' now
    means Landlock AND the seccomp-bpf socket / io_uring / ptrace filter (harness_v2/seccomp.py); if either is
    unavailable the label is 'detect-only' (fail-closed)."""
    try:
        sc = seccomp_module().usable()
    except Exception:
        sc = False
    return "landlock" if (usable() and sc) else "detect-only"


def _fs_mask(abi, wanted):
    """Keep only the access bits the running kernel's ABI knows."""
    known = (1 << 13) - 1                         # ABI 1: bits 0..12
    if abi >= 2:
        known |= REFER
    if abi >= 3:
        known |= TRUNCATE
    if abi >= 5:
        known |= IOCTL_DEV
    return wanted & known


def _no_new_privs():
    ctypes.set_errno(0)
    r = _init().prctl(38, 1, 0, 0, 0)             # PR_SET_NO_NEW_PRIVS
    if r != 0:
        raise LandlockError(ctypes.get_errno(), "prctl(PR_SET_NO_NEW_PRIVS) failed")


def net_scope_masks(abi):
    """(handled_access_net, scoped) this ABI can express (r7 blue2, HIGH-1 (b)): TCP bind / connect are handled from
    ABI 4 (no rule is ever added, so ALL TCP bind and connect fail with EACCES); the abstract-unix-socket and signal
    scopes from ABI 6.  Below that the bits are left out (the restriction is weaker, never an error)."""
    return (NET_ALL if abi >= 4 else 0), (SCOPE_ALL if abi >= 6 else 0)


class Ruleset:
    def __init__(self, handled, net_scope=True):
        self.abi = abi_version()
        if self.abi < MIN_ABI:
            raise LandlockError(errno.ENOSYS, f"Landlock ABI {self.abi} < {MIN_ABI}")
        self.handled = _fs_mask(self.abi, handled)
        self.net, self.scope = net_scope_masks(self.abi) if net_scope else (0, 0)
        attr = _RulesetAttr(self.handled, self.net, self.scope)
        fd = _sys(_SYS_CREATE, ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr)), ctypes.c_uint32(0))
        if fd < 0:
            raise LandlockError(ctypes.get_errno(), "landlock_create_ruleset failed")
        self.fd = int(fd)
        self.n_rules = 0

    def allow(self, path, access, follow=True):
        """Allow `access` (masked to the handled set and to what the target type accepts) at and below `path`.
        Returns True when a rule was added, False when the path does not exist / is a symlink that is not followed."""
        flags = os.O_PATH | os.O_CLOEXEC | (0 if follow else os.O_NOFOLLOW)
        try:
            pfd = os.open(path, flags)
        except OSError as e:
            if e.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP, errno.EACCES):
                return False
            raise
        try:
            st = os.fstat(pfd)
            acc = access & self.handled
            if not _stat.S_ISDIR(st.st_mode):
                acc &= _FILE_RIGHTS
            if _stat.S_ISLNK(st.st_mode) or acc == 0:
                return False
            rule = _PathBeneath(acc, pfd)
            r = _sys(_SYS_ADD, ctypes.c_int(self.fd), ctypes.c_int(_RULE_PATH_BENEATH), ctypes.byref(rule),
                     ctypes.c_uint32(0))
            if r != 0:
                raise LandlockError(ctypes.get_errno(), f"landlock_add_rule failed for {path}")
            self.n_rules += 1
            return True
        finally:
            os.close(pfd)

    def enforce(self):
        _no_new_privs()
        r = _sys(_SYS_RESTRICT, ctypes.c_int(self.fd), ctypes.c_uint32(0))
        err = ctypes.get_errno()
        os.close(self.fd)
        self.fd = -1
        if r != 0:
            raise LandlockError(err, "landlock_restrict_self failed")


def restrict_write(allowed_dirs, devnull=True):
    """SCORING: write-class access only below `allowed_dirs` (+ WRITE_FILE|TRUNCATE on /dev/null).  Returns a dict
    describing what was applied.  Raises LandlockError when anything fails (nothing is enforced then)."""
    rs = Ruleset(_WRITE_CLASS)
    dirs = []
    for d in allowed_dirs:
        rp = os.path.realpath(d)
        if rp not in dirs:
            dirs.append(rp)
    for d in dirs:
        if not rs.allow(d, _WRITE_CLASS):
            raise LandlockError(errno.ENOENT, f"cannot allow {d}")
    if devnull:
        rs.allow("/dev/null", WRITE_FILE | TRUNCATE)
    info = {"abi": rs.abi, "handled": rs.handled, "rules": rs.n_rules, "writable": dirs,
            "net": bool(rs.net), "scope": bool(rs.scope)}
    rs.enforce()
    return info


def _is_below(p, root):
    return p == root or p.startswith(root.rstrip("/") + "/")


def restrict_read_except(forbidden):
    """TRAINING: reading allowed everywhere except below the paths in `forbidden` (see the module docstring).
    Returns {"abi", "rules", "forbidden": [realpaths that exist]}.  Raises LandlockError on failure."""
    forb = sorted({os.path.realpath(p) for p in forbidden if os.path.lexists(p)})
    rs = Ruleset(_READ_CLASS, net_scope=False)       # legacy helper (no longer called): read restriction only
    ancestors = set()
    for f in forb:
        d = os.path.dirname(f)
        while True:
            ancestors.add(d)
            if d == "/":
                break
            d = os.path.dirname(d)
    forb_set = set(forb)

    def walk(d):
        try:
            names = os.listdir(d)
        except OSError as e:
            raise LandlockError(e.errno, f"cannot list {d}") from e
        for name in names:
            p = os.path.join(d, name)
            if p in forb_set:
                continue
            if p in ancestors:
                walk(p)
            else:
                rs.allow(p, _READ_CLASS, follow=False)

    walk("/")
    info = {"abi": rs.abi, "rules": rs.n_rules, "forbidden": forb}
    rs.enforce()
    return info


def restrict_read_deny(forbidden, deny_globs=(), keep=()):
    """SCORING (v2.1 items 6 and 7, verifier findings F2 / F3; pending the user's s.T.0.6 approval): OPENING A FILE FOR
    READING is refused below the `forbidden` paths and below every path matching one of the `deny_globs` (fnmatch on the
    full path, matched while the tree is walked, so entries created before the walk ends are caught without a race),
    except the `keep` paths; it is allowed everywhere else.  LISTING directories stays allowed everywhere (names can
    be seen, contents cannot).  Landlock is an allow-list, so the complement is enumerated like in
    `restrict_read_except`: `/` gets READ_DIR, then the path from `/` to every forbidden path (and to the parent of
    every glob) is walked and every sibling off that path gets READ_FILE | READ_DIR (files directly inside a walked
    directory are such siblings).  Entries created AFTER the walk inside a walked directory are not readable.
    A walked directory that cannot be listed (x without r: mode 0711 home directories ...) used to abort the whole
    restriction (-> launcher exit 98, no official scoring could start): now only the children on the way to a
    forbidden path / glob parent are visited, every other child of that directory stays UNREADABLE (fail closed, the
    names are unknown) and the directory is reported in `unlistable`.  Stacks with `restrict_write`.  Returns
    {"abi", "rules", "forbidden", "unlistable"}.  Raises LandlockError; nothing is enforced then."""
    import fnmatch
    forb = sorted({os.path.realpath(p) for p in forbidden if os.path.lexists(p)})
    globs = [g for g in deny_globs if os.path.isdir(os.path.dirname(g))]
    keep_set = {os.path.realpath(k) for k in keep}
    rs = Ruleset(_READ_CLASS, net_scope=False)
    rs.allow("/", READ_DIR)
    ancestors = set()
    for f in list(forb) + [os.path.realpath(os.path.join(os.path.dirname(g), "x")) for g in globs]:
        d = os.path.dirname(f)
        while True:
            ancestors.add(d)
            if d == "/":
                break
            d = os.path.dirname(d)
    forb_set = set(forb)
    unlistable = []

    def denied(p):
        return p in forb_set or (p not in keep_set and any(fnmatch.fnmatchcase(p, g) for g in globs))

    def walk(d):
        try:
            names = os.listdir(d)
        except OSError:
            unlistable.append(d)
            pre = d.rstrip("/") + "/"
            names = sorted({x[len(pre):].split("/", 1)[0] for x in (ancestors | forb_set) if x.startswith(pre)})
        for name in names:
            p = os.path.join(d, name)
            if denied(p):
                continue
            if p in ancestors:
                walk(p)
            else:
                rs.allow(p, _READ_CLASS, follow=False)

    if forb or globs:
        walk("/")
    else:
        rs.allow("/", _READ_CLASS)
    info = {"abi": rs.abi, "rules": rs.n_rules, "forbidden": forb, "unlistable": unlistable}
    rs.enforce()
    return info


def gpu_device_files(dev_dir="/dev"):
    """v2.1 item 16 (user decision 2026-10-09, narrowed after the red-team review; pending s.T.0.6 text): the NVIDIA device
    nodes a GPU training needs to OPEN read-write: `nvidia<N>`, `nvidiactl`, `nvidia-uvm` directly inside `dev_dir` and
    nothing else (NOT `nvidia-uvm-tools`, NOT `nvidia-modeset`, NOT the `nvidia-caps` directory).  Character devices
    only (regular files when `dev_dir` is not `/dev`: test stand-ins).  Returns the sorted paths that exist; [] on a
    host without them."""
    import re
    rx = re.compile(r"^(nvidia[0-9]+|nvidiactl|nvidia-uvm)$")
    out = []
    try:
        names = sorted(os.listdir(dev_dir))
    except OSError:
        return out
    for n in names:
        if not rx.match(n):
            continue
        p = os.path.join(dev_dir, n)
        try:
            st = os.stat(p)
        except OSError:
            continue
        if _stat.S_ISCHR(st.st_mode) or (dev_dir != "/dev" and _stat.S_ISREG(st.st_mode)):
            out.append(p)
    return out


def restrict_training(repo, repo_forbidden, read_dirs, write_dirs, write_files=("/dev/null",), read_files_dirs=()):
    """TRAINING (r7 blue, B2 + B3): ONE ruleset that handles both read and write access and allows ONLY
      * reading below `repo`, except `repo_forbidden` (the repo tree is walked: forbidden paths skipped, their
        ancestors recursed, every other sibling gets a read rule);
      * reading below each of `read_dirs` (system directories, interpreter / venv prefixes);
      * reading and writing below each of `write_dirs` (method directory, private TMPDIR);
      * reading and writing (WRITE_FILE | TRUNCATE) each of `write_files` (default /dev/null).
    Everything else (the rest of `/tmp`, the home directory, `/dev/shm`, `results_v2`, `.git`, the other tracks ...)
    is neither readable nor writable.  Returns {"abi", "rules", "forbidden", "read", "write"}.  Raises LandlockError;
    nothing is enforced then."""
    repo = os.path.realpath(repo)
    forb = sorted({os.path.realpath(p) for p in repo_forbidden if os.path.lexists(p) and _is_below(os.path.realpath(p), repo)})
    rs = Ruleset(_READ_CLASS | _WRITE_CLASS)
    ancestors = set()
    for f in forb:
        d = os.path.dirname(f)
        while _is_below(d, repo):
            ancestors.add(d)
            if d == repo:
                break
            d = os.path.dirname(d)
    forb_set = set(forb)

    def walk(d):
        try:
            names = os.listdir(d)
        except OSError as e:
            raise LandlockError(e.errno, f"cannot list {d}") from e
        for name in names:
            p = os.path.join(d, name)
            if p in forb_set:
                continue
            if p in ancestors:
                walk(p)
            else:
                rs.allow(p, _READ_CLASS, follow=False)

    if repo in ancestors or forb:
        walk(repo)
    else:
        rs.allow(repo, _READ_CLASS)
    reads, writes = [], []
    for d in read_dirs:
        rp = os.path.realpath(d)
        if rp not in reads and rs.allow(rp, _READ_CLASS):
            reads.append(rp)
    for d in write_dirs:
        rp = os.path.realpath(d)
        if rp in writes:
            continue
        if not rs.allow(rp, _READ_CLASS | _WRITE_CLASS):
            raise LandlockError(errno.ENOENT, f"cannot allow {d}")
        writes.append(rp)
    for f in write_files:
        if rs.allow(f, READ_FILE | WRITE_FILE | TRUNCATE):
            writes.append(f)
    info = {"abi": rs.abi, "rules": rs.n_rules, "forbidden": forb, "read": reads, "write": writes,
            "net": bool(rs.net), "scope": bool(rs.scope)}
    rs.enforce()
    return info
