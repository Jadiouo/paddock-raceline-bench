#!/usr/bin/env bash
# part 6: one final clean full-suite run (short TMPDIR), the P8-1 record
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
export TMPDIR=/tmp/p8t; mkdir -p $TMPDIR
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
until grep -q "DRIVER5 DONE" $O/timeline.txt; do sleep 30; done
find ruler_v3 ruler_v2 harness_v3 -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null
tl "BEGIN suite3 load=$(cut -d' ' -f1-3 /proc/loadavg)"; t0=$(date +%s); newcache s3
$CAP $PY -I -B -m pytest ruler_v3/tests -q -p no:cacheprovider > $O/s3_suite3.out 2>&1
tl "END suite3 rc=$? wall=$(( $(date +%s) - t0 ))s"
newcache s3b; $CAP $PY -I -B -m pytest ruler_v3/tests_v3 -q -p no:cacheprovider > $O/s3_tests_v3.out 2>&1
tl "END tests_v3_final rc=$?"
tl "DRIVER6 DONE"
