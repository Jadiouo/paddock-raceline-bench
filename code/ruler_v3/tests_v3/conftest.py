import sys
from pathlib import Path
sys.dont_write_bytecode = True
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.append(str(_ROOT))

import os
import shutil
import tempfile
import warnings

import pytest


@pytest.fixture(scope="session", autouse=True)
def _bitident_environment():
    """SDD v3 s3.4a items 3-4.  (3) numba cache: cleared before the first kernel call (only a private paddock-numba-* temp dir is
    ever emptied; any other NUMBA_CACHE_DIR is refused because emptying it could destroy someone else's cache).  (4) bit-identity
    claims are valid only in the recorded environment (params_v3/ENV_BITIDENT.json): on mismatch a warning is issued and the claim lapses."""
    cd = os.environ.get("NUMBA_CACHE_DIR", "")
    if not cd:                                  # no numba-using module imported in this session (e.g. only test_v3_s1): nothing to clear
        yield True
        return
    base = os.path.realpath(tempfile.gettempdir())
    if not (os.path.realpath(cd).startswith(os.path.join(base, "paddock-numba-"))):
        pytest.exit(f"NUMBA_CACHE_DIR={cd!r} is not a private paddock-numba-* directory; refusing to run bit-identity tests (s3.4a item 3)", 2)
    for name in os.listdir(cd):
        p = os.path.join(cd, name)
        shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.unlink(p)
    import ruler_v3.integrity as integ
    ok, cur, rec = integ.bitident_status()
    if not ok:
        warnings.warn(f"BIT-IDENTITY CLAIM LAPSED: environment {cur} differs from the recorded {rec} (params_v3/ENV_BITIDENT.json); "
                      f"results below hold for this environment only", stacklevel=1)
    yield ok
