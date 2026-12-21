#!/usr/bin/env bash
# P7 trial, step 1 (also D13 step 1 + the slow out-lap plan WS of the R-G teacher chain): the v2 (flat) optimum for one track = the R-G teacher chain up to C1.0_lsd1.0 (no WS/rb2_plan stages), same options as
# scripts/rg2/teacher_time.sh (copied from results_v2/rg/phaseB/teacher_build_scripts/build_cons.sh).  Single process, CPU only.
# usage: d13_baseline.sh TRACK
set -u
T=$1
cd "$(dirname "$0")/../.."
export OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= PYTHONNOUSERSITE=1
O=.scratch/p7/$T; mkdir -p $O; PY=<REPO>/.venv/bin/python; LOG=$O/baseline.log
T0=$(date +%s)
fail(){ echo "FAIL_$1" >> $LOG; exit 1; }
ok(){ [ -f $O/$1.npz ] && grep -q '"success": true' $O/$1.json 2>/dev/null; }
have(){ [ -f $O/$1.npz ]; }
run(){ tag=$1; shift; ok $tag && return 0
  for try in 1 2 3 4; do
    if have $tag; then cp $O/$tag.npz $O/${tag}_prev.npz; echo "RETRY $tag try=$try" >> $LOG; extra="--warm $O/${tag}_prev.npz"; else extra=""; fi
    /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B -m studies.B_study.run --track $T --out $O --verbose 0 "$@" $extra --tag $tag >> $LOG 2>&1
    ok $tag && return 0
  done
  fail $tag; }
runl(){ tag=$1; shift; have $tag && return 0; /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B -m studies.B_study.run --track $T --out $O --verbose 0 "$@" --tag $tag >> $LOG 2>&1; have $tag || fail $tag; }
[ -f $O/M3_ds5_m0.5.npz ] || /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B -m studies.B_study.run --track $T --out $O --verbose 0 --model M3 --ds 5 --margin 0.5 --project --tag M3_ds5_m0.5 >> $LOG 2>&1
[ -f $O/M3_ds5_m0.5.npz ] || fail M3
runl S1_nolat_nolsd --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --no-lat --warm $O/M3_ds5_m0.5.npz
W=$O/S1_nolat_nolsd.npz
for s in 0.3 0.6 0.8 0.9 1.0; do runl S2_lat$s --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --lat-scale $s --warm $W; W=$O/S2_lat$s.npz; done
run Fn1_ds3_m0.3_nolsd --model M1 --ds 3 --margin 0.3 --alpha 0.12 --alpha-r 0.11 --mu-init 1e-3 --no-lsd --warm $O/S2_lat1.0.npz
run W3_nolsd --model M1 --ds 3 --margin 0.3 --qmax 0.95 --alpha 0.10 --alpha-r 0.09 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $O/Fn1_ds3_m0.3_nolsd.npz
CA="--model M1 --ds 3 --qmax 0.85 --alpha 0.08 --alpha-r 0.07 --mu-init 1e-3 --reg-w 1e-2"
W=$O/W3_nolsd.npz
for m in 0.7 1.0; do run C${m}_nolsd $CA --margin $m --no-lsd --warm $W; W=$O/C${m}_nolsd.npz; done
for s in 0.3 0.6 0.9 1.0; do run C1.0_lsd$s $CA --margin 1.0 --lsd-scale $s --warm $W; W=$O/C1.0_lsd$s.npz; done
# slow out-lap (warm-up) plan WS: margin 1.0, q_max 0.82 ... 0.70, slip caps 0.077/0.0685 ... 0.060/0.055, no LSD (as scripts/rg2/teacher_time.sh)
W=$O/C1.0_nolsd.npz
for st in "f1 0.82 0.077 0.0685" "f2 0.79 0.073 0.066" "f3 0.76 0.069 0.0635" "f4 0.73 0.065 0.060" "f5 0.70 0.060 0.055"; do set -- $st
  run WS${1}_nolsd --model M1 --ds 3 --margin 1.0 --qmax $2 --alpha $3 --alpha-r $4 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $W; W=$O/WS${1}_nolsd.npz; done
cp $W $O/WSb_nolsd.npz; cp $O/WSf5_nolsd.json $O/WSb_nolsd.json
echo "BASELINE_DONE $(( $(date +%s)-T0 ))s" >> $LOG
