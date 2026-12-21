#!/usr/bin/env bash
# usage: valb_one.sh TRACK  -- nominal specialist-B plan for a VALIDATION track, same chain as R-B2 / results_v2/rg/phaseB/teacher_build_scripts/build_one.sh:
# stage1 (M3 -> S1 -> S2 lat 0.3..1.0) -> Fn1 (ds3, margin 0.3) -> W3_nolsd (margin 0.3, q 0.95, slip caps 0.10/0.09, reg 1e-2) -> W3 LSD homotopy 0.2..1.0
# -> slow out-lap plan S0a..c -> rb2_plan (plan_full.npz).  Frozen v2.1 ruler_v2/params_v2 (read-only import).  CPU, 1 thread.
# Each strict stage: try 1 as in R-B (adaptive mu); tries 2-3 warm-started from the stage's own iterate, try 3 with monotone mu + 1500 iterations.
# Env: APP_ROOT (holds ruler_v2/ params_v2/ studies/ scripts/rg2/), TRACK_DATA_DIR, OUT_ROOT, PYBIN.
T=$1
cd "${APP_ROOT:?}"
export OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= PYTHONNOUSERSITE=1
O=${OUT_ROOT:?}/$T; mkdir -p $O; PY=${PYBIN:-python3}; LOG=$O/build.log; T0=$(date +%s)
fail(){ echo "FAIL_$1" >> $LOG; echo "FAIL $T $1 $(( $(date +%s)-T0 ))s" >> $O/status.txt; exit 1; }
ok(){ [ -f $O/$1.npz ] && grep -q '"success": true' $O/$1.json 2>/dev/null; }
have(){ [ -f $O/$1.npz ]; }
R(){ $PY -B scripts/rg2/run_aux2.py studies.B_study.run --track $T --out $O --verbose 0 "$@" >> $LOG 2>&1; }
run(){ tag=$1; shift; ok $tag && return 0
  for try in 1 2 3; do
    extra=""; mo=""
    if [ $try -ge 2 ] && have $tag; then cp $O/$tag.npz $O/${tag}_prev.npz; echo "RETRY $tag try=$try (warm = own previous iterate)" >> $LOG; extra="--warm $O/${tag}_prev.npz"; fi
    [ $try -ge 3 ] && mo="--mu-strategy monotone --max-iter 1500"
    R "$@" $extra $mo --tag $tag
    ok $tag && return 0
  done; fail $tag; }
# loose stage-1 steps (homotopy starts): attempt 1 as in R-B; if the solve ends with inf_pr > 1e-3 (not converged) redo once with monotone mu, 1500 iterations
bad(){ ! $PY -c "import json,sys;d=json.load(open('$O/$1.json'));sys.exit(0 if d.get('inf_pr',1)<=1e-3 else 1)" 2>/dev/null; }
runl(){ tag=$1; shift; have $tag && ! bad $tag && return 0
  if ! have $tag; then R "$@" --tag $tag; fi
  if have $tag && bad $tag; then echo "REDO $tag monotone" >> $LOG; R "$@" --mu-strategy monotone --max-iter 1500 --tag $tag; fi
  have $tag || fail $tag; }
# M3 start: monotone mu 0.1 with 1500 iterations directly (adaptive/500 left inf_pr 5..43 on norisring and moscowraceway)
[ -f $O/M3_ds5_m0.5.npz ] || R --model M3 --ds 5 --margin 0.5 --project --mu-strategy monotone --mu-init 0.1 --max-iter 1500 --tag M3_ds5_m0.5
[ -f $O/M3_ds5_m0.5.npz ] || fail M3
runl S1_nolat_nolsd --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --no-lat --warm $O/M3_ds5_m0.5.npz
W=$O/S1_nolat_nolsd.npz
for s in 0.3 0.6 0.8 0.9 1.0; do runl S2_lat$s --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --lat-scale $s --warm $W; W=$O/S2_lat$s.npz; done
echo "STAGE1_DONE $(( $(date +%s)-T0 ))" >> $LOG
run Fn1_ds3_m0.3_nolsd --model M1 --ds 3 --margin 0.3 --alpha 0.12 --alpha-r 0.11 --mu-init 1e-3 --no-lsd --warm $O/S2_lat1.0.npz
run W3_nolsd --model M1 --ds 3 --margin 0.3 --qmax 0.95 --alpha 0.10 --alpha-r 0.09 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $O/Fn1_ds3_m0.3_nolsd.npz
W3=$O/W3_nolsd.npz; W=$W3
for s in 0.2 0.4 0.6 0.8 0.9 1.0; do
  run W3_lsd$s --model M1 --ds 3 --margin 0.3 --qmax 0.95 --alpha 0.10 --alpha-r 0.09 --mu-init 1e-3 --reg-w 1e-2 --lsd-scale $s --warm $W; W=$O/W3_lsd$s.npz
done
echo "STAGE2_DONE $(( $(date +%s)-T0 ))" >> $LOG
W=$W3
for st in "S0a 0.4 0.9 0.085 0.077" "S0b 0.45 0.85 0.072 0.066" "S0c 0.5 0.8 0.06 0.055"; do
  set -- $st
  run ${1}_nolsd --model M1 --ds 3 --margin $2 --qmax $3 --alpha $4 --alpha-r $5 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $W; W=$O/${1}_nolsd.npz
done
echo "S0_DONE $(( $(date +%s)-T0 ))" >> $LOG
$PY -B scripts/rg2/run_aux2.py studies.B_study.rb2_plan --track $T --npz $O/W3_lsd1.0.npz --margin 0.3 --warm-npz $O/S0c_nolsd.npz --out $O/plan_full.npz >> $LOG 2>&1 || fail rb2plan
T_OCP=$($PY -c "import json;print(json.load(open('$O/W3_lsd1.0.json'))['T'])")
echo "OK $T $(( $(date +%s)-T0 ))s T_ocp=$T_OCP" >> $O/status.txt
