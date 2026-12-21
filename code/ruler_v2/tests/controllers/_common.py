"""Shared bootstrap of the V2 test controllers: make the repo root importable (APPENDED, so it can never shadow
the standard library or an installed package) and expose ROOT."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
