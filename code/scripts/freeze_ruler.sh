#!/usr/bin/env bash
# Generate RULER.sha256 (SDD §4.7).  Only run after the human has passed G1.
# Re-running overwrites the manifest: only the human may authorise that.
# Refuses (via check_ruler.sh --manifest) if a symlink / __pycache__ / .pyc exists under scope.
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
"$ROOT/scripts/check_ruler.sh" --manifest > "$ROOT/RULER.sha256.tmp" || { rm -f "$ROOT/RULER.sha256.tmp"; exit 1; }
mv "$ROOT/RULER.sha256.tmp" "$ROOT/RULER.sha256"
echo "wrote $ROOT/RULER.sha256"
"$ROOT/scripts/check_ruler.sh"
