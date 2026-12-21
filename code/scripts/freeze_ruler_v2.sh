#!/usr/bin/env bash
# Generate RULER_V2.sha256 (SDD_v2 s4.7, T.0.10).  Only after the human has passed G1: --human-g1-approved "<quote>"
# is mandatory; without it nothing is written.  Never overwrites an existing RULER_V2.sha256 (re-generation needs
# the human to remove / authorise it explicitly).  Appends `RULER_V2 <hash> <quote> <git commit>` to
# report/freeze_record_v2.txt (git-tracked, out-of-scope trust anchor), then runs the check.
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
QUOTE=""
if [ "${1:-}" = "--human-g1-approved" ] && [ -n "${2:-}" ]; then QUOTE="$2"; fi
if [ -z "$QUOTE" ]; then
  echo "refused: --human-g1-approved \"<the human's approval quote>\" is required" >&2
  exit 64
fi
if [ -e "$ROOT/RULER_V2.sha256" ]; then
  echo "refused: RULER_V2.sha256 already exists (overwriting needs the human's explicit authorisation)" >&2
  exit 65
fi
"$ROOT/scripts/check_ruler_v2.sh" --manifest > "$ROOT/RULER_V2.sha256.tmp" || { rm -f "$ROOT/RULER_V2.sha256.tmp"; exit 1; }
mv "$ROOT/RULER_V2.sha256.tmp" "$ROOT/RULER_V2.sha256"
H="$(head -n1 "$ROOT/RULER_V2.sha256" | cut -d' ' -f1)"
COMMIT="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo no-git)"
printf 'RULER_V2 %s %s %s\n' "$H" "$QUOTE" "$COMMIT" >> "$ROOT/report/freeze_record_v2.txt"
echo "wrote $ROOT/RULER_V2.sha256"
"$ROOT/scripts/check_ruler_v2.sh"
