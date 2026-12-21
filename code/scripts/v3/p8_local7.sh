#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
. scripts/v3/p8_env.sh
export TMPDIR=/tmp/p8t; mkdir -p $TMPDIR
O=.scratch/p8
tl() { echo "$(date +%F_%T) $*" >> $O/timeline.txt; }
find ruler_v3 ruler_v2 harness_v3 -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null
tl "BEGIN s4retest load=$(cut -d' ' -f1-3 /proc/loadavg)"; newcache a7
$CAP $PY -I -B -m pytest -q -p no:cacheprovider "ruler_v3/tests/test_s_runtime.py::test_V2_S4_controller_isolation" > $O/a7_s4.out 2>&1
tl "END s4retest rc=$?"
tl "BEGIN confirm"; newcache b7
MU_SRC=merged.json MU_CONF=confirm_local.json MU_PY=$PY $CAP $PY -I -B scripts/v3/run_mutants_v2set.py confirm --cand .scratch/cand --work .scratch/mu --out results_v3/mutation_v2set_local --jobs 2 --skip-ids V2-S1 > $O/b7_confirm.out 2>&1
tl "END confirm rc=$?"
tl "DRIVER7 DONE"
