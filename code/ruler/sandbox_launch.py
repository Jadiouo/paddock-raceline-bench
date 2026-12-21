"""Tiny launcher run as `python -I -B sandbox_launch.py AS NPROC FSIZE -- cmd...`:
applies resource limits to itself, then exec()s the controller command.
(Used instead of preexec_fn, which is unsafe in threaded parents.)"""
import os
import resource
import sys


def main():
    a = sys.argv[1:]
    as_b, nproc, fsize = int(a[0]), int(a[1]), int(a[2])
    cmd = a[a.index("--") + 1:]
    for res, val in ((resource.RLIMIT_AS, as_b), (resource.RLIMIT_NPROC, nproc),
                     (resource.RLIMIT_FSIZE, fsize), (resource.RLIMIT_CORE, 0)):
        try:
            resource.setrlimit(res, (val, val))
        except (ValueError, OSError) as e:
            sys.stderr.write(f"sandbox_launch: setrlimit {res} failed: {e}\n")
            sys.exit(97)
    os.execv(cmd[0], cmd)


if __name__ == "__main__":
    main()
