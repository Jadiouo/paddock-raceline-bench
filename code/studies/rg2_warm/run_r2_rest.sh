#!/bin/bash
# R2 completion pass (no deletions at all): run only jobs not in progress_run2.log and not currently running; chains are idempotent
# (finished stages are skipped), so partial output dirs are reused, never removed.  Reruns the pass up to 3 times in case xargs dies
# (2026-10-23: xargs was killed by an external SIGTERM at 16:49).  Failures (rc!=0) go to progress_run2_fail.log, never to progress_run2.log.
# repo root from this script's own location (the old worktrees/compute no longer exists); fail loudly instead of running in the wrong directory
REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd) && [ -d "$REPO_ROOT/studies/rg2_warm" ] || { echo "ERROR: cannot derive repo root from ${BASH_SOURCE[0]}" >&2; exit 1; }
cd "$REPO_ROOT" || { echo "ERROR: cannot cd to $REPO_ROOT" >&2; exit 1; }
export REPO_ROOT
R2=.scratch/r2
cat > $R2/one_v2.sh <<'EOS'
#!/bin/bash
cd "${REPO_ROOT:?REPO_ROOT not set by the parent script}" || exit 1   # was a hard-coded path to the deleted worktree
export CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1
k=$1; t=$2
if [ $k = scratch ]; then studies/rg2_warm/scratch_chain.sh $t .scratch/r2/scratch; rc=$?
else <REPO>/.venv/bin/python -B studies/rg2_warm/warm_chain.py $t .scratch/r2/guess/$k/$t.npz .scratch/r2/run_$k; rc=$?; fi
if [ $rc -eq 0 ]; then echo "$(date +%T) $k $t done" >> .scratch/r2/progress_run2.log
else echo "$(date +%T) $k $t FAIL rc=$rc" >> .scratch/r2/progress_run2_fail.log; fi
exit 0   # never 255 / nonzero: xargs must not stop
EOS
chmod +x $R2/one_v2.sh
for pass in 1 2 3; do
  avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  while [ "$avail" -lt 8192 ]; do echo "[$(date +%T)] avail ${avail}MB <8GB, wait" >> .scratch/rg2/driver.log; sleep 120; avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); done
  awk '{print $1" "$2}' $R2/jobs.txt | grep -vxFf <(awk '{print $2" "$3}' $R2/progress_run2.log) \
    | grep -vxFf <(ps -eo args | awk '/one(_v2)?\.sh/ && !/awk/ {print $(NF-1)" "$NF}') > $R2/jobs_rest.txt
  n=$(wc -l < $R2/jobs_rest.txt); echo "[$(date +%F_%T)] rest pass $pass: $n jobs, avail ${avail} MB" >> .scratch/rg2/driver.log
  [ "$n" -eq 0 ] && break
  systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 bash -c "xargs -a $R2/jobs_rest.txt -L1 -P4 $R2/one_v2.sh"
done
echo "[$(date +%F_%T)] r2 rest done" >> .scratch/rg2/driver.log
