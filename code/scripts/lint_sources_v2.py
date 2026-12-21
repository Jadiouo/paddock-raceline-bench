"""SOURCES lint (SDD_v2 s5.3 / s8.5 / s9 item 5).

Usage:  PY scripts/lint_sources_v2.py params_v2/SOURCES.md [--yaml params_v2/gt3.yaml]

Checks the parameter table (header `| param | value | status | url | quote | reasoning |`):
  R0  table exists, every row has exactly 6 cells, no duplicate param
  R1  status in the enum
  R2  SOURCED / DERIVED: url starts with https:// and quote non-empty
  R3  SOURCED: quote must not contain "(snippet)"
  R4  ESTIMATE / DERIVED-from-ESTIMATE / DESIGN / INHERITED-V1-RECONFIRMED: reasoning non-empty
      (also INHERITED-V1: reasoning non-empty, it must cite the v1 SOURCES row; s5.3 text)
  R5  every yaml key has exactly one row, no extra rows
Only the table whose header is the param header is linted; the Audit tables are out of scope.
OK  : `SOURCES LINT OK params=.. SOURCED=.. ...`, exit 0
FAIL: one `SOURCES LINT FAIL <line>:<reason>` per violation, exit 1.
"""
import sys
import argparse
from pathlib import Path

import yaml

HEADER = ["param", "value", "status", "url", "quote", "reasoning"]
ENUM = ["SOURCED", "DERIVED", "ESTIMATE", "DERIVED-from-ESTIMATE",
        "INHERITED-V1", "INHERITED-V1-RECONFIRMED", "DESIGN"]
NEED_REASON = {"ESTIMATE", "DERIVED-from-ESTIMATE", "DESIGN",
               "INHERITED-V1-RECONFIRMED", "INHERITED-V1"}
EMPTY = {"", "-", "--", "n/a", "na", "none", "tbd", "todo"}


def empty(s):
    return s.strip().strip("`").strip().lower() in EMPTY


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def lint(md_path, yaml_path):
    fails = []   # (line, reason)
    lines = Path(md_path).read_text(encoding="utf-8").split("\n")
    hdr = None
    for i, l in enumerate(lines):
        if l.lstrip().startswith("|") and [c.lower() for c in split_row(l)] == HEADER:
            hdr = i
            break
    if hdr is None:
        print("SOURCES LINT FAIL 0:parameter table header '| param | value | status | url | quote | reasoning |' not found")
        return 1
    rows = {}
    counts = {k: 0 for k in ENUM}
    j = hdr + 1
    if j < len(lines) and set(lines[j].replace("|", "").replace(":", "").strip()) <= {"-", " "}:
        j += 1
    while j < len(lines) and lines[j].lstrip().startswith("|"):
        ln = j + 1
        cells = split_row(lines[j])
        j += 1
        if len(cells) != 6:
            fails.append((ln, f"row has {len(cells)} cells, expected 6 (a '|' inside a cell?): {cells[0] if cells else ''}"))
            continue
        param, value, status, url, quote, reason = cells
        key = param.strip("` ")
        if key in rows:
            fails.append((ln, f"{key}: duplicate row (first at line {rows[key][0]})"))
            continue
        rows[key] = (ln, status)
        if status not in ENUM:
            fails.append((ln, f"{key}: status '{status}' not in enum {ENUM}"))
            continue
        counts[status] += 1
        if status in ("SOURCED", "DERIVED"):
            if not url.startswith("https://"):
                fails.append((ln, f"{key}: {status} requires url starting with https:// (got '{url}')"))
            if empty(quote):
                fails.append((ln, f"{key}: {status} requires non-empty quote"))
        if status == "SOURCED" and "(snippet)" in quote.lower():
            fails.append((ln, f"{key}: SOURCED quote contains '(snippet)' (downgrade to ESTIMATE / DERIVED-from-ESTIMATE)"))
        if status in NEED_REASON and empty(reason):
            fails.append((ln, f"{key}: {status} requires non-empty reasoning"))
    ykeys = list(yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8")).keys())
    for k in ykeys:
        if k not in rows:
            fails.append((0, f"{k}: yaml key has no row in SOURCES table"))
    for k, (ln, _) in rows.items():
        if k not in ykeys:
            fails.append((ln, f"{k}: row has no matching key in {Path(yaml_path).name} (extra row)"))
    if fails:
        for ln, why in sorted(fails):
            print(f"SOURCES LINT FAIL {ln}:{why}")
        return 1
    inh = counts["INHERITED-V1"] + counts["INHERITED-V1-RECONFIRMED"]
    print(f"SOURCES LINT OK params={len(rows)} SOURCED={counts['SOURCED']} DERIVED={counts['DERIVED']} "
          f"ESTIMATE={counts['ESTIMATE']} DERIVED-from-ESTIMATE={counts['DERIVED-from-ESTIMATE']} "
          f"INHERITED={inh} DESIGN={counts['DESIGN']}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("sources")
    ap.add_argument("--yaml", default=None, help="default: gt3.yaml next to SOURCES.md")
    a = ap.parse_args()
    y = a.yaml or str(Path(a.sources).resolve().parent / "gt3.yaml")
    sys.exit(lint(a.sources, y))
