"""Check E of studies/prev_command/PLAN.md: the evaluation path of today reproduces the stored evaluation.

    .venv/bin/python -B studies/prev_command/eval_repro_check.py [--run-dir DIR] [--cr-run-dir DIR]       (run from the repository root; exit code 0 only if it passed)

The last-round network of each stored arm C run (`studies/consistent_rate/run/armC_s<seed>/ckpt_dagger8.npz`) is evaluated again on the 234 lightly trained tracks, every control step,
and compared row by row with `evalfull_C_s<seed>.json` (valid flag, failure reason, second-lap time, travelled distance; float equality).  Any difference stops the chain.
Only training tracks are evaluated; the result is `run/eval_repro_check.json`.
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", default=str(HERE / "run"))
    ap.add_argument("--cr-run-dir", default=str(ROOT / "studies" / "consistent_rate" / "run"))
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--limit", type=int, default=None, help="smoke tests only: first N tracks")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    run, cr = Path(a.run_dir), Path(a.cr_run_dir)
    EC.install(run / "track_dir")
    trs = EC.groups(True)["AUX-TRAINED"]
    if a.limit:
        trs = trs[:a.limit]
    res, ok = {}, True
    for s in a.seeds:
        w = cr / f"armC_s{s}" / "ckpt_dagger8.npz"
        stored = json.loads((cr / f"evalfull_C_s{s}.json").read_text())
        tag = stored["labels"]["dagger8"]
        old = {r["track"]: r for r in stored["rows"] if r["tag"] == tag and r["group"] == "AUX-TRAINED"}
        rows = DG.pmap(EC.job, [dict(tag="dagger8", weights=str(w.resolve()), hold=1, track=t, group="AUX-TRAINED") for t in trs], max(1, min(a.workers, 2)))
        diff = [r["track"] for r in rows if any(r[k] != old[r["track"]][k] for k in ("valid", "reason", "lap2", "s_end"))]
        res[s] = {"rows": len(rows), "differences": len(diff), "different_tracks": diff[:10], "errors": sum(1 for r in rows if r["error"]),
                  "completed_now": sum(int(r["valid"]) for r in rows), "completed_stored": sum(int(old[t]["valid"]) for t in trs)}
        ok &= not diff and res[s]["errors"] == 0
        print(f"seed {s}: {len(rows)} rows, {len(diff)} differences, errors {res[s]['errors']}", flush=True)
    (run / "eval_repro_check.json").write_text(json.dumps({"passed": bool(ok), "limit": a.limit, "seeds": res}, indent=1))
    print("passed" if ok else "NOT passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
