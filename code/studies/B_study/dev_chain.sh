#!/usr/bin/env bash
# R-B3 dev-track OCP chain (training/validation tracks only): reference-lap start -> M3 -> M1 homotopy -> W3 (fast) and S0 (warm-up) plans.
# usage: dev_chain.sh TRACK      outputs: results_v2/studies/B_study/r_b3/ocp/TRACK/
T=$1
cd "$(dirname "$0")/../.."
O=results_v2/studies/B_study/r_b3/ocp/$T; mkdir -p $O
PY="env CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.run --track $T --out $O --verbose 0"
ok() { [ -f "$O/$1.npz" ] && grep -q '"success": true' "$O/$1.json"; }
log() { echo "[$(date +%T)] $*" >> $O/chain.log; }
if ! ok M3p; then log M3p; $PY --model M3 --ds 5 --margin 0.5 --project --tag M3p >> $O/chain.log 2>&1; fi
ok M3p || { log "M3p failed"; exit 1; }
W=$O/M3p.npz
if ! ok S1; then log S1; $PY --model M1 --ds 5 --margin 0.5 --no-lat --no-lsd --mu-init 1e-3 --warm $W --tag S1 >> $O/chain.log 2>&1; fi
ok S1 || { log "S1 failed"; exit 1; }
W=$O/S1.npz
for l in 0.3 0.5 0.7 0.8 0.9 1.0; do
  if ! ok S2_lat$l; then log S2_lat$l; $PY --model M1 --ds 5 --margin 0.5 --no-lsd --lat-scale $l --mu-init 1e-3 --warm $W --tag S2_lat$l >> $O/chain.log 2>&1; fi
  ok S2_lat$l || { log "S2_lat$l failed"; exit 1; }
  W=$O/S2_lat$l.npz
done
if ! ok Fn1; then log Fn1; $PY --model M1 --ds 3 --margin 0.3 --no-lsd --alpha 0.12 --alpha-r 0.11 --mu-init 1e-3 --warm $W --tag Fn1 >> $O/chain.log 2>&1; fi
ok Fn1 || { log "Fn1 failed"; exit 1; }
W=$O/Fn1.npz
# W3: fast plan (margin 0.3, slip caps 0.10/0.09, q_max 0.95, reg 1e-2); S0: warm-up plan (margin 0.5, caps 0.06/0.055, q_max 0.8)
solve_plan() { # tag margin af ar q
  local tag=$1 m=$2 af=$3 ar=$4 q=$5
  if ! ok ${tag}_nolsd; then log ${tag}_nolsd; $PY --model M1 --ds 3 --margin $m --qmax $q --alpha $af --alpha-r $ar --reg-w 1e-2 --mu-init 1e-3 --no-lsd --warm $W --tag ${tag}_nolsd >> $O/chain.log 2>&1; fi
  ok ${tag}_nolsd || { log "${tag}_nolsd failed"; return 1; }
  local WW=$O/${tag}_nolsd.npz
  for s in 0.2 0.4 0.6 0.8 0.9 1.0; do
    if ! ok ${tag}_lsd$s; then log ${tag}_lsd$s; $PY --model M1 --ds 3 --margin $m --qmax $q --alpha $af --alpha-r $ar --reg-w 1e-2 --mu-init 1e-3 --lsd-scale $s --warm $WW --tag ${tag}_lsd$s >> $O/chain.log 2>&1; fi
    ok ${tag}_lsd$s || { log "${tag}_lsd$s failed"; return 1; }
    WW=$O/${tag}_lsd$s.npz
  done
}
solve_plan W3 0.3 0.10 0.09 0.95
W=$O/W3_nolsd.npz
solve_plan S0 0.5 0.06 0.055 0.8
log done
