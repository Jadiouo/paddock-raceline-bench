#!/usr/bin/env bash
# R-B4 final scoring on ONE score track (SDD_v2_RB 12.5): B4 standard + K=10, B4 7x40, then the mismatch set for B4 and for the R-B3 baseline E2.
# usage: rb4_score_all.sh TRACK [KOFF=5]      Each call to the scorer is logged (time stamp, kind, method, track) in r_b4/test_track_log.txt BEFORE it starts.
# No re-runs, no selection: the loop is fixed.  The scorer waits for /tmp/paddock-score.lock itself (never deleted).
cd "$(dirname "$0")/../.."
T=$1; KOFF=${2:-10}
PY=<REPO>/.venv/bin/python
R=results_v2/studies/B_study/r_b4
S=$R/scores
LOG=$R/test_track_log.txt
LINES=$R/score_lines.txt
mkdir -p $S
set -o pipefail   # a scorer that crashes must not be hidden behind tee/side's exit code (the scorer exits 0 for any completed scoring, even an invalid lap: ruler_v2/score.py main())
fail(){ local rc=${2:-$?} ps="${PIPESTATUS[*]}"; echo "[$(date -Is)] FAIL track=$T step=$1 exit=$rc pipeline_exit_codes=($ps) -- aborting, later steps NOT run" >&2; exit "$rc"; }   # loud stop instead of silent continue
integ(){  # pre|post: ruler integrity check; used to be log-only, now a non-zero result aborts
  local out rc
  out=$(CUDA_VISIBLE_DEVICES= $PY -B ruler_v2/integrity.py 2>&1); rc=$?
  head -1 <<<"$out" | sed "s/^/[$1 $T] /" >> $LOG
  [ $rc -eq 0 ] || fail "integrity-$1 check (ruler_v2/integrity.py)" $rc
}
log(){ echo "[$(date -Is)] SCORE $1 $2 $T (use of a score track)" >> $LOG; }
side(){ p=$(grep '^JSON ' | tail -1 | awk '{print $2}'); [ -n "$p" ] && $PY -B -m studies.B_study.rb4_manifest --sidecar $p; }
$PY -B -m studies.B_study.rb4_manifest --out $R/policy_manifest.json || fail "policy manifest (rb4_manifest; dirty policy tree?)" 3        # refuses a dirty policy tree; the commit must describe what is scored
integ pre
if [ -z "$SKIP_STD" ]; then
log std+K10 B4
CUDA_VISIBLE_DEVICES= $PY -B -m ruler_v2.score --method B4 --track $T --policy $PWD/studies/B_study/policy_b4.py --results-dir $S --disturb 10 | tee -a $LINES | side || fail "std+K10 B4 (ruler_v2.score | side)"
fi
log offmodel7x40 B4
CUDA_VISIBLE_DEVICES= $PY -B -m ruler_v2.score --method B4 --track $T --policy $PWD/studies/B_study/policy_b4.py --results-dir $S --disturb 0 --offmodel --workers 4 | tee -a $LINES | side || fail "offmodel7x40 B4 (ruler_v2.score | side)"
mm(){  # mode(B4|E2) case policyfile
  log "mismatch-$2(koff=$KOFF)" $1_$2
  CUDA_VISIBLE_DEVICES= $PY -B -m studies.B_study.rb4_score_mm --method $1_$2 --track $T --policy $3 --results-dir $S --koff $KOFF --seed0 7100 --workers 4 | tee -a $LINES | side || fail "mismatch-$2 $1_$2 (rb4_score_mm | side)"
}
mm B4 M00 studies/B_study/policy_b4.py
IDS=$($PY -B -c "import sys; sys.path.insert(0,'.'); from studies.B_study import mismatch as M; print(' '.join(M.IDS))") && [ -n "$IDS" ] || fail "list mismatch IDs (studies.B_study.mismatch)"   # an empty list would silently skip every mismatch case
for c in $IDS; do
  mm B4 $c studies/B_study/mm/b4_$c.py
done
mm E2 M00 studies/B_study/policy.py
IDS=$($PY -B -c "import sys; sys.path.insert(0,'.'); from studies.B_study import mismatch as M; print(' '.join(M.IDS))") && [ -n "$IDS" ] || fail "list mismatch IDs (studies.B_study.mismatch)"   # an empty list would silently skip every mismatch case
for c in $IDS; do
  mm E2 $c studies/B_study/mm/e2_$c.py
done
integ post
