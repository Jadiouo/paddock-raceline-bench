#!/usr/bin/env bash
# R-B4 A3: extend the R-B3 3x3 plan library to {0.8,0.9,1.0,1.1,1.2}^2 (16 new pairs, margin 0.4, same settings as R-B3).  usage: rb4_lib_ext.sh TRACK
cd "$(dirname "$0")/../.."
T=$1
NOM=""; [ -f results_v2/studies/B_study/r_b2/ocp/$T/W3_lsd1.0.npz ] || NOM="--nominal results_v2/studies/B_study/r_b3/ocp/$T/W3_lsd1.0.npz"
PAIRS="0.8,1.0;1.0,0.8;0.8,0.9;0.9,0.8;1.2,1.0;1.0,1.2;1.2,1.1;1.1,1.2;0.8,0.8;1.2,1.2;0.8,1.1;1.1,0.8;1.2,0.9;0.9,1.2;0.8,1.2;1.2,0.8"
CUDA_VISIBLE_DEVICES= <REPO>/.venv/bin/python -B -m studies.B_study.rb3_lib --track $T --pairs "$PAIRS" --margin 0.4 $NOM \
  --ocp-dir results_v2/studies/B_study/r_b4/ocp/$T --seed-dir results_v2/studies/B_study/r_b3/ocp/$T >> .scratch/libext_$T.out 2>&1
