#!/usr/bin/env python3
"""Independent sanity check of geometry_metrics.csv (no result files, no test tracks).
(a) min turning radius by 3-point circumscribed circle on x,y (processed.npz, points +-5 m apart)
    and on raw.csv (native ~5 m spacing), for 3 random real + 3 random aux tracks.
(b) track length vs. (i) meta.json, (ii) closed-polyline length of processed x,y,
    (iii) SDD_v2 T.5.1 table value (real tracks only; values pasted below, copied from the doc).
numpy only for reading .npz.  Run: python3 -B studies/difficulty/check_geometry_metrics.py
"""
import csv, json, math, os, random
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(os.path.abspath(__file__))


def circ_R(p0, p1, p2):
    ax, ay = p1[0] - p0[0], p1[1] - p0[1]
    bx, by = p2[0] - p1[0], p2[1] - p1[1]
    cx, cy = p2[0] - p0[0], p2[1] - p0[1]
    cross = abs(ax * by - ay * bx)
    if cross < 1e-12:
        return float("inf")
    return math.hypot(ax, ay) * math.hypot(bx, by) * math.hypot(cx, cy) / (2 * cross)


def min_R_closed(pts, stride=1):
    n = len(pts)
    return min(circ_R(pts[(i - stride) % n], pts[i], pts[(i + stride) % n]) for i in range(n))


def main():
    rows = list(csv.DictReader(open(os.path.join(HERE, "geometry_metrics.csv"))))
    by = {r["track"]: r for r in rows}
    rng = random.Random(20261130)
    real = [r["track"] for r in rows if r["source"] == "real"]
    aux = [r["track"] for r in rows if r["source"] != "real"]
    picks = rng.sample(real, 3) + rng.sample(aux, 3)

    def d(name):
        return os.path.join(ROOT, "data_v2/tracks" if name in real else "data_aux/tracks", name)

    print("(a) min radius, independent 3-point estimates")
    print("%-16s %10s %10s %10s %10s %10s" % ("track", "csv_smooth5", "csv_clean", "csv_raw", "3pt_5m_xy", "3pt_rawcsv"))
    for n in picks:
        z = np.load(os.path.join(d(n), "processed.npz"))
        pts = list(zip(z["x"].tolist(), z["y"].tolist()))
        r5 = min_R_closed(pts, 5)
        raw = []
        for line in open(os.path.join(d(n), "raw.csv")):
            if line.startswith("#") or not line.strip():
                continue
            a = line.split(",")
            raw.append((float(a[0]), float(a[1])))
        rr = min_R_closed(raw, 1)
        r = by[n]
        print("%-16s %10.2f %10.2f %10.2f %10.2f %10.2f" % (n, float(r["r_min_smooth5_m"]), float(r["r_min_clean_m"]),
                                                          float(r["r_min_raw_m"]), r5, rr))

    print("(b) length check")
    sdd = {}  # track -> (L, min total width, R_min) from the SDD_v2 T.5.1 table (docs only, test tracks skipped)
    for line in open(os.path.join(ROOT, "docs/SDD_v2.md"), encoding="utf-8"):
        c = [t.strip() for t in line.split("|")]
        if len(c) > 10 and c[1].isdigit() and c[3] in by:
            sdd[c[3]] = (float(c[6]), float(c[7]), float(c[9]))
    worst = 0.0
    for r in rows:
        z = np.load(os.path.join(d(r["track"]), "processed.npz"))
        x, y = z["x"], z["y"]
        L = float(np.sum(np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0])))))
        rel = abs(L - float(r["length_m"])) / float(r["length_m"])
        worst = max(worst, rel)
    print("max |polyline(x,y) - csv length| / length over 275 tracks: %.3e" % worst)
    for n in picks:
        print(n, "csv length", by[n]["length_m"], "SDD L:", sdd.get(n, ("-",))[0])
    dl = max(abs(float(by[n]["length_m"]) - v[0]) for n, v in sdd.items())
    dw = max(abs(float(by[n]["w_min_m"]) - v[1]) for n, v in sdd.items())
    print("SDD T.5.1 rows matched:", len(sdd), "| max |L diff| %.3f m | max |min-total-width diff| %.3f m" % (dl, dw))
    print("R_min: SDD T.5.1 (old 1 m trapezoid, unclean) vs csv r_min_raw_m")
    for n, v in sorted(sdd.items()):
        print("  %-14s SDD %6.1f  csv_raw %6.2f  csv_clean %6.2f  csv_smooth5 %6.2f" % (
            n, v[2], float(by[n]["r_min_raw_m"]), float(by[n]["r_min_clean_m"]), float(by[n]["r_min_smooth5_m"])))


if __name__ == "__main__":
    main()
