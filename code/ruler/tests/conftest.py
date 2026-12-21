# Test configuration lives here (inside the SDD §4.7 hash scope), next to ruler/tests/pytest.ini.
# `pytest ruler/tests -q` finds that ini first (rootdir = ruler/tests); the repo root is made importable
# EXPLICITLY (appended: a stray top-level file can never shadow the stdlib / installed packages) because
# the launcher runs `python -I -B -m pytest`, which has no cwd on sys.path.
import sys
from pathlib import Path

sys.dont_write_bytecode = True                       # keep bytecode out of the frozen tree
_ROOT = str(Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.append(_ROOT)

import pytest

from ruler import params as prm, track as trk


@pytest.fixture(scope="session")
def p():
    return prm.load_params()


@pytest.fixture(scope="session")
def P(p):
    return prm.params_array(p)


@pytest.fixture(scope="session")
def suzuka():
    return trk.load_track("suzuka")


@pytest.fixture(scope="session")
def monza():
    return trk.load_track("monza")
