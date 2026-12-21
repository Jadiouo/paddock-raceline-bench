#!/usr/bin/env bash
# part 4: re-run of the 4 suite failures with a SHORT TMPDIR (AF_UNIX path limit), then local controls + local mutants of the v2 set
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
export TMPDIR=/tmp/p8t; mkdir -p $TMPDIR
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
find ruler_v3 ruler_v2 harness_v3 -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null
tl "BEGIN retest4"; t0=$(date +%s); newcache r4
$CAP $PY -I -B -m pytest -q -p no:cacheprovider "ruler_v3/tests/test_r_guard.py::test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity" "ruler_v3/tests/test_s_runtime.py::test_V2_S4_controller_isolation" > $O/r4_retest.out 2>&1
tl "END retest4 rc=$? wall=$(( $(date +%s) - t0 ))s"
SK=V2-T5,V2-R1,V2-S4,V2-R2,V2-T4a,V2-N8,V2-S1,V2-R10,V2-R8,V2-T1b,V2-P1,V2-P8,V2-R12,V2-R13,V2-R14,V2-R7,V2-R9
tl "BEGIN ctl"; t0=$(date +%s); newcache c4
MU_PY=$PY $CAP $PY -I -B scripts/v3/run_mutants_v2set.py control $(echo $SK | tr , ' ') V2-M5 V2-M7 V2-M11 V2-R16 --cand .scratch/cand --work .scratch/mu --out results_v3/mutation_v2set_local --jobs 2 > $O/c4_ctl.out 2>&1
tl "END ctl rc=$? wall=$(( $(date +%s) - t0 ))s"
tl "DRIVER4 DONE"
