"""Analytic synthetic closed tracks (SDD_v2 T.5.4), used by V2-M4(d)(e), V2-M5(b) and V2-T4.

Each track is a parametric curve (t in [t0, t0 + 2 pi)); `raw_rows(name)` samples it at uniform ARC LENGTH of
about 5 m (N = round(L / 5) points, closed, last point not repeated) and returns rows (x, y, w_right, w_left)
with widths 4 m / 4 m.  `write_raw(name, directory)` writes `<directory>/<name>/raw.csv` in the format of the
TUMFTM files (`# x_m,y_m,w_tr_right_m,w_tr_left_m` header), ready for `ruler_v2.track.build_track`.
`CROSSINGS[name]` are the analytic crossing points (T.5.4 table, [SD]).
Only functions are added here; nothing in this module reads the implementation under test.
"""
import math
from pathlib import Path

import numpy as np

SPACING_M = 5.0
WIDTH_M = 4.0
T0 = 0.002     # FIG8 start parameter: the crossing t = 2 pi then lies 0.7 m before the first sample, on the closing (wrap) segment: s_b ~ L

_CURVES = {
    "FIG8": lambda t: (250.0 * np.sin(t), 250.0 * np.sin(t) * np.cos(t)),
    "TREFOIL": lambda t: (70.0 * (np.sin(t) + 2.0 * np.sin(2.0 * t)), 70.0 * (np.cos(t) - 2.0 * np.cos(2.0 * t))),
    "LIMACON": lambda t: (200.0 * (0.5 + np.cos(t)) * np.cos(t), 200.0 * (0.5 + np.cos(t)) * np.sin(t)),
    "OVAL": lambda t: (400.0 * np.cos(t), 200.0 * np.sin(t)),
}
_START = {"FIG8": T0, "TREFOIL": 0.0, "LIMACON": 0.0, "OVAL": 0.0}

_R3 = 1.5 * 70.0
CROSSINGS = {
    "FIG8": [(0.0, 0.0)],
    "TREFOIL": [(_R3 * math.cos(math.radians(a)), _R3 * math.sin(math.radians(a))) for a in (90.0, 210.0, 330.0)],
    "LIMACON": [(0.0, 0.0)],
    "OVAL": [],
}
NAMES = ("FIG8", "TREFOIL", "LIMACON", "OVAL")


def raw_rows(name):
    f = _CURVES[name]
    t0 = _START[name]
    td = np.linspace(t0, t0 + 2.0 * math.pi, 400001)
    x, y = f(td)
    seg = np.hypot(np.diff(x), np.diff(y))
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(cum[-1])
    n = int(round(total / SPACING_M))
    s = np.arange(n) * (total / n)
    t = np.interp(s, cum, td)
    px, py = f(t)
    w = np.full(n, WIDTH_M)
    return np.stack([px, py, w, w], axis=1)


def write_raw(name, directory):
    d = Path(directory) / name
    d.mkdir(parents=True, exist_ok=True)
    rows = raw_rows(name)
    with open(d / "raw.csv", "w") as fh:
        fh.write("# x_m,y_m,w_tr_right_m,w_tr_left_m\n")
        for r in rows:
            fh.write(f"{r[0]:.6f},{r[1]:.6f},{r[2]:.3f},{r[3]:.3f}\n")
    return d
