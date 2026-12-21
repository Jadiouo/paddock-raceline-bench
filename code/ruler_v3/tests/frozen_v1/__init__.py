"""Frozen copy of the v1 ruler (SDD_v2 T.3, T.0.5): vehicle.py / sim.py / track.py / params.py are byte-identical to git
commit 87f473e (hashes in SDD T.3 and checked by V2-D0), params/gt3.yaml and params/disturbance.yaml likewise.  This
__init__.py is NEW (v1's own __init__ derives its paths from its own location): it only defines ROOT / DATA_DIR / PARAMS_DIR.
The tracks are read from the live v1 data directory (<repo>/data/tracks, covered by the v1 integrity check of V2-D0(b));
the parameters are read from the frozen copy next to this file.  Loaded by the tests with importlib as `ruler_v1_frozen`
(ruler_v3.tests.phys_common.load_frozen_v1), so it can live in the same process as ruler_v3 (and as the live v1 package `ruler`)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "tracks"
PARAMS_DIR = Path(__file__).resolve().parent / "params"
