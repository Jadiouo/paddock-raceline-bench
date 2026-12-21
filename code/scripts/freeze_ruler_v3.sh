#!/usr/bin/env bash
# Generate RULER_V3.sha256 (SDD_v3 s4.7, T.0.10).  Only after the human has passed G1: --human-g1-approved "<quote>"
# is mandatory; without it nothing is written.  Never overwrites an existing RULER_V3.sha256 (re-generation needs
# the human to remove / authorise it explicitly).  Appends `RULER_V3 <hash> <quote> <git commit>` to
# report/freeze_record_v3.txt (git-tracked, out-of-scope trust anchor), then runs the check.
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
QUOTE=""
if [ "${1:-}" = "--human-g1-approved" ] && [ -n "${2:-}" ]; then QUOTE="$2"; fi
if [ -z "$QUOTE" ]; then
  echo "refused: --human-g1-approved \"G1-APPROVED YYYY-MM-DD <the human's approval quote>\" is required" >&2
  exit 64
fi
if [ -e "$ROOT/RULER_V3.sha256" ]; then
  echo "refused: RULER_V3.sha256 already exists (overwriting needs the human's explicit authorisation)" >&2
  exit 65
fi
if ! printf '%s' "$QUOTE" | grep -Eq '^G1-APPROVED [0-9]{4}-[0-9]{2}-[0-9]{2} .{10,}$'; then
  echo "refused: the approval text must look like: G1-APPROVED 2026-10-20 <at least 10 characters of the human's own words>" >&2
  exit 66
fi
if printf '%s' "$QUOTE" | grep -q "[[:cntrl:]]"; then echo "refused: control characters in the approval text" >&2; exit 66; fi
TMP="$ROOT/RULER_V3.sha256.tmp"
"$ROOT/scripts/check_ruler_v3.sh" --manifest > "$TMP" || { rm -f "$TMP"; exit 1; }
H="$(head -n1 "$TMP" | cut -d' ' -f1)"
COMMIT="$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo no-git)"
# record FIRST, then the atomic rename: if the record cannot be written nothing is frozen; check_ruler_v3.sh refuses a manifest
# whose hash has no record line.
printf 'RULER_V3 %s %s %s\n' "$H" "$QUOTE" "$COMMIT" >> "$ROOT/report/freeze_record_v3.txt" || { rm -f "$TMP"; echo "refused: cannot write the freeze record" >&2; exit 67; }
mv "$TMP" "$ROOT/RULER_V3.sha256"
echo "wrote $ROOT/RULER_V3.sha256"
"$ROOT/scripts/check_ruler_v3.sh"
