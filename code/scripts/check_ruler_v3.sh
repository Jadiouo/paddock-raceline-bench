#!/usr/bin/env bash
# Thin wrapper; NOT in the SDD_v3 s4.7 hash scope.  The authority is ruler_v3/integrity.py (+ the out-of-band hash).
#   scripts/check_ruler_v3.sh [--manifest | --candidate [--list]] [--file F] [--root R] | env-fingerprint
#   -> "RULER OK <hash>" (0) | "RULER MODIFIED <files>" (1) | "RULER UNFROZEN (no RULER_V3.sha256)" (2)
#      | "RULER OK <hash> BUT NO FREEZE RECORD" (3): the plain check also requires a `RULER_V3 <hash> ...` line in report/freeze_record_v3.txt
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$R/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
if [ "$#" -eq 0 ]; then
  OUT="$("$PY" -I -B "$R/ruler_v3/entry.py" integrity)"; RC=$?
  echo "$OUT"
  if [ "$RC" -eq 0 ]; then
    H="$(printf '%s' "$OUT" | awk '{print $3}')"
    if ! grep -q "^RULER_V3 $H " "$R/report/freeze_record_v3.txt" 2>/dev/null; then
      echo "RULER OK $H BUT NO FREEZE RECORD in report/freeze_record_v3.txt" >&2
      exit 3
    fi
  fi
  exit "$RC"
fi
exec "$PY" -I -B "$R/ruler_v3/entry.py" integrity "$@"
