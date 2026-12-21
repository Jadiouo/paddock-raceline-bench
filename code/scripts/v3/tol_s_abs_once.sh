#!/usr/bin/env bash
# Executes report/v3_p8_tol_s_abs_prereg.md: wait (check every 5 min) until the 1-min load average < 2, then run
# scripts/v3/gcal_walltime.py ONCE (N=5); never re-measure.  Gives up (no measurement) after the deadline.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
DEADLINE=$(date -d '2026-10-31 12:00' +%s)
OUT=results_v3/p8_fix; mkdir -p $OUT .scratch/fix
LOG=.scratch/fix/tol_s_abs_wait.log
export TMPDIR=$HOME/Documents/paddock/.t PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1
mkdir -p $TMPDIR
PY=$HOME/Documents/paddock/.venv/bin/python
[ -e $OUT/tol_s_abs_once.json ] && { echo "already measured; not re-measuring" >> $LOG; exit 0; }
while :; do
  L=$(cut -d' ' -f1 /proc/loadavg)
  echo "$(date -Is) load1=$L" >> $LOG
  if awk "BEGIN{exit !($L < 2)}"; then
    echo "$(date -Is) condition met (load1=$L): measuring once" >> $LOG
    export NUMBA_CACHE_DIR=$TMPDIR/paddock-numba-abs1; rm -rf $NUMBA_CACHE_DIR; mkdir -p $NUMBA_CACHE_DIR
    systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 nice -n 10 $PY -I -B scripts/v3/gcal_walltime.py $OUT/tol_s_abs_once.json 5 > .scratch/fix/tol_s_abs_once.out 2>&1
    echo "$(date -Is) done rc=$?" >> $LOG; exit 0
  fi
  [ $(date +%s) -ge $DEADLINE ] && { echo "$(date -Is) deadline reached, not measured; red light stays" >> $LOG; exit 0; }
  sleep 300
done
