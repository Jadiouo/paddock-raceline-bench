"""Calibration statistics for the parametric generator.  Reads ONLY the 17 training tracks of data_v2
(asserted against harness_v2.splits.TRAIN; the validation and test groups are never opened here).
Output: data_aux/calib_train.json (corner / straight / width / length empirical sets)."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, V2_DIR, STRAIGHT_K  # noqa: E402
from harness_v2 import splits  # noqa: E402

TRAIN = sorted(splits.TRAIN)
MERGE_GAP_M = 25.0
MIN_THETA = 0.05
KNOT_M = 25


def decompose(kappa, ds=1.0):
    """Split a closed curvature profile into corners (|kappa_s| >= STRAIGHT_K, split at sign changes) and straights."""
    ks = uniform_filter1d(kappa, size=5, mode="wrap")
    n = len(ks)
    hit = np.abs(ks) >= STRAIGHT_K
    off = int(np.argmin(hit))              # rotate so that index 0 is a straight sample
    ks = np.roll(ks, -off)
    hit = np.roll(hit, -off)
    runs = []
    i = 0
    while i < n:
        if hit[i]:
            j = i
            while j + 1 < n and hit[j + 1]:
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    corners = []
    for a, b in runs:               # split at sign changes of the (smoothed) curvature
        seg = ks[a:b + 1]
        sg = np.sign(seg)
        cut = [0] + [t for t in range(1, len(seg)) if sg[t] != sg[t - 1]] + [len(seg)]
        for c0, c1 in zip(cut[:-1], cut[1:]):
            if c1 - c0 < 6:
                continue
            s = seg[c0:c1]
            pk = float(np.abs(s).max())
            theta = float(np.abs(s.sum()) * ds)
            t80 = int(np.argmax(np.abs(s) >= 0.8 * pk))
            t80b = int(len(s) - 1 - np.argmax(np.abs(s)[::-1] >= 0.8 * pk))
            ramp = max(0.5 * (t80 + (len(s) - 1 - t80b)) * ds, 3.0)
            corners.append(dict(a=a + c0, b=a + c1 - 1, kp=pk, theta=theta, sign=float(sg[0]), length=(c1 - c0) * ds,
                                rate=0.8 * pk / ramp))
    # merge same-sign corners separated by < MERGE_GAP_M of straight, drop fragments with a net turn < MIN_THETA
    merged = []
    for c in corners:
        if merged and c["sign"] == merged[-1]["sign"] and (c["a"] - merged[-1]["b"] - 1) * ds < MERGE_GAP_M:
            m = merged[-1]
            m["theta_sum"] = m["theta_sum"] + c["theta"]
            m["kp"] = max(m["kp"], c["kp"])
            m["b"] = c["b"]
            m["rate"] = 0.5 * (m["rate"] + c["rate"])
        else:
            merged.append(dict(c, theta_sum=c["theta"]))
    corners = []
    for m in merged:
        ext = (m["b"] - m["a"] + 1) * ds
        m["theta"] = m["theta_sum"]
        m["length"] = ext
        m["kp"] = max(m["kp"], STRAIGHT_K * 2)      # keep the true peak (upper tail of |kappa|)
        if m["theta"] >= MIN_THETA:
            corners.append(m)
    # straights: gaps between consecutive corner extents (circular)
    straights = []
    kgs = []
    dk25 = []
    for c, d in zip(corners, corners[1:] + [dict(a=corners[0]["a"] + n)]):
        g0, g1 = c["b"] + 1, d["a"]
        if g1 - g0 >= 1:
            straights.append((g1 - g0) * ds)
            kgs.append(float(ks[g0:g1].mean()))
            idx = np.arange(g0, g1 - KNOT_M, KNOT_M)           # curvature increments along straights, 25 m lag
            dk25 += [float(ks[(i + KNOT_M) % n] - ks[i % n]) for i in idx]
    same = [float(c["sign"] == d["sign"]) for c, d in zip(corners[:-1], corners[1:])]
    return corners, straights, kgs, same, dk25


def main():
    out = dict(corner_kp=[], corner_theta=[], corner_rate=[], corner_len=[], straight_len=[], straight_kg=[],
               same_sign=[], straight_dk25=[], pooled_abs_kappa=[], length=[], width_mean=[], n_corners=[], tracks=TRAIN)
    allk, alldk = [], []
    for t in TRAIN:
        assert t in splits.TRAIN
        d = V2_DIR / t
        z = np.load(d / "processed.npz")
        k = np.load(d / "curvature_clean.npz")["kappa_clean"]
        cs, ss, kg, same, dk25 = decompose(k, float(z["s"][1] - z["s"][0]))
        out["corner_kp"] += [c["kp"] for c in cs]
        out["corner_theta"] += [c["theta"] for c in cs]
        out["corner_rate"] += [c["rate"] for c in cs]
        out["corner_len"] += [c["length"] for c in cs]
        out["straight_len"] += ss
        out["straight_kg"] += kg
        out["same_sign"] += same
        out["straight_dk25"] += dk25
        out["pooled_abs_kappa"] += [float(np.abs(k).max())]
        allk.append(np.abs(k)); alldk.append(np.abs(np.diff(np.concatenate([k, k[:1]]))))
        out["length"].append(float(len(z["s"])))
        out["width_mean"].append(float((z["wL"] + z["wR"]).mean()))
        out["n_corners"].append(len(cs))
    ak, dk = np.concatenate(allk), np.concatenate(alldk)
    out["train_abs_kappa_pct"] = {str(q): float(np.percentile(ak, q)) for q in (50, 90, 95, 99, 99.9, 100)}
    out["train_abs_dkappa_ds_pct"] = {str(q): float(np.percentile(dk, q)) for q in (50, 90, 95, 99, 99.9, 100)}
    out["p_same_sign"] = float(np.mean(out["same_sign"]))
    p = ROOT / "data_aux"
    p.mkdir(exist_ok=True)
    (p / "calib_train.json").write_text(json.dumps(out, indent=1) + "\n")
    for k in ("corner_kp", "corner_theta", "corner_rate", "corner_len", "straight_len", "length"):
        a = np.array(out[k])
        print(f"{k:13s} n={len(a):4d} mean={a.mean():9.4f} p10/50/90={np.percentile(a,10):.4f}/{np.percentile(a,50):.4f}/{np.percentile(a,90):.4f}")
    print("p_same_sign", out["p_same_sign"], "corners/track", np.mean(out["n_corners"]))


if __name__ == "__main__":
    main()
