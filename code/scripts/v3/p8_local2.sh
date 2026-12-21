#!/usr/bin/env bash
# P8 local queue part 2 (after p8_local.sh): re-run of the 11 suite failures under the corrected environment (TMPDIR outside the repo,
# no stray __pycache__), the full suite once more (final wall-clock), the tests_v3 probe (T-6/7/12/13 margins), then local mutants of the v2 set.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
until grep -q "DRIVER DONE" $O/timeline.txt; do sleep 30; done
waitmem() { while :; do a=$(free -g | awk '/Mem:/{print $7}'); [ "$a" -ge 8 ] && break; sleep 60; done; }
clean() { find ruler_v3 ruler_v2 harness_v3 -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null; }
stage() { local n=$1; shift; waitmem; clean; tl "BEGIN $n"; local t0=$(date +%s); "$@"; local rc=$?; tl "END $n rc=$rc wall=$(( $(date +%s) - t0 ))s"; }
st_probe_v3() { newcache p1; $CAP $PY -I -B scripts/v3/gcal_probe.py $O/probe_local_v3.json ruler_v3/tests_v3 -q -s -p no:cacheprovider -o enable_assertion_pass_hook=true > $O/p1_probe_v3.out 2>&1; }
st_suite2()   { newcache p2; $CAP $PY -I -B -m pytest ruler_v3/tests -q -p no:cacheprovider > $O/p2_suite2.out 2>&1; }
st_mut_local() { newcache p3; MU_PY=$PY $CAP $PY -I -B scripts/v3/run_mutants_v2set.py mutants $(cat $O/deferred_ids.txt) --cand .scratch/cand --work .scratch/mu --out results_v3/mutation_v2set_local --jobs 2 --skip-ids $(cat $O/local_skip_ids.txt) > $O/p3_mut_local.out 2>&1; }
for s in ${*:-probe_v3 suite2}; do stage $s st_$s; done
tl "DRIVER2 DONE"
