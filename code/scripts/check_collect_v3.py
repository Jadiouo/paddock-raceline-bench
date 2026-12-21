"""Collect check (SDD_v2 s8.5 P1 row / s9 item 2).

Usage:  .venv/bin/python -I -B scripts/check_collect_v3.py

Runs `pytest ruler_v3/tests --collect-only -q` in a fresh interpreter, maps every collected item to its
V2 ID with the same rule as ruler_v3/tests/test_g_meta.py (function name `test_V2_<id>_...`), and compares
the per-ID cell count with ruler_v3/tests/collect_manifest.json.
OK  : `COLLECT OK ids=<n> total=<sum of registered values>`, exit 0.
FAIL: `COLLECT FAIL ...` plus one line per difference, exit 1.
Note: the manifest is authoritative for the number of IDs (SDD text says 92; the manifest has 93).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "ruler_v3" / "tests"
ID_RE = re.compile(r"^test_V2_([A-Z]\d+[a-z]?)(?:_|$)")


def main():
    manifest = json.loads((TESTS / "collect_manifest.json").read_text())
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CUDA_VISIBLE_DEVICES="")
    r = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", str(TESTS), "--collect-only", "-q",
                        "-p", "no:cacheprovider"],
                       cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=900)
    problems = []
    if r.returncode != 0:
        problems.append("pytest --collect-only exit code %d: %s" % (r.returncode, (r.stdout + r.stderr)[-400:].strip()))
    counts, orphans = {}, []
    for line in r.stdout.splitlines():
        if "::" not in line or line.startswith((" ", "=")):
            continue
        func = line.strip().split("::")[-1].split("[", 1)[0]
        m = ID_RE.match(func)
        key = "V2-" + m.group(1) if m else None
        if key is None or key not in manifest:
            orphans.append(line.strip())
        else:
            counts[key] = counts.get(key, 0) + 1
    for o in orphans:
        problems.append("collected item with no registered ID: " + o)
    for k in manifest:
        got = counts.get(k, 0)
        if got != manifest[k]:
            problems.append("%s: collected %d cells, manifest %s" % (k, got, manifest[k]))
    total = sum(manifest.values())
    ctotal = sum(counts.values())
    if ctotal != total:
        problems.append("total collected %d != manifest sum %d" % (ctotal, total))
    if problems:
        print("COLLECT FAIL ids=%d total=%d (collected total=%d)" % (len(manifest), total, ctotal))
        for p in problems:
            print("  " + p)
        return 1
    print("COLLECT OK ids=%d total=%d" % (len(manifest), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
