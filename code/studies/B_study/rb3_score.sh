#!/usr/bin/env bash
# R-B3 scoring on the ruler (non-official, no --official): lap2 + in-model K=10, then the off-model suite 7x40.
# usage: rb3_score.sh MODE(E0|E1|E2|E3) TRACK [WORKERS]       specialist study, not ranked.  (the scorer itself waits for /tmp/paddock-score.lock).
M=$1; T=$2; W=${3:-3}
cd "$(dirname "$0")/../.."
case $M in E0) POL=policy_e0.py;; E1) POL=policy_e1.py;; E2) POL=policy.py;; E3) POL=policy_e3.py;; *) exit 2;; esac
R=results_v2/studies/B_study/r_b3/scores
set -o pipefail   # a scorer that crashes must not be hidden behind tee's exit code (the scorer exits 0 for any completed scoring, even an invalid lap: ruler_v2/score.py main())
fail(){ local rc=$? ps="${PIPESTATUS[*]}"; echo "[$(date -Is)] FAIL mode=$M track=$T step=$1 exit=$rc pipeline_exit_codes=($ps) -- aborting, later steps NOT run" >&2; exit "$rc"; }   # loud stop instead of silent continue
echo "[$(date -Is)] SCORE $M $T (use of a score track; see report/rb3_v2.md log)" >> results_v2/studies/B_study/r_b3/test_track_log.txt
CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m ruler_v2.score --method B_$M --track $T --policy $PWD/studies/B_study/$POL --results-dir $R --disturb 10 | tee -a results_v2/studies/B_study/r_b3/score_lines.txt || fail "lap2+K10 (ruler_v2.score)"
CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m ruler_v2.score --method B_$M --track $T --policy $PWD/studies/B_study/$POL --results-dir $R --offmodel --workers $W | tee -a results_v2/studies/B_study/r_b3/score_lines.txt || fail "offmodel7x40 (ruler_v2.score)"
