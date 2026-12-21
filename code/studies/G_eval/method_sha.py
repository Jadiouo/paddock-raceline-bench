"""Prints method_sha256 of methods/G (same algorithm as methods/G/train.py provenance()) and sha256 of artifacts/policy.npz."""
import hashlib, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[2] / "methods" / "G"
h = hashlib.sha256()
for f in sorted(HERE.rglob("*")):
    rel = f.relative_to(HERE)
    if not f.is_file() or any(x in ("artifacts", "__pycache__", "tests", ".pytest_cache") for x in rel.parts) or f.suffix in (".pyc", ".log") or f.name == "BUILD_COMMIT.txt":
        continue
    h.update(str(rel).encode() + b"\0" + f.read_bytes())
print("method_sha256", h.hexdigest())
print("policy_npz_sha256", hashlib.sha256((HERE / "artifacts" / "policy.npz").read_bytes()).hexdigest())
