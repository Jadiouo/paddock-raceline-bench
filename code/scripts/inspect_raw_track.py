"""Sanity report for a raw TUMFTM centerline CSV (track-agnostic).

Usage: python scripts/inspect_raw_track.py --track suzuka
Reports point count, length, widths, closure, and self-intersections of the
polyline (the figure-8 crossover bridge on Suzuka).
"""
import argparse
from pathlib import Path

import numpy as np


def seg_intersections(P, closed=True):
    """All proper intersections between non-adjacent segments of a polyline."""
    if closed:
        Q = np.vstack([P, P[:1]]) if not np.allclose(P[0], P[-1]) else P
    else:
        Q = P
    A, B = Q[:-1], Q[1:]
    n = len(A)
    out = []
    for i in range(n):
        d1 = B[i] - A[i]
        d2 = B - A
        denom = d1[0] * d2[:, 1] - d1[1] * d2[:, 0]
        w = A - A[i]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (w[:, 0] * d2[:, 1] - w[:, 1] * d2[:, 0]) / denom
            u = (w[:, 0] * d1[1] - w[:, 1] * d1[0]) / denom
        ok = (np.abs(denom) > 1e-12) & (t >= 0) & (t < 1) & (u >= 0) & (u < 1)
        for j in np.nonzero(ok)[0]:
            if j <= i:
                continue
            # skip neighbours (including wraparound)
            if j - i <= 1 or (closed and i == 0 and j == n - 1):
                continue
            out.append((i, int(j), A[i] + t[j] * d1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    a = ap.parse_args()
    f = Path(a.root) / "data" / "tracks" / a.track / "raw.csv"
    D = np.loadtxt(f, delimiter=",", comments="#")
    P = D[:, :2]
    n = len(P)
    gap = np.linalg.norm(P[0] - P[-1])
    closed_P = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(closed_P, axis=0), axis=1)
    print(f"track={a.track} file={f}")
    print(f"points={n}")
    print(f"first-last gap={gap:.3f} m (mean spacing {seg[:-1].mean():.3f} m, max {seg[:-1].max():.3f} m) "
          f"-> {'implicitly closed (gap ~ one spacing)' if gap < 2 * seg[:-1].max() else 'NOT closed'}")
    print(f"length open={seg[:-1].sum():.1f} m, length closed={seg.sum():.1f} m")
    print(f"w_right: min={D[:,2].min():.3f} max={D[:,2].max():.3f}  w_left: min={D[:,3].min():.3f} max={D[:,3].max():.3f}")
    print(f"min total width={np.min(D[:,2]+D[:,3]):.3f} m")
    X = seg_intersections(P, closed=True)
    print(f"self-intersections={len(X)}")
    cum = np.concatenate([[0], np.cumsum(seg)])
    for i, j, p in X:
        print(f"  segments ({i},{i+1}) x ({j},{(j+1)%n}) at x={p[0]:.2f} y={p[1]:.2f}; "
              f"arc-length s~{cum[i]:.0f} m and s~{cum[j]:.0f} m")


if __name__ == "__main__":
    main()
