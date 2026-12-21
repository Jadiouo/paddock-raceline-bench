"""Run a studies.B_study module (run / rb2_plan) against data_aux/tracks instead of data_v2/tracks.
usage: python scripts/rg2/run_aux.py studies.B_study.run --track osm_X ...   (ruler_v2 itself is untouched; only the module attribute is redirected)"""
import runpy, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import ruler_v2.track as trk
trk._DATA_DIR = ROOT / "data_aux" / "tracks"
mod = sys.argv[1]
sys.argv = [mod] + sys.argv[2:]
runpy.run_module(mod, run_name="__main__", alter_sys=True)
