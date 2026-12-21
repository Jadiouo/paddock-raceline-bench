#!/bin/bash
# R2 batch: scratch chain on the 6 shortest validation tracks (calibration), then warm chains (model, nn) on all 30; 4 workers, one scope.
# repo root from this script's own location (the old worktrees/compute no longer exists); fail loudly instead of running in the wrong directory
REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd) && [ -d "$REPO_ROOT/studies/rg2_warm" ] || { echo "ERROR: cannot derive repo root from ${BASH_SOURCE[0]}" >&2; exit 1; }
cd "$REPO_ROOT" || { echo "ERROR: cannot cd to $REPO_ROOT" >&2; exit 1; }
export REPO_ROOT
PY=<REPO>/.venv/bin/python
avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
echo "[$(date +%F_%T)] start r2 avail ${avail} MB" >> .scratch/rg2/driver.log
[ "$avail" -lt 8192 ] && { echo "avail<8GB abort" >> .scratch/rg2/driver.log; exit 1; }
python3 - <<'PYEOF' > .scratch/r2/jobs.txt
import json
d=json.load(open('studies/rg2_warm/val30.json'))['lengths_m']
ts=sorted(d,key=d.get)
for t in ts[:6]: print('scratch',t)
for t in ts:
    print('model',t)
    print('nn',t)
PYEOF
cat > .scratch/r2/one.sh <<'EOS'
#!/bin/bash
cd "${REPO_ROOT:?REPO_ROOT not set by the parent script}" || exit 1   # was a hard-coded path to the deleted worktree
export CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1
k=$1; t=$2
if [ $k = scratch ]; then studies/rg2_warm/scratch_chain.sh $t .scratch/r2/scratch
else <REPO>/.venv/bin/python -B studies/rg2_warm/warm_chain.py $t .scratch/r2/guess/$k/$t.npz .scratch/r2/run_$k; fi
echo "$(date +%T) $k $t done" >> .scratch/r2/progress_run2.log
EOS
chmod +x .scratch/r2/one.sh
systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 bash -c 'xargs -a .scratch/r2/jobs.txt -L1 -P4 .scratch/r2/one.sh'
echo "[$(date +%F_%T)] r2 batch done" >> .scratch/rg2/driver.log
