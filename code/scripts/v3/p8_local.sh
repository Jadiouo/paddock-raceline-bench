#!/usr/bin/env bash
# P8 local queue (one heavy job at a time).  Waits for the other session's flag file, then runs the stages in order.
# stage logs: .scratch/p8/*.out   timings: .scratch/p8/timeline.txt        usage: scripts/v3/p8_local.sh [stage ...]   (default: all)
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
O=.scratch/p8; mkdir -p $O
FLAG=<REPO>/.scratch/closure/test_eval.done
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
waitmem() { while :; do a=$(free -g | awk '/Mem:/{print $7}'); [ "$a" -ge 8 ] && break; tl "wait: available ${a}G < 8G"; sleep 60; done; }
stage() { local n=$1; shift; waitmem; tl "BEGIN $n"; local t0=$(date +%s); "$@"; local rc=$?; tl "END $n rc=$rc wall=$(( $(date +%s) - t0 ))s"; }
SK=V2-T5,V2-R1,V2-S4,V2-R2,V2-T4a,V2-N8,V2-S1,V2-R10,V2-R8,V2-T1b,V2-P1,V2-P8,V2-R12,V2-R13,V2-R14,V2-R7,V2-R9
st_suite()   { newcache l1; $CAP $PY -I -B -m pytest ruler_v3/tests -q -p no:cacheprovider > $O/l1_suite.out 2>&1; }
st_v3tests() { newcache l2; $CAP $PY -I -B -m pytest ruler_v3/tests_v3 -q -p no:cacheprovider > $O/l2_tests_v3.out 2>&1; }
st_probe()   { newcache l3; $CAP $PY -I -B scripts/v3/gcal_probe.py $O/probe_local_tdpm.json ruler_v3/tests -q -s -p no:cacheprovider -k "V2_T or V2_D or V2_P or V2_M" > $O/l3_probe_tdpm.out 2>&1
               newcache l3b; $CAP $PY -I -B scripts/v3/gcal_probe.py $O/probe_local_v3.json ruler_v3/tests_v3 -q -s -p no:cacheprovider > $O/l3_probe_v3.out 2>&1; }
st_cand()    { rm -rf .scratch/cand; mkdir -p .scratch/cand; git ls-files | grep -v -E "^(results_v2|data_aux)/" | rsync -a --files-from=- ./ .scratch/cand/; }
st_ctl()     { newcache l4; MU_PY=$PY $CAP $PY -I -B scripts/v3/run_mutants_v2set.py control $(echo $SK | tr , ' ') V2-M5 V2-M7 V2-M11 V2-R16 --cand .scratch/cand --work .scratch/mu --out results_v3/mutation_v2set_local --jobs 2 > $O/l4_ctl.out 2>&1; }
st_h3()      { newcache l6; $CAP $PY -I -B scripts/v3/h3_lap_timing.py $O/h3_lap_timing.json > $O/l6_h3_timing.out 2>&1; }
st_wall()    { newcache l7; $CAP $PY -I -B scripts/v3/gcal_walltime.py $O/gcal_walltime.json 5 > $O/l7_walltime.out 2>&1; }
st_v3mut()   { newcache l5; [ -e .scratch/mutants_p2.json ] && cp -n .scratch/mutants_p2.json .scratch/mutants_p2.json.p7bak; $CAP $PY -I -B scripts/v3/run_mutants.py H01 H02 H03 H04 H05 H06 H07 H08 H09 H10 H11 H12 H13 H14 H15 H16 H17 M04 M40 > $O/l5_v3mut.out 2>&1; }
[ -e "$FLAG" ] || { tl "waiting for $FLAG"; until [ -e "$FLAG" ]; do sleep 30; done; }
tl "flag present"
ST=${*:-"suite v3tests probe h3 wall v3mut cand ctl"}
for s in $ST; do stage $s st_$s; done
tl "DRIVER DONE"
