#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
until grep -q "DRIVER2 DONE" $O/timeline.txt; do sleep 30; done
tl "BEGIN wall2"; t0=$(date +%s); newcache w2; $CAP $PY -I -B scripts/v3/gcal_walltime.py $O/gcal_walltime.json 5 > $O/w2_walltime.out 2>&1; tl "END wall2 rc=$? wall=$(( $(date +%s) - t0 ))s"
tl "DRIVER3 DONE"
