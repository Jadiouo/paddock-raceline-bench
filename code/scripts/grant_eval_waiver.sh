#!/usr/bin/env bash
# Human-only authorisation of ONE extra official test-set evaluation of a method name (SDD_v3 / V2-R10(f), B4).
#   scripts/grant_eval_waiver.sh <method> "<reason / the human's explicit quote>"
# Appends a `kind: "waiver"` line to results_v3/eval_log.jsonl (inside the hash chain) and the new chain head to
# report/eval_anchor_v3.txt.  Refuses (non-zero, nothing written) when an argument is missing or empty.
# NOT in the hash scope; changing harness_v3 settings is not an authorisation route.
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ "$#" -ne 2 ] || [ -z "${1:-}" ] || [ -z "${2//[[:space:]]/}" ]; then
  echo 'usage: scripts/grant_eval_waiver.sh <method> "<reason>"   (both arguments required)' >&2
  exit 64
fi
case "$1" in *[!A-Za-z0-9_-]*) echo "bad method name" >&2; exit 64;; esac
PY="$ROOT/.venv/bin/python"; [ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" -I -B "$ROOT/ruler_v3/entry.py" harness_v3.evallog waiver "$1" "$2"
