#!/usr/bin/env bash
# R2 scratch baseline (copy of scripts/rg2/teacher_time.sh, only paths changed).  usage: scratch_chain.sh TRACK [OUTROOT]
# orig: build_cons.sh TRACK -- offline build of the RECOVERABLE teacher plan (R-G phase B): stage1 -> Fn1 -> W3_nolsd (margin 0.3, as before),
# then the conservative chain C (edge margin 1.0 m, q_max 0.85, slip caps 0.08/0.07): nolsd 0.7 -> 1.0, LSD homotopy 0.3..1.0, then the slow
# out-lap plan WS (margin 1.0, q_max 0.7, slip caps 0.06/0.055), rb2_plan, slim.  Idempotent (skips outputs that exist).  CPU only, 1 thread.
T=$1
# repo root from this script's own location (the old worktrees/compute no longer exists); fail loudly instead of running in the wrong directory
REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd) && [ -d "$REPO_ROOT/studies/rg2_warm" ] || { echo "ERROR: cannot derive repo root from ${BASH_SOURCE[0]}" >&2; exit 1; }
cd "$REPO_ROOT" || { echo "ERROR: cannot cd to $REPO_ROOT" >&2; exit 1; }
export REPO_ROOT
export OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES= PYTHONNOUSERSITE=1
OUTROOT=${2:-.scratch/r2/scratch}; O=$OUTROOT/$T; mkdir -p $O; PY=<REPO>/.venv/bin/python; LOG=$O/build_cons.log
T0=$(date +%s)
fail(){ echo "FAIL_$1" >> $LOG; echo "FAIL $T $1 $(( $(date +%s)-T0 ))s" >> $O/status.txt; exit 1; }
ok(){ [ -f $O/$1.npz ] && grep -q '"success": true' $O/$1.json 2>/dev/null; }
have(){ [ -f $O/$1.npz ]; }
# run TAG args... : strict (must report success; one retry warm-started from its own non-converged iterate).  runl: loose (stage-1 intermediates: the file is enough)
run(){ tag=$1; shift; ok $tag && return 0
  for try in 1 2 3 4; do
    if have $tag; then cp $O/$tag.npz $O/${tag}_prev.npz; echo "RETRY $tag try=$try (warm = own previous iterate)" >> $LOG; extra="--warm $O/${tag}_prev.npz"; else extra=""; fi
    /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B scripts/rg2/run_aux.py studies.B_study.run --track $T --out $O --verbose 0 "$@" $extra --tag $tag >> $LOG 2>&1
    ok $tag && return 0
  done
  fail $tag; }
runl(){ tag=$1; shift; have $tag && return 0; /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B scripts/rg2/run_aux.py studies.B_study.run --track $T --out $O --verbose 0 "$@" --tag $tag >> $LOG 2>&1; have $tag || fail $tag; }
# stage 1 (M3 is allowed to report Maximum_Iterations: the next stage is warm-started from it, as in the first builds)
[ -f $O/M3_ds5_m0.5.npz ] || /usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B scripts/rg2/run_aux.py studies.B_study.run --track $T --out $O --verbose 0 --model M3 --ds 5 --margin 0.5 --project --tag M3_ds5_m0.5 >> $LOG 2>&1
[ -f $O/M3_ds5_m0.5.npz ] || fail M3
runl S1_nolat_nolsd --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --no-lat --warm $O/M3_ds5_m0.5.npz
W=$O/S1_nolat_nolsd.npz
for s in 0.3 0.6 0.8 0.9 1.0; do runl S2_lat$s --model M1 --ds 5 --margin 0.5 --mu-init 1e-3 --no-lsd --lat-scale $s --warm $W; W=$O/S2_lat$s.npz; done
run Fn1_ds3_m0.3_nolsd --model M1 --ds 3 --margin 0.3 --alpha 0.12 --alpha-r 0.11 --mu-init 1e-3 --no-lsd --warm $O/S2_lat1.0.npz
run W3_nolsd --model M1 --ds 3 --margin 0.3 --qmax 0.95 --alpha 0.10 --alpha-r 0.09 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $O/Fn1_ds3_m0.3_nolsd.npz
echo "W3_DONE $(( $(date +%s)-T0 ))" >> $LOG
CA="--model M1 --ds 3 --qmax 0.85 --alpha 0.08 --alpha-r 0.07 --mu-init 1e-3 --reg-w 1e-2"
W=$O/W3_nolsd.npz
for m in 0.7 1.0; do run C${m}_nolsd $CA --margin $m --no-lsd --warm $W; W=$O/C${m}_nolsd.npz; done
for s in 0.3 0.6 0.9 1.0; do run C1.0_lsd$s $CA --margin 1.0 --lsd-scale $s --warm $W; W=$O/C1.0_lsd$s.npz; done
echo "C_DONE $(( $(date +%s)-T0 ))" >> $LOG
W=$O/C1.0_nolsd.npz
for st in "f1 0.82 0.077 0.0685" "f2 0.79 0.073 0.066" "f3 0.76 0.069 0.0635" "f4 0.73 0.065 0.060" "f5 0.70 0.060 0.055"; do set -- $st
  run WS${1}_nolsd --model M1 --ds 3 --margin 1.0 --qmax $2 --alpha $3 --alpha-r $4 --mu-init 1e-3 --reg-w 1e-2 --no-lsd --warm $W; W=$O/WS${1}_nolsd.npz; done
cp $W $O/WSb_nolsd.npz
/usr/bin/time -f "WALL %e s CPU %U+%S s MAXRSS_KB %M" $PY -B scripts/rg2/run_aux.py studies.B_study.rb2_plan --track $T --npz $O/C1.0_lsd1.0.npz --margin 1.0 --warm-npz $O/WSb_nolsd.npz --out $O/plan_cons_full.npz >> $LOG 2>&1 || fail rb2plan
echo "OK $T $(( $(date +%s)-T0 ))s" >> $O/status.txt
