#!/usr/bin/env bash
# R-B4 12.6: plan library (3x3, margin 0.4) re-solved with the MISMATCHED internal model of case $2 on track $1.  usage: rb4_tier2.sh TRACK CASE
cd "$(dirname "$0")/../.."
T=$1; C=$2
PAIRS="1.0,1.0;0.9,0.9;1.1,1.1;0.9,1.1;1.1,0.9;1.0,0.9;1.0,1.1;0.9,1.0;1.1,1.0"
export B_STUDY_OCP_MISMATCH=$C
CUDA_VISIBLE_DEVICES= <REPO>/.venv/bin/python -B -m studies.B_study.rb3_lib --track $T --pairs "$PAIRS" --margin 0.4 \
  --lib-dir studies/B_study/plans_mm/$C/$T --ocp-dir results_v2/studies/B_study/r_b4/ocp_mm/$C/$T >> .scratch/tier2_${C}_$T.out 2>&1
