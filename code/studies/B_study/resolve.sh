#!/usr/bin/env bash
# R-B2 re-solve of the R-B1 OCP with a larger margin / friction derate: nolsd re-solve, then LSD homotopy chain.
# usage: resolve.sh TRACK MU MARGIN QMAX REG TAG [lsd steps]
T=$1; MU=$2; M=$3; Q=$4; R=$5; TAG=$6; shift 6
cd "$(dirname "$0")/../.."
O=results_v2/studies/B_study/r_b2/ocp/$T; mkdir -p $O
W=results_v2/studies/B_study/r_b1/$T/Fn2_ds3_m0.2_nolsd.npz
CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.run --track $T --model M1 --ds 3 --margin $M --mu-scale $MU --qmax $Q \
   --alpha ${AF:-0.12} --alpha-r ${AR:-0.11} --mu-init 1e-3 --reg-w $R --no-lsd --warm $W --tag ${TAG}_nolsd --out $O --verbose 0 >> $O/${TAG}_chain.log 2>&1
[ -f $O/${TAG}_nolsd.npz ] || exit 1
studies/B_study/lsd_chain.sh $T $O/${TAG}_nolsd.npz $O $TAG $MU $M $Q $R "$@"
