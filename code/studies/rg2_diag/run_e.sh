#!/bin/bash
# E1 (teacher8 only, teacher-share 1.0) and E2 (V-w8 + slow-corner loss weight 3), seeds 0,1, sequential.  Criteria: report/compute_e_cheap_criteria.md
cd <REPO>/worktrees/compute
PY=<REPO>/.venv/bin/python
TR=austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort
LOG=.scratch/rg2diag/e_driver.log
mkdir -p .scratch/rg2diag
avail() { awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }
waitmem() { local k=0; while [ "$(avail)" -lt 8192 ]; do echo "[$(date +%F_%T)] wait mem $(avail) MB" >> $LOG; sleep 120; k=$((k+1)); [ $k -gt 30 ] && return 1; done; return 0; }
for cfg in "e1 0" "e1 1" "e2 0" "e2 1"; do
  set -- $cfg; e=$1; s=$2; name=${e}_s${s}; out=.scratch/rg2diag/$name
  if [ $e = e1 ]; then EXTRA="--teacher-share 1.0"; else EXTRA="--aux-tracks data_aux/teacher/train_set.json --aux-dir data_aux/tracks --teacher-share 0.5 --slow-weight 3"; fi
  if [ -f $out/policy_alone.npz ]; then echo "[$(date +%F_%T)] $name already trained" >> $LOG; else
    waitmem || { echo "[$(date +%F_%T)] $name: no memory, skipped" >> $LOG; continue; }
    echo "[$(date +%F_%T)] start $name avail $(avail) MB" >> $LOG
    CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1 systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 \
      $PY -B methods/G/train.py --tracks $TR $EXTRA --plan-dir data_aux/teacher_plans --launch-ramp-m 150 \
      --weighting uniform --mirror-tracks --select alone --seed $s --workers 4 \
      --stages bc,dagger --bc-episodes 3000 --bc-epochs 40 --dagger-rounds 8 --dagger-episodes 2000 --dagger-epochs 20 --monitor-tracks 3 \
      --out $out > $out.log 2>&1
    echo "[$(date +%F_%T)] $name train exit $?" >> $LOG
  fi
  if [ -f $out/policy_alone.npz ] && [ ! -f $out/eval.json ]; then
    waitmem || continue
    CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1 systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 \
      $PY -B studies/rg2_eval/eval_students.py --workers 4 --weights ${name}_alone=$out/policy_alone.npz ${name}_shield=$out/policy_shield.npz \
      --out $out/eval.json > $out.eval.log 2>&1
    echo "[$(date +%F_%T)] $name eval exit $?" >> $LOG
  fi
done
echo "[$(date +%F_%T)] E ALL DONE" >> $LOG
