"""raceline-bench ruler v2 (paddock).  P1 slice: params, inputs, vehicle, sim, track, reference controller
(SDD_v2 s3.1).  Never writes bytecode; numba's on-disk cache lives OUTSIDE the repo (SDD_v2 s4.4)."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

# numba cache: private per-process directory outside the repo unless the caller set NUMBA_CACHE_DIR
_NUMBA_TMP = None
if "NUMBA_CACHE_DIR" not in os.environ:
    _NUMBA_TMP = tempfile.mkdtemp(prefix="paddock-numba-")
    os.environ["NUMBA_CACHE_DIR"] = _NUMBA_TMP
    atexit.register(shutil.rmtree, _NUMBA_TMP, True)

def _drop_numba_tmp():
    """Called by ruler_v3.score right before it re-execs itself (atexit would not run on exec)."""
    if _NUMBA_TMP is not None:
        os.environ.pop("NUMBA_CACHE_DIR", None)
        shutil.rmtree(_NUMBA_TMP, True)


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data_v3" / "tracks"
PARAMS_DIR = ROOT / "params_v3"
