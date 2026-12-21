"""Fault controller wrapper (fork D): vd_faulty.py with --mode delta_rate (the CLI scorer passes only --track)."""
import runpy
import sys
from pathlib import Path

sys.argv += ["--mode", "delta_rate"]
runpy.run_path(str(Path(__file__).with_name("vd_faulty.py")), run_name="__main__")
