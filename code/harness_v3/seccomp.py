"""seccomp-bpf filter (r7 blue3): closes the channel Landlock does not cover - creating a NEW communication endpoint
(path-based AF_UNIX connect to the systemd --user / D-Bus socket, UDP, netlink, io_uring sockets ...) and a few ways to
reach processes outside the tree.  Applied (irrevocably, inherited by every child and across execve) by the training
child just before the method's code runs, and by sandbox_launch.py just before it execs the controller.  Stdlib +
ctypes only; loaded by file path from the launcher (like landlock.py).

x86_64 only: `seccomp_data.arch` is checked; any other architecture (x32 / i386 ABIs included: nr >= 0x40000000) is
KILLED, so the filter cannot be bypassed through another syscall table.  On a machine that is not x86_64 (or without
seccomp) `usable()` is False and every label is `detect-only` (fail-closed like Landlock; `PADDOCK_SECCOMP=0` is a
parent-only test hook that does the same).

Denied (EACCES, 'denied by the paddock sandbox'):
  socket, socketpair                        any family, any type: no new endpoint can be created.  Inherited fds are
                                            untouched (audit socketpair channel, stdin / stdout pipes).
  io_uring_setup / enter / register         IORING_OP_SOCKET / CONNECT would bypass the socket filter.
  ptrace, process_vm_readv / writev,        reach / modify other processes of the same uid (Yama ptrace_scope = 1
  pidfd_getfd, kcmp                         here, but not guaranteed elsewhere).
  setns, unshare                            enter / create namespaces.  (A namespace would not lift the filter - it is
                                            inherited - this is belt and braces.)
  bpf, userfaultfd, perf_event_open         kernel attack surface a CPU-only method never needs.
NOT denied: connect / sendto / bind (without a socket there is nothing to call them on), clone / clone3 / fork /
vfork (threads, subprocess, multiprocessing 'fork' keep working), pipes, eventfd, signalfd, epoll.
Costs: multiprocessing Manager / forkserver / `Listener`, asyncio (its self-pipe is a socketpair), `socket` module.
"""
import ctypes
import errno
import os
import platform
import struct

ENV = "PADDOCK_SECCOMP"          # parent-only test hook: "0" = unavailable
AUDIT_ARCH_X86_64 = 0xC000003E
X32_BIT = 0x40000000
_RET_KILL_PROCESS = 0x80000000
_RET_ALLOW = 0x7FFF0000
_RET_ERRNO = 0x00050000
PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP, PR_GET_SECCOMP, SECCOMP_MODE_FILTER = 38, 22, 21, 2

# x86_64 numbers
DENY = {
    "socket": 41, "socketpair": 53, "ptrace": 101, "setns": 308, "unshare": 272, "process_vm_readv": 310,
    "process_vm_writev": 311, "kcmp": 312, "bpf": 321, "userfaultfd": 323, "perf_event_open": 298,
    "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427, "pidfd_getfd": 438,
}
DENIED_ERRNO = errno.EACCES

_BPF_LD_W_ABS, _BPF_JEQ_K, _BPF_JGE_K, _BPF_RET_K = 0x20, 0x15, 0x35, 0x06


class _Filter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("jt", ctypes.c_uint8), ("jf", ctypes.c_uint8), ("k", ctypes.c_uint32)]


class _Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_uint16), ("filter", ctypes.POINTER(_Filter))]


class SeccompError(OSError):
    pass


def usable():
    if platform.machine() != "x86_64" or os.environ.get(ENV, "").strip() == "0":
        return False
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(PR_GET_SECCOMP, 0, 0, 0, 0) >= 0
    except Exception:
        return False


def program(deny=None):
    """The classic-BPF program (list of (code, jt, jf, k)): arch check -> x32 check -> deny list -> allow."""
    nrs = sorted((deny or DENY).values())
    n = len(nrs)
    # 0 ld arch; 1 jeq arch (jt 0 -> next, jf -> KILL); 2 ld nr; 3 jge X32 (jt -> KILL); 4.. jeq per nr (jt -> ERRNO);
    # 4+n RET ALLOW; 5+n RET ERRNO; 6+n RET KILL
    prog = [(_BPF_LD_W_ABS, 0, 0, 4), None, (_BPF_LD_W_ABS, 0, 0, 0), None]
    kill_idx, errno_idx, allow_idx = 6 + n, 5 + n, 4 + n
    prog[1] = (_BPF_JEQ_K, 0, kill_idx - 2, AUDIT_ARCH_X86_64)         # pc after = 2 ; jf jumps to kill
    prog[3] = (_BPF_JGE_K, kill_idx - 4, 0, X32_BIT)
    for i, nr in enumerate(nrs):
        pc_next = 4 + i + 1
        prog.append((_BPF_JEQ_K, errno_idx - pc_next, 0, nr))
    prog += [(_BPF_RET_K, 0, 0, _RET_ALLOW), (_BPF_RET_K, 0, 0, _RET_ERRNO | DENIED_ERRNO),
             (_BPF_RET_K, 0, 0, _RET_KILL_PROCESS)]
    return prog


def apply(deny=None):
    """Install the filter on the calling thread's process.  Raises SeccompError (nothing installed) on any failure."""
    if not usable():
        raise SeccompError(errno.ENOSYS, "seccomp unavailable (not x86_64 / disabled)")
    prog = program(deny)
    arr = (_Filter * len(prog))(*[_Filter(*p) for p in prog])
    fprog = _Prog(len(prog), arr)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise SeccompError(ctypes.get_errno(), "prctl(PR_SET_NO_NEW_PRIVS) failed")
    if libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.byref(fprog), 0, 0) != 0:
        raise SeccompError(ctypes.get_errno(), "prctl(PR_SET_SECCOMP) failed")
    return {"seccomp": True, "denied": sorted((deny or DENY))}
