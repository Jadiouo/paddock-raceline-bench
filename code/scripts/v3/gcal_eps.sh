#!/usr/bin/env bash
# P8 fix round F1 (TOL-R-EPS) + F2 (V2-R12(e)).  Raw outputs go to .scratch/fix/ (git-excluded) and are NOT read by hand;
# scripts/v3/gcal_extract.py prints only the derived quantities (E; total offmodel CPU hours).  usage: gcal_eps.sh {eps|r12e}
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export TMPDIR=$HOME/Documents/paddock/.t PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1
mkdir -p "$TMPDIR" .scratch/fix
PY=$HOME/Documents/paddock/.venv/bin/python
CAP="systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 nice -n 10"
OUT=.scratch/fix/$1
mkdir -p $OUT
echo "start $(date -Is) load: $(cat /proc/loadavg)" > $OUT/summary.txt
for t in suzuka monza budapest spa; do
  case $1 in
    eps)  $CAP $PY -B -m ruler_v3.score --method reference --track $t --practice 4 --results-dir $OUT/runs > $OUT/$t.stdout 2> $OUT/$t.stderr ;;
    r12e) $CAP $PY -B -m ruler_v3.score --method reference --track $t --offmodel --disturb 0 --workers 4 --results-dir $OUT/runs > $OUT/$t.stdout 2> $OUT/$t.stderr ;;
  esac
  echo "$t rc=$? $(date -Is) load: $(cat /proc/loadavg)" >> $OUT/summary.txt
done
echo "end $(date -Is)" >> $OUT/summary.txt
