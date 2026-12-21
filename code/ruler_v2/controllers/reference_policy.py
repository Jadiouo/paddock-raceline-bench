"""Canonical policy file of the reference controller (run as `python -B <this file> --track <t>`)."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))   # appended: the repo root must not shadow installed packages

from ruler_v2.controllers.reference import main  # noqa: E402

if __name__ == "__main__":
    main()
