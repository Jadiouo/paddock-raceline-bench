#!/usr/bin/env python3
"""Geometry-only difficulty metrics for 275 tracks (no results, no test tracks).

STATEMENT OF SCOPE (read before editing)
- This script does NOT read any result file (no eval*.json, no aux_eval, no
  report/compute_*.md, no lap-completion data of any network).
- This script does NOT open any test-track file (suzuka, monza, spa, budapest).
  The track lists are hard-coded / read from the two list files named below,
  and the script asserts that no test track is in them.
- It imports no project module.  numpy is used ONLY to read the .npz files.
- Run:  python3 -B studies/difficulty/compute_geometry_metrics.py
  (single process, one track in memory at a time).

Inputs per track (directory D = data_v2/tracks/<name>/ or data_aux/tracks/<name>/):
  D/meta.json              -> length_m, ds, N
  D/processed.npz          -> s, kappa (spline curvature, 1/m), wL, wR (m)
  D/curvature_clean.npz    -> kappa_clean (spike-cleaned curvature, 1/m)
Group lists:
  data_aux/teacher/train_set.json["usable"]  (234 light-training aux tracks)
  data_aux/teacher_retry/legal_list.txt      (20 held-out aux tracks)

Definitions (all on a common 1.000 m grid, closed track, periodic):
  Resampling: s_k = k*1.0 m, k = 0..floor(L)-1; kappa_clean, kappa, wL, wR are
  linearly interpolated (periodic) from the native grid (ds_native 0.9998-1.0 m).
  kc[k]  = kappa_clean on the grid (1/m, signed).  kr[k] = raw spline kappa.
  ks[k]  = centred 5-sample (5 m) boxcar mean of kc (periodic).
  length_m        = L = s_last + ds (native), cross-checked with meta.json length_m
  w_mean_m        = mean over grid of (wL + wR)
  w_min_m         = min over grid of (wL + wR)
  w_min_side_m    = min over grid of min(wL, wR)
  r_min_smooth5_m = 1 / max|ks|                (PRIMARY minimum turning radius)
  r_min_clean_m   = 1 / max|kc|                (no smoothing)
  r_min_raw_m     = 1 / max|kr|                (uncleaned spline; matches SDD T.5.1)
  corner segments (project "slow corner" definition, report/compute_e_cheap_criteria.md):
     runs of |kc| > 1/400 (circular); runs separated by a gap < 30 m are merged;
     peak radius of a segment = 1 / max|kc| inside it.
  n_corners_R30/R50/R100 = number of segments with peak radius < 30/50/100 m
     (R50 is the project's "slow corner" value)
  n_corners_R50_per_km = n_corners_R50 / (L/1000)
  frac_kappa_gt_1_100 / _1_50 / _1_400 = share of grid points (= share of length)
     with |kc| > 1/100, 1/50, 1/400 (radius < 100, 50, 400 m)
  mean_abs_kappa  = mean |kc| (1/m);  turn_rad_per_km = sum|kc|*1m / (L/1000)
"""
import csv
import json
import math
import os
import statistics
import bisect

import numpy as np  # only to read .npz

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

TEST_TRACKS = {"suzuka", "monza", "spa", "budapest"}
HEAVY8 = ["brandshatch", "melbourne", "oschersleben", "sakhir", "saopaulo", "sepang", "spielberg", "zandvoort"]
UNUSED9 = ["austin", "catalunya", "hockenheim", "mexicocity", "montreal", "nuerburgring", "shanghai", "sochi", "yasmarina"]
VAL4 = ["ims", "norisring", "silverstone", "moscowraceway"]

GRID = 1.0
RUN_THR = 1.0 / 400.0
GAP_MERGE_M = 30
RADII = (30.0, 50.0, 100.0)
SMOOTH_WIN = 5


def read_list(path):
    with open(path) as f:
        return f.read().split()


def interp_periodic(s, v, L, K):
    """Linear periodic interpolation of v(s) onto s_k = k*GRID, k<K."""
    se = list(s) + [s[0] + L]
    ve = list(v) + [v[0]]
    out = []
    n = len(se)
    for k in range(K):
        x = k * GRID
        j = bisect.bisect_right(se, x) - 1
        if j >= n - 1:
            j = n - 2
        if j < 0:
            j = 0
        x0, x1 = se[j], se[j + 1]
        t = (x - x0) / (x1 - x0) if x1 > x0 else 0.0
        out.append(ve[j] + t * (ve[j + 1] - ve[j]))
    return out


def boxcar(a, w):
    n = len(a)
    h = w // 2
    return [sum(a[(i + d) % n] for d in range(-h, h + 1)) / w for i in range(n)]


