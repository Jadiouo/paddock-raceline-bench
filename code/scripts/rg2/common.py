"""Shared helpers for the R-G2 auxiliary-track pipeline (OSM + parametric generator).

Everything here uses the frozen ruler's own preprocessing (ruler_v2.track.build_track) READ-ONLY; nothing in
ruler_v2/, harness_v2/, data_v2/ or RULER_V2.sha256 is modified.  Output goes to data_aux/tracks/<name>/.
No test-group data is read by this module."""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

AUX_DIR = ROOT / "data_aux" / "tracks"
V2_DIR = ROOT / "data_v2" / "tracks"

# vehicle-kinematic limit (params_v2/gt3.yaml: delta_max 0.30, lf + lr = 2.65)
WHEELBASE = 1.484 + 1.166
KAPPA_KIN = math.tan(0.30) / WHEELBASE          # 0.1165 1/m   (R_kin = 8.58 m)
R_KIN = 1.0 / KAPPA_KIN

# rule set (FIA Appendix O 7.2/7.3 + proposal rg2_more_tracks.md)
LEN_MIN, LEN_MAX = 2000.0, 7000.0
STRAIGHT_MAX = 2000.0
RUNUP_MIN = 250.0
W_MIN = 12.0
DW_20M_MAX = 1.0
STRAIGHT_K = 0.002        # |kappa| < 0.002 (R > 500 m) counts as "straight"
CORNER_K = 0.004          # run-up ends at the first |kappa| >= 0.004 (R <= 250 m)
RAW_DS = 5.0              # raw.csv point spacing of data_v2 (measured: 5.00 m on all 25 tracks)
NCC_AUX = 0.6             # stricter than THR_SIG (0.75)


def longest_run(mask):
    """Longest circular run of True (in samples)."""
    n = len(mask)
    if mask.all():
        return n
    if not mask.any():
        return 0
    off = int(np.argmin(mask))
    m = np.roll(mask, -off)
    best = run = 0
    for v in m:
        run = run + 1 if v else 0
        best = max(best, run)
    return best


def runup_m(kappa, ds):
    """Arc length from s = 0 to the first sample with |kappa| >= CORNER_K."""
    hit = np.flatnonzero(np.abs(kappa) >= CORNER_K)
    return float(hit[0] * ds) if len(hit) else float(len(kappa) * ds)


def width_stats(w, ds):
    k = max(1, int(round(20.0 / ds)))
    d = np.abs(np.roll(w, -k) - w)
    return float(w.min()), float(w.max()), float(d.max())


def track_metrics(x, y, kappa, wtot, ds):
    """Rule/statistics vector of one track (x, y, kappa at uniform spacing ds)."""
    L = len(x) * ds
    straight = np.abs(kappa) < STRAIGHT_K
    wmin, wmax, dw = width_stats(wtot, ds)
    return dict(length_m=L, straight_frac=float(straight.mean()),
                longest_straight_m=longest_run(straight) * ds,
                kappa_max=float(np.abs(kappa).max()), runup_m=runup_m(kappa, ds),
                w_min=wmin, w_max=wmax, dw_20m=dw, w_mean=float(wtot.mean()))


def min_clearance(x, y, ds, min_gap_m=100.0, step=2):
    """Min centreline distance between points whose arc gap >= min_gap_m (decimated by `step`)."""
    from scipy.spatial import cKDTree
    P = np.column_stack([x, y])[::step]
    n = len(x)
    t = cKDTree(P)
    best = 1e9
    gap_i = int(min_gap_m / (ds * step))
    # query a handful of neighbours; the first ones are the arc-adjacent samples
    k = min(60, len(P))
    d, idx = t.query(P, k=k)
    for i in range(len(P)):
        for dj, j in zip(d[i], idx[i]):
            g = abs(int(j) - i)
            g = min(g, len(P) - g)
            if g >= gap_i:
                best = min(best, dj)
                break
    return float(best)


def check_rules(m, crossings, clearance):
    """Return list of violated rule names."""
    bad = []
    if not (LEN_MIN <= m["length_m"] <= LEN_MAX): bad.append("length")
    if m["longest_straight_m"] > STRAIGHT_MAX: bad.append("longest_straight")
    if m["runup_m"] < RUNUP_MIN: bad.append("runup")
    if m["w_min"] < W_MIN - 1e-6: bad.append("width_min")
    if m["dw_20m"] > DW_20M_MAX + 1e-6: bad.append("width_slope")
    if m["kappa_max"] > KAPPA_KIN: bad.append("min_radius")
    if len(crossings): bad.append("self_intersection")
    if clearance < 12.0: bad.append("tight_clearance")
    return bad


