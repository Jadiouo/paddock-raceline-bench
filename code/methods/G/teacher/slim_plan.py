"""Reduce an R-B2 plan file (studies/B_study/rb2_plan.py output) to the arrays the E0 tracker (bpolicy.py) actually reads.

Why: the full file also holds the linearisation (A, B, P, Kc) used only by the MPC guard (off in E0).  Measured in the R-G smoke test:
the full sakhir plan makes the train_audited L3 artifact scan report `artifact_signature` (a windowed correlation of two state
columns with a test-track curvature profile, ncc 0.755 vs THR-SIG 0.75 -- a false positive on a TRAINING-track file), while the
slim file scans clean.  Only training-group tracks are accepted.

    python methods/G/teacher/slim_plan.py <track> <full_plan.npz> [out_dir]
"""
import sys
from pathlib import Path

import numpy as np

KEEP = ("w_X", "w_U", "w_AL", "w_K", "X", "U", "AL", "K", "s", "ds", "L", "wl", "wr", "gv", "gbest", "ev", "eF")


def main(argv):
    track, src = argv[0].strip().lower(), argv[1]
    sys.path.append(str(Path(__file__).resolve().parents[3]))
    from harness_v2 import splits
    if track not in splits.TRAIN:
        raise SystemExit("refused: teacher plans exist for training-group tracks only")
    z = np.load(src)
    out = Path(argv[2]) if len(argv) > 2 else Path(__file__).resolve().parent / "plans"
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / f"{track}.npz", **{k: z[k] for k in KEEP if k in z.files})
    print("wrote", out / f"{track}.npz")


if __name__ == "__main__":
    main(sys.argv[1:])
