#!/usr/bin/env bash
# LSD homotopy chain for R-B2 re-solves.  usage: lsd_chain.sh TRACK WARM.npz OUTDIR TAGPREFIX MU MARGIN QMAX REG [steps...]
T=$1; W=$2; O=$3; P=$4; MU=$5; M=$6; Q=$7; R=$8; shift 8
STEPS=${@:-"0.2 0.4 0.6 0.8 0.9 1.0"}
cd "$(dirname "$0")/../.."
for s in $STEPS; do
  CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.run --track $T --model M1 --ds 3 --margin $M --mu-scale $MU --qmax $Q \
     --alpha ${AF:-0.12} --alpha-r ${AR:-0.11} --mu-init 1e-3 --reg-w $R --lsd-scale $s --warm $W --tag ${P}_lsd$s --out $O --verbose 0 >> $O/${P}_chain.log 2>&1
  if [ -f $O/${P}_lsd$s.npz ]; then W=$O/${P}_lsd$s.npz; else echo "step $s failed" >> $O/${P}_chain.log; break; fi
done
