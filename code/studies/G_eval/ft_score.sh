#!/usr/bin/env bash
# R-G fine-tune curve, harness scoring (NON zero-shot).  usage: ft_score.sh TRACK   (after fine-tune training wrote results_v2/rg/finetune/<TRACK>/policy_L{1,3,10,30}.npz)
# Each point: standard scoring (--disturb 0), once, for 'alone' (no shield) and 'shield' (frozen shield config).  Stops at the first anomaly.
cd "$(dirname "$0")/../.."
T=$1
PY=<REPO>/.venv/bin/python
F=${FT_OUT:-results_v2/rg/finetune}
LOG=$F/finetune_scoring_log.txt
mkdir -p $F/scores; log(){ echo "$*" >> $LOG; }
ts(){ date -Is; }
stop(){ log "[$(ts)] STOP: $*"; exit 1; }
integ(){ CUDA_VISIBLE_DEVICES= $PY -B ruler_v2/integrity.py 2>&1 | head -1; }
pre=$(integ); log "[pre ft $T] $pre"; case "$pre" in "RULER OK 8e99db80"*) ;; *) stop "integrity: $pre";; esac
for N in ${NS:-1 3 10 30}; do
 for V in alone shield; do
  name=Gft_${T}_L${N}_${V}; d=methods/$name
  rm -rf $d; mkdir -p $d/artifacts
  cp methods/G/policy.py methods/G/obs_lib.py $d/
  cp $F/$T/policy_L${N}.npz $d/artifacts/policy.npz
  if [ $V = shield ]; then cp methods/G/bshield.py methods/G/vmodel.py methods/G/refctl.py methods/G/shield_config.json $d/; fi
  wsha=$(sha256sum $d/artifacts/policy.npz | cut -c1-16)
  log "[$(ts)] BEGIN NON-ZERO-SHOT $T N=$N $V weights_sha256=${wsha}... commit=$(git rev-parse --short=8 HEAD) cmd: ruler_v2.score --method $name --track $T --policy $d/policy.py --generalist --disturb 0"
  t0=$(date +%s)
  CUDA_VISIBLE_DEVICES= $PY -B -m ruler_v2.score --method $name --track $T --policy $PWD/$d/policy.py --results-dir $F/scores --generalist --disturb 0 > $F/${T}_L${N}_${V}.out 2>&1
  rc=$?
  line=$(grep '^RULER2' $F/${T}_L${N}_${V}.out | tail -1)
  log "[$(ts)] END   $T N=$N $V exit=$rc wall=$(( $(date +%s)-t0 ))s :: $line"
  rm -rf $d
  [ $rc -eq 0 ] && [ -n "$line" ] || stop "$name crashed (exit=$rc)"
 done
done
post=$(integ); log "[post ft $T] $post"