def write_raw(d, x, y, wR, wL, header_extra=""):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "raw.csv", "w") as f:
        f.write("# x_m,y_m,w_tr_right_m,w_tr_left_m\n")
        for a, b, c, e in zip(x, y, wR, wL):
            f.write(f"{a:.6f},{b:.6f},{c:.3f},{e:.3f}\n")


def build_and_validate(name, x, y, wR, wL, out_dir=AUX_DIR):
    """Write raw.csv, run the ruler's own build_track (processed.npz / meta.json / curvature_clean.npz), then
    validate the processed track.  Returns (metrics, violations).  Raises nothing for rule failures; a
    RuntimeError inside build_track (T.5.6 cleaning infeasible) is reported as violation 'build_error'."""
    from ruler_v2 import track as trk
    d = Path(out_dir) / name
    write_raw(d, x, y, wR, wL)
    try:
        trk.build_track(name, out_dir, KAPPA_KIN)
    except Exception as e:                                       # noqa: BLE001
        return None, [f"build_error:{type(e).__name__}"]
    T = trk.load_track(name, Path(out_dir))
    wt = T.wL + T.wR
    m = track_metrics(T.x, T.y, T.kappa, wt, T.ds)
    m["n_spike_regions"] = int(T.spike_mask.any()) if T.spike_mask is not None else 0
    cr = trk.crossings(T)
    cl = min_clearance(T.x, T.y, T.ds)
    m["min_clearance_m"] = cl
    m["n_crossings"] = len(cr)
    return m, check_rules(m, cr, cl)


def limit_slope(w, ds, slope_per_m=0.04):
    """Circular lower Lipschitz envelope: w_i = min_j (w_j + slope*|i-j|)  (=> |dw| <= slope*ds per sample);
    0.04 m/m = 0.8 m per 20 m < 1 m."""
    n = len(w)
    out = w.copy()
    a = slope_per_m * ds
    for _ in range(2):
        for i in range(1, 2 * n):
            out[i % n] = min(out[i % n], out[(i - 1) % n] + a)
        for i in range(2 * n - 2, -1, -1):
            out[i % n] = min(out[i % n], out[(i + 1) % n] + a)
    return out


# ---------------------------------------------------------------- signature checks
class HeldoutOracle:
    """Context manager around scripts/rg2/heldout_oracle.py (separate -I -B process).  query(x, y) -> max NCC."""

    def __init__(self):
        import subprocess, tempfile
        self._tmp = Path(tempfile.mkdtemp(prefix="rg2-oracle-", dir=str(ROOT / ".scratch")))
        self.p = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT / "scripts" / "rg2" / "heldout_oracle.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=str(ROOT))
        assert self.p.stdout.readline().strip() == "READY"
        self.n = 0

    def query(self, x, y):
        f = self._tmp / "q.npy"
        np.save(f, np.column_stack([x, y]))
        self.p.stdin.write(str(f) + "\n"); self.p.stdin.flush()
        r = self.p.stdout.readline().strip()
        if r.startswith("ERR"):
            raise RuntimeError("oracle " + r)
        self.n += 1
        return float(r)

    def close(self):
        import shutil
        try:
            self.p.stdin.close(); self.p.wait(timeout=10)
        except Exception:                                    # noqa: BLE001
            self.p.kill()
        shutil.rmtree(self._tmp, ignore_errors=True)

    def __enter__(self): return self
    def __exit__(self, *a): self.close()


def raw_xy(path):
    a = np.loadtxt(path, delimiter=",", comments="#")
    return a[:, 0], a[:, 1]


def reference_signatures(names, base=V2_DIR):
    """Signatures (harness_v2.guard.curvature_signature) of the given data_v2 tracks.  Used only for the TRAIN
    (duplicate check) and VAL (contamination check) groups; never for the test group."""
    from harness_v2 import guard, splits
    out = {}
    for n in names:
        assert n in splits.TRAIN or n in splits.VAL, n
        x, y = raw_xy(base / n / "raw.csv")
        out[n] = guard.curvature_signature(x, y)[0]
    return out


def max_ncc(x, y, refs):
    from harness_v2 import guard
    sig = guard.curvature_signature(np.asarray(x, float), np.asarray(y, float))[0]
    best, who = 0.0, None
    for n, s in refs.items():
        v = guard.signature_ncc(sig, s)
        if v > best:
            best, who = v, n
    return best, who
