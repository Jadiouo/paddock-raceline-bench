#!/bin/bash
# R-G2 V-w8: V-uni but the 8 R-G teacher tracks get 50% of the episodes (aux tracks split the other 50% equally).
cd <REPO>/worktrees/rg2-w8
PY=<REPO>/.venv/bin/python
CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 PYTHONHASHSEED=0 PYTHONNOUSERSITE=1 systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 \
  $PY -B methods/G/train.py --tracks austin,brandshatch,catalunya,hockenheim,melbourne,mexicocity,montreal,nuerburgring,oschersleben,sakhir,saopaulo,sepang,shanghai,sochi,spielberg,yasmarina,zandvoort \
  --aux-tracks data_aux/teacher/train_set.json --aux-dir data_aux/tracks --plan-dir data_aux/teacher_plans --launch-ramp-m 150 \
  --weighting uniform --teacher-share 0.5 --mirror-tracks --select alone --seed 0 --workers 4 \
  --stages bc,dagger --bc-episodes 3000 --bc-epochs 40 --dagger-rounds 8 --dagger-episodes 2000 --dagger-epochs 20 --monitor-tracks 3 \
  --out .scratch/rg2/v_w8 > .scratch/rg2/v_w8.log 2>&1
echo "[$(date +%F_%T)] V-w8 exit $?" >> .scratch/rg2/driver.log
