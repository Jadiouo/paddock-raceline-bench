#!/usr/bin/env bash
# Phase 1 runner: remaining baseline chains (<=4 parallel), THEN design points (<=4 workers); never both at once (<=4 solver processes total).
# The whole chain runs in one systemd-run scope (MemoryMax=12G, no swap).
# STOP flag: touch results_v2/studies/B_study/fidelity_p1/STOP
cd "$(dirname "$0")/.."
if [ -z "$FIDELITY_IN_SCOPE" ]; then export FIDELITY_IN_SCOPE=1; exec systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 bash "$0" "$@"; fi
export M3P_EXTRA="--mu-strategy monotone --mu-init 1e-2"
STOP=results_v2/studies/B_study/fidelity_p1/STOP
printf '%s\n' ${CHAIN_TRACKS:-austin catalunya spielberg nuerburgring yasmarina} | xargs -P 4 -I{} bash scripts/fidelity_chain.sh {}
[ -e "$STOP" ] && exit 0
CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.fidelity_p1 solve --tracks ${DESIGN_TRACKS:-sakhir,brandshatch,saopaulo,austin,catalunya,spielberg,nuerburgring,yasmarina} --workers 4 > results_v2/studies/B_study/fidelity_p1_design.log 2>&1
