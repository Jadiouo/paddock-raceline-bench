#!/usr/bin/env bash
# usage: school_worker.sh TRACK   (resumable: skipped if status.txt already has a final OK/FAIL line)
T=$1; R=$HOME/rg2-teacher; O=$R/out/$T; mkdir -p $O
if [ -f $O/status.txt ] && grep -q "^\(OK\|FAIL\)" $O/status.txt; then exit 0; fi
S=$(date +%s)
APP_ROOT=$R OUT_ROOT=$R/out PYBIN=$HOME/paddock-rg/.venv/bin/python nice -n 10 bash $R/scripts/rg2/modal_build_cons.sh $T
echo "$(( $(date +%s)-S ))" >> $O/wall_s.txt
