"""Test helper: locate the figure-8 self-crossing of a processed track."""
import numpy as np


def find_crossover(track, min_gap_m=500.0):
    """Return (s_a, s_b) with s_a < s_b: arc lengths of the two centerline
    branches at the point where the centerline crosses itself, or None."""
    pts = np.c_[track.x, track.y]
    best = (1e9, None, None)
    step = 1
    for i in range(0, track.N, step):
        d = np.hypot(pts[:, 0] - pts[i, 0], pts[:, 1] - pts[i, 1])
        gap = np.abs(track.s - track.s[i])
        gap = np.minimum(gap, track.length - gap)
        d[gap < min_gap_m] = 1e9
        j = int(np.argmin(d))
        if d[j] < best[0]:
            best = (d[j], i, j)
    if best[0] > 2.0:
        return None
    i, j = sorted(best[1:])
    return float(track.s[i]), float(track.s[j])


def global_nearest_s(track, X, Y):
    """The forbidden global nearest-point projection (for demonstration in T4 only)."""
    d = np.hypot(track.x - X, track.y - Y)
    return float(track.s[int(np.argmin(d))])
