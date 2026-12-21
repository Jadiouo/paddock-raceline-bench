#!/usr/bin/env bash
# R-G (D): zero-shot test-track scoring.  Fixed loop, NO re-runs, NO selection.  Stops (exit 1) at the first anomaly.
# usage: score_test.sh TRACK        (called once per track, in the order suzuka monza spa budapest)
# Per call of the scorer: a line is appended to the log BEFORE it starts (time, commit, method_sha256, command) and one AFTER (exit code, wall time, result line).
cd "$(dirname "$0")/../.."
T=$1
PY=<REPO>/.venv/bin/python
R=${RG_OUT:-results_v2/rg}
LOG=$R/test_track_log.txt
OUT=$R/scores/out; mkdir -p $OUT
ts(){ date -Is; }
log(){ echo "$*" >> $LOG; }
stop(){ log "[$(ts)] STOP: $* -- no re-run, report to coordinator"; echo STOP >> $R/scores/STOPPED; exit 1; }
mkdir -p $R/scores; [ -f $R/scores/STOPPED ] && { echo "already stopped"; exit 1; }
check_frozen(){
  m=$($PY -B studies/G_eval/method_sha.py | awk '/^method_sha256/{print $2}')
  [ "$m" = "c1fe71d02ea0177b17598d447bff75fe3cd3b8e95590000dcd7c4481684aaff6" ] || stop "methods/G method_sha256 changed ($m)"
  [ -z "$(git status --porcelain -- methods/G)" ] || stop "methods/G working tree dirty"
  for f in policy.py obs_lib.py artifacts/policy.npz; do cmp -s methods/G/$f methods/G_alone/$f || stop "methods/G_alone/$f differs from methods/G/$f"; done
  [ ! -e methods/G_alone/shield_config.json ] || stop "G_alone must have no shield_config.json"
}
integ(){ CUDA_VISIBLE_DEVICES= $PY -B ruler_v2/integrity.py 2>&1 | head -1; }
run(){  # run NAME MODE POLICY EXTRA...
  name=$1; mode=$2; pol=$3; shift 3
  check_frozen
  commit=$(git rev-parse --short=8 HEAD)
  cmd="CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m ruler_v2.score --method $name --track $T --policy $pol --results-dir $R/scores --generalist $*"
  log "[$(ts)] BEGIN $T $name $mode commit=$commit method_sha256=c1fe71d0... cmd: $cmd"
  t0=$(date +%s)
  CUDA_VISIBLE_DEVICES= $PY -B -m ruler_v2.score --method $name --track $T --policy $PWD/$pol --results-dir $R/scores --generalist "$@" > $OUT/${T}_${name}_${mode}.out 2>&1
  rc=$?
  t1=$(date +%s)
  line=$(grep '^RULER2' $OUT/${T}_${name}_${mode}.out | tail -1)
  log "[$(ts)] END   $T $name $mode exit=$rc wall=$((t1-t0))s :: $line"
  [ $rc -eq 0 ] && [ -n "$line" ] || stop "$T $name $mode crashed or produced no result (exit=$rc)"
  echo "$line" >> $R/scores/score_lines.txt
}
pre=$(integ); log "[pre $T] $pre"; case "$pre" in "RULER OK 8e99db80"*) ;; *) stop "integrity not OK before $T: $pre";; esac
run G        std+K10       methods/G/policy.py       --disturb 10
run G        offmodel7x40  methods/G/policy.py       --disturb 0 --offmodel --workers 6
run G_alone  std+K10       methods/G_alone/policy.py --disturb 10
run G_alone  offmodel7x40  methods/G_alone/policy.py --disturb 0 --offmodel --workers 6
post=$(integ); log "[post $T] $post"; case "$post" in "RULER OK 8e99db80"*) ;; *) stop "integrity not OK after $T: $post";; esac
check_frozen
log "[$(ts)] DONE $T"
