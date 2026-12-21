"""R-B4: ruler scoring of one policy entry point with a REDUCED off-model suite (10 runs per scenario instead of 40).  專精研究，不排名.

python -m studies.B_study.rb4_score_mm --method B4_M05 --track sakhir --policy studies/B_study/mm/b4_M05.py --results-dir DIR [--koff 10] [--seed0 7100] [--workers 3]
Calls ruler_v2.score.main (the frozen scorer, non-official mode) in THIS process after wrapping `disturb.load_offmodel_cfg` so that
`runs_per_scenario` is `koff`; nothing in ruler_v2/ is modified.  The off-model seeds are given explicitly (seed0 .. seed0+koff-1, the
same for all 7 scenarios) so that every case, method and track sees the same disturbances.  The standard run (nominal lap2) is part of
the same invocation.  Appends one line to results_v2/studies/B_study/r_b4/test_track_log.txt (the use of a track is logged by the caller).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True)
    ap.add_argument("--track", required=True)
    ap.add_argument("--policy", required=True)
    ap.add_argument("--results-dir", required=True)
    ap.add_argument("--koff", type=int, default=10)
    ap.add_argument("--seed0", type=int, default=7100)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    from ruler_v2 import score, disturb as dst
    orig = dst.load_offmodel_cfg

    def patched(*args, **kw):
        c = dict(orig(*args, **kw))
        c["runs_per_scenario"] = a.koff
        return c

    dst.load_offmodel_cfg = patched
    names = dst.scenario_names()
    seeds = {"offmodel": {n: list(range(a.seed0, a.seed0 + a.koff)) for n in names}}
    sf = Path(a.results_dir) / f"_seeds_{a.seed0}_{a.koff}.json"
    sf.parent.mkdir(parents=True, exist_ok=True)
    sf.write_text(json.dumps(seeds))
    rc = score.main(["--method", a.method, "--track", a.track, "--policy", str(Path(a.policy).resolve()), "--results-dir", a.results_dir,
                     "--disturb", "0", "--offmodel", "--seeds-file", str(sf), "--workers", str(a.workers)])
    return rc


if __name__ == "__main__":
    sys.exit(main())
