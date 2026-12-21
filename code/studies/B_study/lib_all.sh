#!/usr/bin/env bash
# R-B3: build the full plan library (margin 0.4) + conservative E3 plan for the given tracks.  usage: lib_all.sh TRACK...
cd "$(dirname "$0")/../.."
PAIRS="0.9,0.9;1.1,1.1;0.9,1.1;1.1,0.9;1.0,0.9;1.0,1.1;0.9,1.0;1.1,1.0;0.93,0.93;1.07,1.07;0.97,0.97;1.03,1.03;1.0,1.0"
for T in "$@"; do
  CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.rb3_lib --track $T --pairs "$PAIRS" --margin 0.4 $NOMARG >> .scratch/lib_$T.out 2>&1
  CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.rb3_lib --track $T --pairs "0.9,0.9" $NOMARG --margin 0.5 --alpha 0.085 --alpha-r 0.075 --qmax 0.9 --suffix _cons >> .scratch/lib_$T.out 2>&1
  [ -f studies/B_study/plans_lib/$T/K0.900_0.900_cons.npz ] && cp studies/B_study/plans_lib/$T/K0.900_0.900_cons.npz studies/B_study/plans_lib/$T/CONS.npz
done
