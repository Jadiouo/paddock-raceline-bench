#!/usr/bin/env bash
# Thin wrapper; NOT in the SDD_v2 s4.7 hash scope.  The authority is ruler_v2/integrity.py (+ the out-of-band hash).
#   scripts/check_ruler_v2.sh [--manifest | --candidate [--list]] [--file F] [--root R] | env-fingerprint
#   -> "RULER OK <hash>" (0) | "RULER MODIFIED <files>" (1) | "RULER UNFROZEN (no RULER_V2.sha256)" (2)
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$R/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" -I -B "$R/ruler_v2/entry.py" integrity "$@"
