#!/usr/bin/env bash
# usage: retry_one.sh TRACK SRC_DIR  -- ONE conservative retry of a failed teacher build (R-G2).  Resumes from SRC_DIR's *successful* stages
# (copied, originals untouched) and re-runs the rest with: monotone mu, mu_init 1e-3, 1500 iterations, a finer ladder than the first attempt.
#   no W3_nolsd yet : Fa (ds3 m0.5 q.95 a.12/.11 reg1e-2) -> Fb (m0.7 q.90 a.10/.09)  [skips the aggressive margin-0.3 / q.99 / no-reg Fn1 jump that failed]
#   then C-chain (as modal_build_cons.sh): nolsd margin 0.7 -> 0.85 -> 1.0 (q.85, slip .08/.07); LSD 0.3,0.45,0.6,0.75,0.9,1.0; slow out-lap WS f1..f5; rb2_plan.
# Each stage: attempt 1 from the intended warm start; attempt 2 warm-started from its own non-converged iterate.  Env: APP_ROOT OUT_ROOT TRACK_DATA_DIR PYBIN.
T=$1; SRC=$2
cd "${APP_ROOT:?}"
export OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= PYTHONNOUSERSITE=1
O=${OUT_ROOT:?}/$T; mkdir -p $O; PY=${PYBIN:-python3}; LOG=$O/retry.log; T0=$(date +%s)
echo "START $T $(date -Is) src=$SRC" >> $LOG
# copy only converged stages (strict tags need success=true; loose stage-1 tags: any file)
for f in $SRC/*.npz; do b=$(basename $f .npz); case $b in *_prev|plan_*) continue;; esac
  case $b in M3_*|S1_*|S2_*) cp -n $f $O/; [ -f $SRC/$b.json ] && cp -n $SRC/$b.json $O/;;
    *) if grep -q '"success": true' $SRC/$b.json 2>/dev/null; then cp -n $f $O/; cp -n $SRC/$b.json $O/; fi;; esac
done
echo "COPIED: $(ls $O/*.npz 2>/dev/null | xargs -n1 basename | tr '\n' ' ')" >> $LOG
fail(){ echo "FAIL_$1" >> $LOG; echo "FAIL $T $1 $(( $(date +%s)-T0 ))s" >> $O/status.txt; exit 1; }
ok(){ [ -f $O/$1.npz ] && grep -q '"success": true' $O/$1.json 2>/dev/null; }
have(){ [ -f $O/$1.npz ]; }
CONS="--mu-strategy monotone --max-iter 1500 --mu-init 1e-3"
R(){ $PY -B scripts/rg2/run_aux2.py studies.B_study.run --track $T --out $O --verbose 0 "$@" >> $LOG 2>&1; }
run(){ tag=$1; shift; ok $tag && return 0
  for try in 1 2; do
    extra=""
    if [ $try -ge 2 ] && have $tag; then cp $O/$tag.npz $O/${tag}_prev.npz; echo "RETRY $tag (warm = own iterate)" >> $LOG; extra="--warm $O/${tag}_prev.npz"; fi
    R "$@" $extra $CONS --tag $tag
    ok $tag && return 0
  done; fail $tag; }
# base warm start
if ok W3_nolsd; then W=$O/W3_nolsd.npz
else
  if [ ! -f $O/S2_lat1.0.npz ]; then   # (Modal timeouts: nothing to resume) stage 1 exactly as modal_build_cons.sh
    [ -f $O/M3_ds5_m0.5.npz ] || R --model M3 --ds 5 --margin 0.5 --project --tag M3_ds5_m0.5
    [ -f $O/M3_ds5_m0.5.npz ] || fail M3
    [ -f $O/S1_nolat_nolsd.npz ] || R --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --no-lat --warm $O/M3_ds5_m0.5.npz --tag S1_nolat_nolsd
    [ -f $O/S1_nolat_nolsd.npz ] || fail S1
    W1=$O/S1_nolat_nolsd.npz
    for s in 0.3 0.6 0.8 0.9 1.0; do [ -f $O/S2_lat$s.npz ] || R --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --lat-scale $s --warm $W1 --tag S2_lat$s; [ -f $O/S2_lat$s.npz ] || fail S2_lat$s; W1=$O/S2_lat$s.npz; done
  fi
  # drop any stale non-converged iterates of strict tags so they are re-solved from the better warm start
  run Fa_ds3_m0.5 --model M1 --ds 3 --margin 0.5 --qmax 0.95 --alpha 0.12 --alpha-r 0.11 --reg-w 1e-2 --no-lsd --warm $O/S2_lat1.0.npz
  run Fb_ds3_m0.7 --model M1 --ds 3 --margin 0.7 --qmax 0.90 --alpha 0.10 --alpha-r 0.09 --reg-w 1e-2 --no-lsd --warm $O/Fa_ds3_m0.5.npz
  W=$O/Fb_ds3_m0.7.npz
fi
echo "BASE_DONE $(( $(date +%s)-T0 ))" >> $LOG
CA="--model M1 --ds 3 --qmax 0.85 --alpha 0.08 --alpha-r 0.07 --reg-w 1e-2"
for m in 0.7 0.85 1.0; do run C${m}_nolsd $CA --margin $m --no-lsd --warm $W; W=$O/C${m}_nolsd.npz; done
for s in 0.3 0.45 0.6 0.75 0.9 1.0; do run C1.0_lsd$s $CA --margin 1.0 --lsd-scale $s --warm $W; W=$O/C1.0_lsd$s.npz; done
echo "C_DONE $(( $(date +%s)-T0 ))" >> $LOG
W=$O/C1.0_nolsd.npz
for st in "f1 0.82 0.077 0.0685" "f2 0.79 0.073 0.066" "f3 0.76 0.069 0.0635" "f4 0.73 0.065 0.060" "f5 0.70 0.060 0.055"; do set -- $st
  run WS${1}_nolsd --model M1 --ds 3 --margin 1.0 --qmax $2 --alpha $3 --alpha-r $4 --reg-w 1e-2 --no-lsd --warm $W; W=$O/WS${1}_nolsd.npz; done
cp $W $O/WSb_nolsd.npz
$PY -B scripts/rg2/run_aux2.py studies.B_study.rb2_plan --track $T --npz $O/C1.0_lsd1.0.npz --margin 1.0 --warm-npz $O/WSb_nolsd.npz --out $O/plan_cons_full.npz >> $LOG 2>&1 || fail rb2plan
echo "OK $T $(( $(date +%s)-T0 ))s" >> $O/status.txt
