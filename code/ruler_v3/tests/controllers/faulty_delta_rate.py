"""faulty.py with fixed arguments (for `python -m ruler_v3.score --policy`, which cannot pass extra args)."""
import runpy
import sys
from pathlib import Path

sys.argv += ["--mode", "delta_rate", "--at", "100"]
runpy.run_path(str(Path(__file__).with_name("faulty.py")), run_name="__main__")
