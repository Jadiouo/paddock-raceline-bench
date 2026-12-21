#!/usr/bin/env bash
# usage: retry_worker.sh WID   -- claims tracks from ~/rg2-teacher/retry/queue.txt (one "TRACK SRC_DIR" per line) via mkdir lock; start more workers any time (<= budget)
R=$HOME/rg2-teacher; Q=$R/retry/queue.txt; mkdir -p $R/retry/.claim
while read -r T SRC; do
  [ -z "$T" ] && continue
  mkdir $R/retry/.claim/$T 2>/dev/null || continue          # already claimed
  [ -f $R/retry/$T/status.txt ] && grep -q "^\(OK\|FAIL\)" $R/retry/$T/status.txt && continue
  S=$(date +%s)
  APP_ROOT=$R OUT_ROOT=$R/retry TRACK_DATA_DIR=$R/data_aux/tracks PYBIN=$HOME/paddock-rg/.venv/bin/python nice -n 10 bash $R/scripts/rg2/retry_one.sh $T $SRC
  echo "$(( $(date +%s)-S ))" >> $R/retry/$T/wall_s.txt
  [ -f $R/retry/$T/status.txt ] || echo "FAIL $T worker_exit_without_status" >> $R/retry/$T/status.txt
done < $Q
echo "WORKER $1 DONE $(date -Is)" >> $R/retry/workers.log
