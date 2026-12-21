"""Isolated entry script for the trusted processes (scorer, harness).

    <python> -I -B <repo>/ruler/entry.py <module> [args...]      module in ALLOWED

`-I` drops the cwd / script dir / PYTHON* variables / user site from the interpreter, so the repo is
not importable by itself: this script appends the repo root (the parent of ruler/) to sys.path
EXPLICITLY, and at the END, so a stray top-level file in the repo root (outside the hash scope)
can never shadow the standard library or an installed package.  Then it runs the module as __main__.
ruler.score and harness.leaderboard re-exec themselves through this script when they were started
without -I (SDD §4.7 / ruler/README.md "Isolated trusted processes").
"""
import os
import runpy
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = ("ruler.score", "harness.leaderboard", "ruler.integrity")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ALLOWED:
        sys.stderr.write(f"usage: entry.py {{{'|'.join(ALLOWED)}}} [args...]\n")
        return 2
    if not sys.flags.isolated:
        sys.stderr.write("entry.py must be run with python -I -B\n")
        return 2
    name = sys.argv[1]
    sys.argv = sys.argv[1:]
    if ROOT not in sys.path:
        sys.path.append(ROOT)
    top = __import__(name.split(".")[0])
    if os.path.dirname(os.path.realpath(top.__file__)) != os.path.join(os.path.realpath(ROOT), name.split(".")[0]):
        sys.stderr.write(f"entry.py: {name.split('.')[0]} resolved outside the repo: {top.__file__}\n")
        return 2
    runpy.run_module(name, run_name="__main__", alter_sys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
