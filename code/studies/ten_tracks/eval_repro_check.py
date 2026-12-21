"""Check E of studies/ten_tracks/PLAN.md: the evaluation path of today reproduces stored evaluations of the original network.

    .venv/bin/python -B studies/ten_tracks/eval_repro_check.py [--run-dir DIR] [--workers N]       (run from the repository root; exit code 0 only if it passed)

Evaluation uses `studies/consistent_rate/evalcore.py` (imported).  Only non-test tracks are evaluated.  Two comparisons, float equality of valid flag, failure reason, second-lap time and travelled distance:

E1  The three checkpoints the paper uses (`studies/rg2_eval/run/v_w8{,_s1,_s2}/policy_alone.npz`), every control step (hold 1), on all 275 tracks, against the rows of
    `studies/failure_location/run/eval_location.json` (825 rows).
E2  The last-round networks of the stored arm A runs (`studies/consistent_rate/run/armA_s<seed>/ckpt_dagger8.npz`, the original training run again), on the 21 real tracks, at hold 1 and at
    hold 5, against `studies/consistent_rate/run/evalrounds_A_s<seed>.json` (126 rows).

Result: `run/eval_repro_check.json`.  Any difference or any error row stops the chain.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "studies" / "consistent_rate"))
import evalcore as EC
import dagger as DG

KEYS = ("valid", "reason", "lap2", "s_end")
V_W8 = {0: "v_w8", 1: "v_w8_s1", 2: "v_w8_s2"}


def compare(rows, stored):
    """rows: our rows with 'track'; stored: track -> stored row.  Returns the list of tracks that differ."""
    return [r["track"] for r in rows if any(r[k] != stored[r["track"]][k] for k in KEYS)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--limit", type=int, default=None, help="smoke tests only: first N tracks of every group")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    run, cr = Path(a.run_dir), ROOT / "studies" / "consistent_rate" / "run"
    w = max(1, min(a.workers, 2))
    EC.install(run / "track_dir")
    g_full, g_real = EC.groups(True), EC.groups(False)
    if a.limit:
        g_full = {k: v[:a.limit] for k, v in g_full.items()}
        g_real = {k: v[:a.limit] for k, v in g_real.items()}
    loc = json.loads((ROOT / "studies" / "failure_location" / "run" / "eval_location.json").read_text())
    res, ok = {"E1": {}, "E2": {}}, True
    for s in a.seeds:
        weights = ROOT / "studies" / "rg2_eval" / "run" / V_W8[s] / "policy_alone.npz"
        stored = {r["track"]: r for r in loc["students"] if r["kind"] == f"s{s}"}
        jobs = [dict(tag="chosen", weights=str(weights.resolve()), hold=1, track=t, group=g) for g, trs in g_full.items() for t in trs]
        rows = DG.pmap(EC.job, jobs, w)
        diff = compare(rows, stored)
        res["E1"][s] = {"rows": len(rows), "differences": len(diff), "different_tracks": diff[:10], "errors": sum(1 for r in rows if r["error"]),
                        "completed_now": sum(int(r["valid"]) for r in rows), "completed_stored": sum(int(stored[r["track"]]["valid"]) for r in rows)}
        ok &= not diff and res["E1"][s]["errors"] == 0
        print(f"E1 seed {s}: {len(rows)} rows, {len(diff)} differences, errors {res['E1'][s]['errors']}", flush=True)
    for s in a.seeds:
        weights = cr / f"armA_s{s}" / "ckpt_dagger8.npz"
        old = json.loads((cr / f"evalrounds_A_s{s}.json").read_text())
        res["E2"][s] = {}
        for h in (1, 5):
            stored = {r["track"]: r for r in old["rows"] if r["tag"] == "dagger8" and r["hold"] == h}
            jobs = [dict(tag="dagger8", weights=str(weights.resolve()), hold=h, track=t, group=g) for g, trs in g_real.items() for t in trs]
            rows = DG.pmap(EC.job, jobs, w)
            diff = compare(rows, stored)
            res["E2"][s][h] = {"rows": len(rows), "differences": len(diff), "different_tracks": diff[:10], "errors": sum(1 for r in rows if r["error"])}
            ok &= not diff and res["E2"][s][h]["errors"] == 0
            print(f"E2 seed {s} hold {h}: {len(rows)} rows, {len(diff)} differences, errors {res['E2'][s][h]['errors']}", flush=True)
    (run / "eval_repro_check.json").write_text(json.dumps({"passed": bool(ok), "limit": a.limit, "E1": res["E1"], "E2": res["E2"]}, indent=1))
    print("passed" if ok else "NOT passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
