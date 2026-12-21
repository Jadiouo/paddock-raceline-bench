"""Isolated entry script for the trusted processes (scorer, harness, integrity checker); SDD_v2 s4.7, T.0.10.

    <python> -I -B <repo>/ruler_v2/entry.py <module> [args...]      module in ALLOWED

`-I` drops the cwd / script dir / PYTHON* variables / user site from the interpreter, so the repo is not
importable by itself: this script appends the repo root (the parent of ruler_v2/) to sys.path EXPLICITLY, and
at the END, so a stray top-level file in the repo root (outside the hash scope) can never shadow the standard
library or an installed package.  Then it runs the module as __main__.  It refuses to run when the interpreter
is not isolated and when the module is not on the whitelist (V2-S3(d)).
`integrity` is accepted as a short alias of `ruler_v2.integrity`.
"""
import os
import runpy
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALIASES = {"integrity": "ruler_v2.integrity"}
ALLOWED = ("ruler_v2.score", "ruler_v2.integrity", "harness_v2.leaderboard", "harness_v2.train_audited",
           "harness_v2.evallog")


def main():
    if len(sys.argv) < 2:
        sys.stderr.write(f"usage: entry.py {{{'|'.join(ALLOWED)}|integrity}} [args...]\n")
        return 2
    name = ALIASES.get(sys.argv[1], sys.argv[1])
    if name not in ALLOWED:
        sys.stderr.write(f"usage: entry.py {{{'|'.join(ALLOWED)}|integrity}} [args...]\n")
        return 2
    if not sys.flags.isolated:
        sys.stderr.write("entry.py must be run with python -I -B\n")
        return 2
    sys.argv = [name] + sys.argv[2:]
    if ROOT not in sys.path:
        sys.path.append(ROOT)
    top_name = name.split(".")[0]
    top = __import__(top_name)
    if os.path.dirname(os.path.realpath(top.__file__)) != os.path.join(os.path.realpath(ROOT), top_name):
        sys.stderr.write(f"entry.py: {top_name} resolved outside the repo: {top.__file__}\n")
        return 2
    runpy.run_module(name, run_name="__main__", alter_sys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
