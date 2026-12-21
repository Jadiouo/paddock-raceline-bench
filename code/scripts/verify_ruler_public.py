#!/usr/bin/env python3
"""Check that the frozen simulator, rules and track data in this repository are unchanged.

The lists RULER*.sha256 hold the SHA-256 of every frozen file.  This script compares the files with the lists and fails if
  - a file's content differs from its recorded hash,
  - a listed file is missing, except the 32 files named in WITHHELD below,
  - a frozen folder holds a file that is not on any list,
  - a list itself was edited.

WITHHELD: the v3 data of the four test tracks is deliberately not published.  Their v2 data is here.
Cache folders and files that the system adds, such as .DS_Store, are skipped.  File modes are ignored, because Git does not keep them; `scripts/check_ruler*.sh` checks those too.
It guards against accidents, not against someone who edits a file and rewrites the list as well.

Usage: python3 code/scripts/verify_ruler_public.py [code folder]      exit 0 = everything matches, 1 = a problem
"""
import hashlib
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
RULERS = ("RULER.sha256", "RULER_V2.sha256", "RULER_V3.sha256")
PLAIN = {   # "<sha256>  <path>" per line; these two have no hash line of their own, so it is recorded here
    "docs/V3_S0.sha256": "c24c70ec803f3bee3b5c1c34184161fa8a905f80c9b02cee43ee45bba6858e2c",
    "report/p0_manifest.sha256": "44ed84b66f2ae10de0a5cb20defb57639b071ab2f5a8feea0afe9309770ea9a8",
}
WITHHELD = tuple(f"data_v3/tracks/{t}/" for t in ("budapest", "monza", "spa", "suzuka"))
N_WITHHELD = 32
IGNORED = (".pyc", ".nbi", ".nbc", ".DS_Store", "Thumbs.db", "desktop.ini")   # caches and files that the system adds


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def compare(entries):
    """entries: [(sha, path)] -> (number matching, changed paths, missing paths)"""
    ok, changed, missing = 0, [], []
    for sha, path in entries:
        full = os.path.join(ROOT, path)
        if not os.path.isfile(full):
            missing.append(path)
        elif sha256(full) == sha:
            ok += 1
        else:
            changed.append(path)
    return ok, changed, missing


problems, listed, withheld = [], set(), set()
for name in RULERS + tuple(PLAIN):
    path = os.path.join(ROOT, name)
    if not os.path.isfile(path):
        problems.append(f"list not found: {name}")
        continue
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if name in RULERS:
        overall, lines = lines[0].split()[0], lines[1:]
        if hashlib.sha256("".join(l + "\n" for l in lines).encode()).hexdigest() != overall:
            problems.append(f"list was edited: {name}")
        entries = [(l.split(" ", 2)[0], l.split(" ", 2)[2]) for l in lines]
        listed.update(p for _, p in entries)
        label = f"{name} ({overall[:8]})"
    else:
        if sha256(path) != PLAIN[name]:
            problems.append(f"list was edited: {name}")
        entries = [tuple(x.strip() for x in l.split(None, 1)) for l in lines if l.strip()]
        label = name
    ok, changed, missing = compare(entries)
    held = [p for p in missing if p.startswith(WITHHELD)]
    withheld.update(held)
    note = f", {len(held)} withheld on purpose (v3 data of the 4 test tracks)" if held else ""
    print(f"{label}: {ok} of {len(entries)} files match{note}")
    problems += [f"changed: {p}" for p in changed] + [f"missing: {p}" for p in missing if p not in held]

if len(withheld) not in (0, N_WITHHELD):
    problems.append(f"expected {N_WITHHELD} withheld test-track files, found {len(withheld)}")

for top in sorted({p.split("/")[0] for p in listed}):
    for folder, dirs, files in os.walk(os.path.join(ROOT, top)):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        for f in files:
            rel = os.path.relpath(os.path.join(folder, f), ROOT).replace(os.sep, "/")
            if rel not in listed and not f.endswith(IGNORED):
                problems.append(f"not on any list: {rel}")

problems = sorted(set(problems))
for p in problems[:20]:
    print("PROBLEM", p)
if len(problems) > 20:
    print(f"... and {len(problems) - 20} more")
print("RESULT:", f"{len(problems)} PROBLEM(S) FOUND" if problems else "all frozen files match their recorded hashes")
sys.exit(1 if problems else 0)
