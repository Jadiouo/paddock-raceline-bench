"""Thin wrapper: runs ruler/controllers/reference_policy.py (the canonical reference policy)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[2] / "ruler" / "controllers" / "reference_policy.py"),
               run_name="__main__")
