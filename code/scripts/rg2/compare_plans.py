"""compare remote plan vs local plan: python compare_plans.py TRACK [REMOTE_DIR]  (npz keys, max abs diff, lap time);
REMOTE_DIR default data_aux/teacher (Modal); school plans are in .scratch/teacher_full"""
import sys, numpy as np
t = sys.argv[1]
a = np.load(f".scratch/rg2time/{t}/plan_cons_full.npz", allow_pickle=True)
b = np.load(f"{sys.argv[2] if len(sys.argv) > 2 else 'data_aux/teacher'}/{t}/plan_cons_full.npz", allow_pickle=True)
print(t, "keys equal:", sorted(a.files) == sorted(b.files))
for k in sorted(a.files):
    x, y = a[k], b[k]
    if x.dtype.kind in "fiu" and x.shape == y.shape:
        d = float(np.max(np.abs(x.astype(float) - y.astype(float)))) if x.size else 0.0
        sc = float(np.max(np.abs(x.astype(float)))) if x.size else 1.0
        print(f"  {k:14s} shape={x.shape} maxabs={d:.3e} rel={d/(sc or 1):.2e}" + (f"  local={float(x):.6f} modal={float(y):.6f}" if x.size == 1 else ""))
    else:
        print(f"  {k:14s} shape {x.shape} vs {y.shape} (non-numeric/mismatch)")
