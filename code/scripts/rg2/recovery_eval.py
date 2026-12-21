"""R-G teacher recovery benchmark (methods/G/teacher_eval.py, unchanged protocol) on RG2 aux tracks: redirects the track data dir to
data_aux/tracks, plans from .scratch/slim_plans.  usage: python scripts/rg2/recovery_eval.py --tracks T... [--launch-ramp-m 150] ...
(all other arguments are teacher_eval's)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "methods" / "G")]
import ruler_v2.track as trk
trk._DATA_DIR = ROOT / "data_aux" / "tracks"
import teacher_eval
if __name__ == "__main__":
    teacher_eval.main()
