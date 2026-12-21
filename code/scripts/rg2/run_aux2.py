"""Like run_aux.py but the track directory is taken from env TRACK_DATA_DIR (default: <root>/data_aux/tracks).
usage: TRACK_DATA_DIR=... python scripts/rg2/run_aux2.py studies.B_study.run --track ims ...  (ruler_v2 itself untouched)
APP_ROOT (env) = directory that holds ruler_v2/, params_v2/, studies/ (default: this file's grandparent)."""
import os, runpy, sys
from pathlib import Path
ROOT = Path(os.environ.get("APP_ROOT") or Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT))
import ruler_v2.track as trk
trk._DATA_DIR = Path(os.environ.get("TRACK_DATA_DIR") or ROOT / "data_aux" / "tracks")
mod = sys.argv[1]
sys.argv = [mod] + sys.argv[2:]
runpy.run_module(mod, run_name="__main__", alter_sys=True)
