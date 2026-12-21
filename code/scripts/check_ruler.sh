#!/usr/bin/env bash
# Thin wrapper; NOT in the SDD §4.7 hash scope.  The authority is ruler/integrity.py (+ the out-of-band hash).
#   scripts/check_ruler.sh [--manifest] [--file F] [--root R] | env-fingerprint
#   -> "RULER OK <hash>" (0) | "RULER MODIFIED <files>" (1) | "RULER UNFROZEN" (2)
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$R/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" -I -B "$R/ruler/integrity.py" "$@"
