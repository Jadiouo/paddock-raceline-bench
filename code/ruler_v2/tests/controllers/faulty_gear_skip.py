"""faulty.py with fixed arguments: a two-gear jump at step 100 (input_gear_skip)."""
import runpy
import sys
from pathlib import Path

sys.argv += ["--mode", "gear_skip", "--at", "100"]
runpy.run_path(str(Path(__file__).with_name("faulty.py")), run_name="__main__")
