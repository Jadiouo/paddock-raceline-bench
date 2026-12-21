"""P8 fix round F3: THR-SIG false-positive scan on the non-test tracks (SDD_v2 s.T.0.9 THR-SIG row; same protocol as v2 results_v2/gcal/scripts/f4_recheck.py fp).
21 non-test tracks x 7 deformations x 7 representations x seeds 1..8 = 8232 artifacts.  Read-only; writes only OUT.json.
usage: python3 -I -B scripts/v3/gcal_f4_scan.py OUT.json [nproc<=4]"""
import sys, json, multiprocessing, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.dont_write_bytecode = True
from ruler_v3.tests import f4_cells
from harness_v3 import splits

if __name__ == "__main__":
    out = Path(sys.argv[1]); nproc = min(4, int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    f4_cells.SEEDS = tuple(range(1, 9))
    tracks = sorted(t for t in splits.ALL if t not in splits.TEST)
    t0 = time.time()
    with multiprocessing.get_context("fork").Pool(nproc) as pool:
        rows = sum(pool.map(f4_cells.fp_work, tracks, chunksize=1), [])
    rows = [list(r) for r in rows]
    top = max(rows, key=lambda r: r[4])
    summ = {"n_artifacts": len(rows), "n_tracks": len(tracks), "seeds": list(f4_cells.SEEDS), "hits_ge_0.75": sum(r[4] >= 0.75 for r in rows),
            "max_ncc": top[4], "max_at": top, "margin_to_0.75": 0.75 - top[4], "wall_s": time.time() - t0,
            "per_seed_max": {s: max(r[4] for r in rows if r[2] == s) for s in f4_cells.SEEDS}, "rows": rows}
    json.dump(summ, open(out, "w"))
    print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1))
