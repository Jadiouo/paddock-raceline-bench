"""Builds the teacher-plan folder of the ten-track retraining (studies/ten_tracks/PLAN.md, "What changes").

    .venv/bin/python -B studies/ten_tracks/build_plan_dir.py [--out studies/ten_tracks/run/plans10]       (run from the repository root)

The folder holds
  * a link to every plan file of `data_aux/teacher_plans/` (the 254 auxiliary plans of the original training; links, not copies, so the bytes are the stored ones), and
  * `catalunya.npz` and `montreal.npz`, written by the existing `methods/G/teacher/slim_plan.py` (not edited) from the plans of margin 2.0 m in
    `results_v2/rg/phaseB/teacher_plans_m2.0/`.
`methods/G/teacher/plans/` (the eight plans of the heavily trained tracks) is read by `methods/G/teach.py` in addition to this folder, as in the original training.

Checks, all recorded in `plans10_manifest.json` next to the folder; the script exits with 1 if one fails:
  * the slimmed array set of each of the two plans equals the source file array by array (float equality) and drops nothing (the source holds only the arrays that
    `slim_plan.KEEP` keeps), so the slim step changes no number;
  * the eight plans of `methods/G/teacher/plans/` are byte-identical to the eight plans of the same names in the margin-2.0 folder (same plan family);
  * neither plan name is a validation or test track (`slim_plan.py` refuses everything outside the training group; checked again here).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NEW = ("catalunya", "montreal")
SRC = ROOT / "results_v2" / "rg" / "phaseB" / "teacher_plans_m2.0"
AUX = ROOT / "data_aux" / "teacher_plans"
G_PLANS = ROOT / "methods" / "G" / "teacher" / "plans"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "run" / "plans10"))
    a = ap.parse_args()
    out = Path(a.out)
    sys.path.insert(0, str(ROOT))
    from harness_v2 import splits
    ok, man = True, {"checks": {}}
    for t in NEW:
        if t not in splits.TRAIN or t in splits.TEST:
            raise SystemExit(f"refused: {t} is not a training-group track")
    if out.exists():
        shutil.rmtree(out)                      # only this script's own folder
    out.mkdir(parents=True)
    n_links = 0
    for p in sorted(AUX.glob("*.npz")):
        os.symlink(os.path.relpath(p, out), out / p.name)
        n_links += 1
    man["n_auxiliary_links"] = n_links
    for t in NEW:
        r = subprocess.run([sys.executable, "-B", str(ROOT / "methods" / "G" / "teacher" / "slim_plan.py"), t, str(SRC / f"{t}.npz"), str(out)],
                           capture_output=True, text=True, cwd=str(ROOT))
        if r.returncode != 0:
            print(r.stdout, r.stderr)
            raise SystemExit(f"slim_plan.py failed for {t}")
    sys.path.insert(0, str(ROOT / "methods" / "G" / "teacher"))
    import slim_plan as SP
    for t in NEW:
        z, s = np.load(SRC / f"{t}.npz"), np.load(out / f"{t}.npz")
        same = set(s.files) == set(z.files) and all(np.array_equal(z[k], s[k]) for k in s.files)
        drops_nothing = set(z.files) <= set(SP.KEEP)
        man["checks"][f"{t}: slimmed arrays equal the source arrays, nothing dropped"] = bool(same and drops_nothing)
        man[t] = {"source": str(SRC.relative_to(ROOT) / f"{t}.npz"), "source_sha256": sha(SRC / f"{t}.npz"), "slim_sha256": sha(out / f"{t}.npz"),
                  "arrays": sorted(s.files), "L_m": float(s["L"])}
        ok &= bool(same and drops_nothing)
    same8 = {p.name: sha(p) == sha(SRC / p.name) for p in sorted(G_PLANS.glob("*.npz"))}
    man["checks"]["the 8 plans of methods/G/teacher/plans are byte-identical to the margin-2.0 folder"] = bool(len(same8) == 8 and all(same8.values()))
    ok &= len(same8) == 8 and all(same8.values())
    man["installed8_sha256"] = {p.name: sha(p) for p in sorted(G_PLANS.glob("*.npz"))}
    man["passed"] = bool(ok)
    (out.parent / "plans10_manifest.json").write_text(json.dumps(man, indent=1))
    print(json.dumps(man["checks"], indent=1))
    print("passed" if ok else "NOT passed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