def corner_segments(kc):
    """Circular segments of |kc|>1/400, gaps < 30 samples merged. Returns list of peak |kappa|."""
    n = len(kc)
    mask = [abs(x) > RUN_THR for x in kc]
    if not any(mask):
        return []
    if all(mask):
        return [max(abs(x) for x in kc)]
    off = mask.index(False)               # rotate so index 0 is not in a run
    kk = [abs(kc[(off + i) % n]) for i in range(n)]
    mm = [mask[(off + i) % n] for i in range(n)]
    runs = []                              # [start, end, peak]
    i = 0
    while i < n:
        if mm[i]:
            j = i
            pk = 0.0
            while j < n and mm[j]:
                pk = max(pk, kk[j])
                j += 1
            runs.append([i, j - 1, pk])
            i = j
        else:
            i += 1
    merged = [runs[0]]
    for r in runs[1:]:
        prev = merged[-1]
        if r[0] - prev[1] - 1 < GAP_MERGE_M:
            prev[1] = r[1]
            prev[2] = max(prev[2], r[2])
        else:
            merged.append(r)
    if len(merged) > 1:
        wrap_gap = merged[0][0] + (n - 1 - merged[-1][1])
        if wrap_gap < GAP_MERGE_M:
            merged[0][0] = merged[-1][0] - n
            merged[0][2] = max(merged[0][2], merged[-1][2])
            merged.pop()
    return [r[2] for r in merged]


def metrics_for(tdir):
    with open(os.path.join(tdir, "meta.json")) as f:
        meta = json.load(f)
    p = np.load(os.path.join(tdir, "processed.npz"))
    c = np.load(os.path.join(tdir, "curvature_clean.npz"))
    s = p["s"].tolist()
    kraw = p["kappa"].tolist()
    wl = p["wL"].tolist()
    wr = p["wR"].tolist()
    kcl = c["kappa_clean"].tolist()
    assert len(s) == len(kraw) == len(wl) == len(wr) == len(kcl)
    ds_native = meta["ds"]
    L = s[-1] + ds_native
    L_meta = meta["length_m"]
    K = int(math.floor(L))
    kc = interp_periodic(s, kcl, L, K)
    kr = interp_periodic(s, kraw, L, K)
    wL = interp_periodic(s, wl, L, K)
    wR = interp_periodic(s, wr, L, K)
    ks = boxcar(kc, SMOOTH_WIN)
    wt = [a + b for a, b in zip(wL, wR)]
    akc = [abs(x) for x in kc]
    segs = corner_segments(kc)
    row = {
        "length_m": L_meta,
        "length_check_abs_diff_m": abs(L - L_meta),
        "ds_native_m": ds_native,
        "w_mean_m": sum(wt) / K,
        "w_min_m": min(wt),
        "w_min_side_m": min(min(wL), min(wR)),
        "r_min_smooth5_m": 1.0 / max(abs(x) for x in ks),
        "r_min_clean_m": 1.0 / max(akc),
        "r_min_raw_m": 1.0 / max(abs(x) for x in kr),
    }
    for R in RADII:
        row["n_corners_R%d" % int(R)] = sum(1 for pk in segs if 1.0 / pk < R)
    row["n_corners_R50_per_km"] = row["n_corners_R50"] / (L_meta / 1000.0)
    row["frac_kappa_gt_1_100"] = sum(1 for x in akc if x > 1 / 100.0) / K
    row["frac_kappa_gt_1_50"] = sum(1 for x in akc if x > 1 / 50.0) / K
    row["frac_kappa_gt_1_400"] = sum(1 for x in akc if x > 1 / 400.0) / K
    row["mean_abs_kappa_per_m"] = sum(akc) / K
    row["turn_rad_per_km"] = sum(akc) * GRID / (L / 1000.0)
    return row


def main():
    usable = read_list_json(os.path.join(ROOT, "data_aux/teacher/train_set.json"))
    heldout = read_list(os.path.join(ROOT, "data_aux/teacher_retry/legal_list.txt"))
    assert len(usable) == 234 and len(set(usable)) == 234
    assert len(heldout) == 20 and not (set(usable) & set(heldout))
    tracks = []  # (name, group, source, dir)
    for g, names in (("heavy8", HEAVY8), ("unused9", UNUSED9), ("val4", VAL4)):
        for n in names:
            tracks.append((n, g, "real", os.path.join(ROOT, "data_v2/tracks", n)))
    for g, names in (("aux_train234", usable), ("aux_heldout20", heldout)):
        for n in names:
            src = "generated" if n.startswith("gen_") else "map" if n.startswith("osm_") else None
            assert src is not None, n
            tracks.append((n, g, src, os.path.join(ROOT, "data_aux/tracks", n)))
    assert len(tracks) == 275
    assert not any(t[0] in TEST_TRACKS for t in tracks)

    rows = []
    for name, g, src, d in tracks:
        r = metrics_for(d)
        r = dict(track=name, group=g, source=src, **r)
        rows.append(r)

    cols = list(rows[0].keys())
    out_csv = os.path.join(OUT_DIR, "geometry_metrics.csv")
    with open(out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([("%.6g" % r[c]) if isinstance(r[c], float) else r[c] for c in cols])

    # group summary (min / median / max)
    metric_cols = cols[3:]
    groups = ["heavy8", "unused9", "val4", "aux_train234", "aux_heldout20"]
    out_sum = os.path.join(OUT_DIR, "group_summary.csv")
    with open(out_sum, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "n", "metric", "min", "median", "max"])
        for g in groups:
            sub = [r for r in rows if r["group"] == g]
            for m in metric_cols:
                v = [r[m] for r in sub]
                w.writerow([g, len(sub), m, "%.6g" % min(v), "%.6g" % statistics.median(v), "%.6g" % max(v)])
    print("rows:", len(rows), "->", out_csv)
    print("max length check diff (m):", max(r["length_check_abs_diff_m"] for r in rows))


def read_list_json(path):
    with open(path) as f:
        return json.load(f)["usable"]


if __name__ == "__main__":
    main()
