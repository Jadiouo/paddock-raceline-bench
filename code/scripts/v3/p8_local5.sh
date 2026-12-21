#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
export TMPDIR=/tmp/p8t; mkdir -p $TMPDIR
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
tl "BEGIN mutlocal"; t0=$(date +%s); newcache m5
MU_PY=$PY $CAP $PY -I -B scripts/v3/run_mutants_v2set.py mutants $(cat $O/deferred_ids.txt) --cand .scratch/cand --work .scratch/mu --out results_v3/mutation_v2set_local --jobs 2 --skip-ids V2-S1 > $O/m5_mut_local.out 2>&1
tl "END mutlocal rc=$? wall=$(( $(date +%s) - t0 ))s"
tl "DRIVER5 DONE"
