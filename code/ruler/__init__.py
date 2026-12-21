"""raceline-bench ruler (SDD v0.3). Frozen after G1; see RULER.sha256."""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Never write bytecode into the frozen tree (a __pycache__ under scope is an
# integrity violation, ruler/integrity.py).  Note: the pyc of THIS file is written
# before this line runs unless python is started with -B / PYTHONDONTWRITEBYTECODE=1,
# so always run the ruler with `python -B` (documented in ruler/README.md).
sys.dont_write_bytecode = True

# numba's on-disk cache must live outside the repo and must not be shared with
# controllers (a controller could otherwise poison compiled kernels): use a private
# per-process directory unless the caller set NUMBA_CACHE_DIR.
_NUMBA_TMP = None
if "NUMBA_CACHE_DIR" not in os.environ:
    _NUMBA_TMP = tempfile.mkdtemp(prefix="rl-numba-")
    os.environ["NUMBA_CACHE_DIR"] = _NUMBA_TMP
    atexit.register(shutil.rmtree, _NUMBA_TMP, True)


def _drop_numba_tmp():
    """Called by ruler.score right before it re-execs itself (atexit would not run on exec)."""
    if _NUMBA_TMP is not None:
        os.environ.pop("NUMBA_CACHE_DIR", None)
        shutil.rmtree(_NUMBA_TMP, True)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "tracks"
PARAMS_DIR = ROOT / "params"
RESULTS_DIR = ROOT / "results"
