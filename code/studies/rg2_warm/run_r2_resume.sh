#!/bin/bash
# Resume R2 batch: run only jobs not listed as done in $R2/${R2_PROG:-progress_run2.log} (same one.sh, 4 workers, 12G cap).
# progress.log lines are "HH:MM:SS kind track done" -> key = "$2 $3" there; jobs.txt lines are "kind track" -> key = "$1 $2".
# Guard: the delete list is printed first; if it holds more than half of jobs.txt the script aborts and deletes nothing.
# Env: R2DIR (default .scratch/r2), R2_DRY=1 (print list, delete/run nothing).  Incident 2026-10-23: wrong key deleted 55 finished results.
# repo root from this script's own location (the old worktrees/compute no longer exists); fail loudly instead of running in the wrong directory
REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd) && [ -d "$REPO_ROOT/studies/rg2_warm" ] || { echo "ERROR: cannot derive repo root from ${BASH_SOURCE[0]}" >&2; exit 1; }
cd "$REPO_ROOT" || { echo "ERROR: cannot cd to $REPO_ROOT" >&2; exit 1; }
export REPO_ROOT
R2=${R2DIR:-.scratch/r2}
mkdir -p .scratch/rg2
avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
echo "[$(date +%F_%T)] resume r2 avail ${avail} MB" >> .scratch/rg2/driver.log
[ "$avail" -lt 8192 ] && { echo "avail<8GB abort" >> .scratch/rg2/driver.log; exit 1; }
awk '{print $1" "$2}' $R2/jobs.txt | grep -vxFf <(awk '{print $2" "$3}' $R2/${R2_PROG:-progress_run2.log}) > $R2/jobs_resume.txt  # key "kind track" on both sides; grep (not awk NR==FNR) so an empty log is handled
n=$(wc -l < $R2/jobs_resume.txt); tot=$(wc -l < $R2/jobs.txt)
echo "to delete+rerun ($n of $tot):"; cat $R2/jobs_resume.txt
if [ $((n*2)) -gt "$tot" ]; then echo "ABORT: delete list $n > half of $tot, nothing deleted" | tee -a .scratch/rg2/driver.log; exit 2; fi
[ "${R2_DRY:-0}" = 1 ] && { echo "DRY: nothing deleted"; exit 0; }
# remove partial dirs of unfinished jobs
while read k t; do [ $k = scratch ] && rm -rf $R2/scratch/$t || rm -rf $R2/run_$k/$t; done < $R2/jobs_resume.txt
systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 bash -c "xargs -a $R2/jobs_resume.txt -L1 -P4 $R2/one.sh"
echo "[$(date +%F_%T)] r2 batch done" >> .scratch/rg2/driver.log
