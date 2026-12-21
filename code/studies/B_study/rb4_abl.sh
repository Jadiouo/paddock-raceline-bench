#!/usr/bin/env bash
# R-B4 ablation driver (dev tracks, reduced protocol).  usage: rb4_abl.sh TRACK SEED0 N CASES NAME CFGJSON [MODE]
cd "$(dirname "$0")/../.."
T=$1; S0=$2; N=$3; CASES=$4; NAME=$5; CFG=$6; MODE=${7:-E2}
CUDA_VISIBLE_DEVICES= <REPO>/.venv/bin/python -B -m studies.B_study.rb4_dev mm --track $T --mode $MODE --cfg "$CFG" --cases $CASES --seed0 $S0 --n $N --procs 4 --tag "[$NAME]" --out results_v2/studies/B_study/r_b4/dev/mm_${T}_${NAME}_s${S0}n${N}.json 2>&1 | grep -v "^EST" >> results_v2/studies/B_study/r_b4/dev/mm_${T}_${NAME}_s${S0}n${N}.txt
