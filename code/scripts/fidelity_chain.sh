#!/usr/bin/env bash
# Fidelity Phase 1 baseline chain (nominal params) for ONE non-test track: reference-lap start -> M3 -> M1 homotopy -> W3 plan.
# Adapted from studies/B_study/dev_chain.sh: --max-iter 2000, optional $M3P_EXTRA, outputs under fidelity_p1/chain/, no S0 warm-up plan,
# and a STOP flag: `touch results_v2/studies/B_study/fidelity_p1/STOP` makes every chain exit before its NEXT stage (the running stage finishes).
# usage: M3P_EXTRA="--mu-strategy monotone --mu-init 1e-2" scripts/fidelity_chain.sh TRACK
T=$1
cd "$(dirname "$0")/.."
# Memory cap: re-exec the whole chain inside ONE scope unless a parent (fidelity_run.sh) already provides it.
if [ -z "$FIDELITY_IN_SCOPE" ]; then export FIDELITY_IN_SCOPE=1; exec systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 bash "$0" "$@"; fi
STOP=results_v2/studies/B_study/fidelity_p1/STOP
O=results_v2/studies/B_study/fidelity_p1/${CHAIN_DIR:-chain}/$T; mkdir -p $O
PY="env CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.run --track $T --out $O --verbose 0 --max-iter 2000"
ok() { [ -f "$O/$1.npz" ] && grep -q '"success": true' "$O/$1.json"; }
log() { echo "[$(date +%T)] $*" >> $O/chain.log; }
chk() { if [ -e "$STOP" ]; then log "STOP flag seen, exiting before $1"; exit 0; fi; }
if ! ok M3p; then chk M3p; log M3p; $PY --model M3 --ds 5 --margin 0.5 --project $M3P_EXTRA --tag M3p >> $O/chain.log 2>&1; fi
ok M3p || { log "M3p failed"; exit 1; }
W=$O/M3p.npz
if ! ok S1; then chk S1; log S1; $PY --model M1 --ds 5 --margin 0.5 --no-lat --no-lsd --mu-init 1e-3 --warm $W --tag S1 >> $O/chain.log 2>&1; fi
ok S1 || { log "S1 failed"; exit 1; }
W=$O/S1.npz
for l in 0.3 0.5 0.7 0.8 0.9 1.0; do
  if ! ok S2_lat$l; then chk S2_lat$l; log S2_lat$l; $PY --model M1 --ds 5 --margin 0.5 --no-lsd --lat-scale $l --mu-init 1e-3 --warm $W --tag S2_lat$l >> $O/chain.log 2>&1; fi
  ok S2_lat$l || { log "S2_lat$l failed"; exit 1; }
  W=$O/S2_lat$l.npz
done
if ! ok Fn1; then chk Fn1; log Fn1; $PY --model M1 --ds 3 --margin 0.3 --no-lsd --alpha 0.12 --alpha-r 0.11 --mu-init 1e-3 --warm $W --tag Fn1 >> $O/chain.log 2>&1; fi
ok Fn1 || { log "Fn1 failed"; exit 1; }
W=$O/Fn1.npz
tag=W3; m=0.3; af=0.10; ar=0.09; q=0.95
if ! ok ${tag}_nolsd; then chk ${tag}_nolsd; log ${tag}_nolsd; $PY --model M1 --ds 3 --margin $m --qmax $q --alpha $af --alpha-r $ar --reg-w 1e-2 --mu-init 1e-3 --no-lsd --warm $W --tag ${tag}_nolsd >> $O/chain.log 2>&1; fi
ok ${tag}_nolsd || { log "${tag}_nolsd failed"; exit 1; }
WW=$O/${tag}_nolsd.npz
for s in 0.2 0.4 0.6 0.8 0.9 1.0; do
  if ! ok ${tag}_lsd$s; then chk ${tag}_lsd$s; log ${tag}_lsd$s; $PY --model M1 --ds 3 --margin $m --qmax $q --alpha $af --alpha-r $ar --reg-w 1e-2 --mu-init 1e-3 --lsd-scale $s --warm $WW --tag ${tag}_lsd$s >> $O/chain.log 2>&1; fi
  ok ${tag}_lsd$s || { log "${tag}_lsd$s failed"; exit 1; }
  WW=$O/${tag}_lsd$s.npz
done
log done
