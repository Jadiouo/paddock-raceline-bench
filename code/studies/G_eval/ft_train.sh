#!/usr/bin/env bash
# R-G fine-tune training (NON zero-shot, CPU, no GPU).  usage: ft_train.sh TRACK.  Fixed: laps 0,1,3,10,30, seed 0, default hyper-parameters, one run.
cd "$(dirname "$0")/../.."
T=$1; F=${FT_OUT:-results_v2/rg/finetune}; mkdir -p $F/$T
echo "[$(date -Is)] BEGIN finetune-train NON-ZERO-SHOT $T commit=$(git rev-parse --short=8 HEAD) cmd: methods/G/finetune.py --track $T --laps 0,1,3,10,30 --workers 6 --seed 0" >> $F/finetune_scoring_log.txt
t0=$(date +%s)
CUDA_VISIBLE_DEVICES= <REPO>/.venv/bin/python -B methods/G/finetune.py --track $T --laps 0,1,3,10,30 --out $F/$T --workers 6 --seed 0 > $F/$T/train.out 2>&1
rc=$?
echo "[$(date -Is)] END   finetune-train $T exit=$rc wall=$(( $(date +%s)-t0 ))s" >> $F/finetune_scoring_log.txt
exit $rc
