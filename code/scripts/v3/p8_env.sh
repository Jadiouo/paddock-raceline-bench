# source me: P8 local environment (private numba cache under the project tmp, memory cap wrapper, quiet CPU use)
W="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export TMPDIR=<SCRATCH>/p8tmp; mkdir -p "$TMPDIR"   # outside the repo on purpose: V2-S4 refuses a sandbox tmp under the repo root
export PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1
PY=<REPO>/.venv/bin/python
newcache() { local d="$TMPDIR/paddock-numba-$1"; rm -rf "$d"; mkdir -p "$d"; export NUMBA_CACHE_DIR="$d"; }
CAP="systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0 nice -n 10"
