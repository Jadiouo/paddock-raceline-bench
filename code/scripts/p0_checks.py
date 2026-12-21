"""P0 track checks (SDD_v2 V2-M1..M5, M8..M11 subset that can run before P1).

Not a pytest module (formal tests are P1).  Imported by scripts/p0_tracks.py.
Reads v1 files (data/tracks, ruler.track projection) strictly read-only.
"""
import ast
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ruler_v2 import track as T2  # noqa: E402

TOL_M_L, TOL_M_W, TOL_M_S, TOL_M_X = 0.05, 0.005, 0.05, 1.0
TOL_M_HDG = 5e-3   # r4: registered in SDD T.9.1 (value unchanged from v1's literal 5e-3)
TOL_ALG = 1e-9
SDD = ROOT / "docs" / "SDD_v2.md"
# r4 (T.0.6, user-approved 2026-10-06): 7 tracks have spike regions (T.5.1 finding 2 / V2-M11(a)).
EXPECT_SPIKE = {"melbourne", "mexicocity", "shanghai", "sochi", "spa", "spielberg", "yasmarina"}
# region table per track in order of position: (length in samples, spike?, p/env).  Tracks not listed have no
# region at all (sakhir has one non-spike region).
EXPECT_REGIONS = {
    "melbourne": [(4, True, 1.253)], "mexicocity": [(3, True, 1.263)], "sochi": [(4, True, 1.264)],
    "spa": [(3, True, 1.405)], "spielberg": [(4, True, 1.308)],
    "shanghai": [(1, True, 1.362), (12, False, 1.128), (2, True, 1.221)],
    "yasmarina": [(3, True, 1.403), (4, True, 1.316), (3, True, 1.229), (2, False, 1.177),
                  (4, True, 1.231), (3, True, 1.216), (1, True, 1.244)],
    "sakhir": [(1, False, 1.164)],
}


# ----------------------------------------------------------------- SDD table
def parse_t51():
    """Parse the T.5.1 table out of the SDD (single source of truth, no transcription)."""
    txt = SDD.read_text(encoding="utf-8").split("\n")
    i0 = next(i for i, l in enumerate(txt) if l.startswith("### T.5.1"))
    i1 = next(i for i, l in enumerate(txt) if l.startswith("### T.5.2"))
    rows = {}
    for l in txt[i0:i1]:
        m = re.match(r"\| (\d+) \| (\S+) \| (\w+) \| (\S+) \| (\d+) \| ([\d.]+) \| ([\d.]+) \| "
                     r"([\d.]+) / ([\d.]+) \| ([\d.]+) \| (\d+) \| ([\d.]+) \| `([0-9a-f]{16})` \|", l)
        if m:
            g = m.groups()
            rows[g[2]] = dict(display=g[1], group={"訓練": "train", "驗證": "val", "測試": "test"}[g[3]],
                              n_raw=int(g[4]), L=float(g[5]), minw=float(g[6]), rmin=float(g[9]),
                              ncross=int(g[10]), vavg=float(g[11]), sha16=g[12])
    return rows


# ----------------------------------------------------------------- loading
def load_arrays(d):
    z = np.load(d / "processed.npz")
    a = {k: np.ascontiguousarray(z[k]) for k in T2.NPZ_KEYS}
    meta = json.loads((d / "meta.json").read_text())
    c = np.load(d / "curvature_clean.npz")
    return a, meta, c["kappa_clean"], c["spike_mask"]


class Tr:
    """Minimal track object (x, y, length) for crossings()."""
    def __init__(self, a, meta):
        self.x, self.y, self.length = a["x"], a["y"], float(meta["length_m"])


# ----------------------------------------------------------------- brute force crossings (M4b)
def crossings_bruteforce(x, y, length):
    """Independent implementation: KD-tree candidate pairs + orientation-sign proper
    intersection test + union-find clustering (different algorithm from T2.crossings_xy)."""
    N = len(x)
    ds = length / N
    P = np.stack([x, y], 1)
    Q = np.roll(P, -1, 0)
    mid = 0.5 * (P + Q)
    tree = cKDTree(mid)
    pairs = tree.query_pairs(r=1.05 * max(ds, np.hypot(*(Q - P).T).max()), output_type="ndarray")

    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    hits = []
    for i, j in pairs:
        i, j = int(i), int(j)
        g = abs(i - j)
        if min(g, N - g) * ds < T2.CROSS_MIN_ARC_GAP_M:
            continue
        a, b, c, d = P[i], Q[i], P[j], Q[j]
        o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
        if o1 * o2 < 0 and o3 * o4 < 0:
            hits.append((min(i, j), max(i, j)))
    hits = sorted(set(hits))
    parent = list(range(len(hits)))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def cd(p, q):
        g = abs(p - q)
        return min(g, N - g)
    for a in range(len(hits)):
        for b in range(a + 1, len(hits)):
            if cd(hits[a][0], hits[b][0]) < 10 and cd(hits[a][1], hits[b][1]) < 10:
                parent[find(a)] = find(b)
    groups = {}
    for k, h in enumerate(hits):
        groups.setdefault(find(k), []).append(h)
    out = []
    for g in groups.values():
        i = float(np.mean([h[0] for h in g]))
        j = float(np.mean([h[1] for h in g]))
        out.append((i * ds, j * ds))
    return sorted(out)


# ----------------------------------------------------------------- M5 window projection
def _hermite_pose(a, ds, s):
    """Accurate truth centerline (x, y, theta) at unwrapped s via cubic Hermite through the
    stored (x, y, theta) samples."""
    N = len(a["s"])
    L = N * ds
    s = s % L
    i = int(s / ds) % N
    j = (i + 1) % N
    t = (s - i * ds) / ds
    t2, t3 = t * t, t * t * t
    h00, h10, h01, h11 = 2 * t3 - 3 * t2 + 1, t3 - 2 * t2 + t, -2 * t3 + 3 * t2, t3 - t2
    out = []
    for key, tcomp in (("x", np.cos), ("y", np.sin)):
        m0 = tcomp(a["theta"][i]) * ds
        m1 = tcomp(a["theta"][j]) * ds
        out.append(h00 * a[key][i] + h10 * m0 + h01 * a[key][j] + h11 * m1)
    dth = (a["theta"][j] - a["theta"][i] + math.pi) % (2 * math.pi) - math.pi
    th = a["theta"][i] + dth * t
    return out[0], out[1], th


def window_walk(a, meta, offsets=(-1.0, 0.0, 1.0), step=0.5, laps=2):
    """V2-M5 style walk with the v1 windowed projection (stand-in until ruler_v2.track has its
    own in P1).  Returns max |s_unw - s_true|, max |n - n_true|, number of edge flags."""
    import ruler.track as v1
    trk = v1.Track("x", a, meta)
    L = trk.length
    ds = trk.ds
    ns = int(round(laps * L / step))
    worst_s = worst_n = 0.0
    edges = 0
    for n_true in offsets:
        s_prev = 0.0
        for k in range(ns + 1):
            st = k * step
            cx, cy, th = _hermite_pose(a, ds, st)
            px = cx - n_true * math.sin(th)
            py = cy + n_true * math.cos(th)
            r = trk.project(px, py, th, s_prev)
            s_prev = r["s_unw"]
            worst_s = max(worst_s, abs(r["s_unw"] - st))
            worst_n = max(worst_n, abs(r["n"] - n_true))
            edges += int(r["edge"] != 0)
    return worst_s, worst_n, edges


# ----------------------------------------------------------------- synthetic tracks
def _resample_closed(xy, spacing=5.0):
    P = np.vstack([xy, xy[:1]])
    c = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    L = c[-1]
    n = int(round(L / spacing))
    q = np.arange(n) * (L / n)
    return np.stack([np.interp(q, c, P[:, 0]), np.interp(q, c, P[:, 1])], 1)


def synth_param(kind):
    t = np.linspace(0, 2 * np.pi, 400001)[:-1]
    if kind == "FIG8":
        xy = np.stack([250 * np.sin(t), 250 * np.sin(t) * np.cos(t)], 1)
    elif kind == "TREFOIL":
        xy = np.stack([70 * (np.sin(t) + 2 * np.sin(2 * t)), 70 * (np.cos(t) - 2 * np.cos(2 * t))], 1)
    elif kind == "LIMACON":
        xy = np.stack([200 * (0.5 + np.cos(t)) * np.cos(t), 200 * (0.5 + np.cos(t)) * np.sin(t)], 1)
    elif kind == "OVAL":
        xy = np.stack([400 * np.cos(t), 200 * np.sin(t)], 1)
    else:
        raise ValueError(kind)
    return _resample_closed(xy)


SYNTH_CROSS = {
    "FIG8": [(0.0, 0.0)],
    "TREFOIL": [(0.0, 105.0), (90.93, -52.5), (-90.93, -52.5)],
    "LIMACON": [(0.0, 0.0)],
    "OVAL": [],
}


def stadium(R, straight=150.0, disp=0.0, disp_sign=+1.0):
    """Two straights + two semicircles, 5 m raw spacing; one point on a semicircle displaced
    laterally by disp (toward the circle centre when disp_sign > 0)."""
    th = np.linspace(-np.pi / 2, np.pi / 2, 20001)
    right = np.stack([straight / 2 + R * np.cos(th), R + R * np.sin(th)], 1)
    left = np.stack([-straight / 2 - R * np.cos(th), R - R * np.sin(th)], 1)
    bottom = np.stack([np.linspace(-straight / 2, straight / 2, 3001), np.zeros(3001)], 1)
    top = np.stack([np.linspace(straight / 2, -straight / 2, 3001), np.full(3001, 2 * R)], 1)
    pts = np.vstack([bottom[:-1], right[:-1], top[:-1], left[:-1]])
    xy = _resample_closed(pts)
    if disp:
        c = np.array([straight / 2, R])
        # pick the raw point nearest the apex of the right semicircle
        k = int(np.argmin(np.hypot(*(xy - np.array([straight / 2 + R, R])).T)))
        v = c - xy[k]
        v /= np.hypot(*v)
        xy[k] = xy[k] + disp_sign * disp * v
    return xy


def write_raw(path, xy, w=4.0):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write("# x_m,y_m,w_tr_right_m,w_tr_left_m\n")
        for x, y in xy:
            f.write(f"{x:.6f},{y:.6f},{w:.3f},{w:.3f}\n")


# ----------------------------------------------------------------- V2-M2(vi) r4: exact integral
_XG16, _WG16 = np.polynomial.legendre.leggauss(16)


def m2vi_exact(raw_path, a):
    """V2-M2(vi) r4.  Rebuild the periodic cubic spline from raw.csv (v1 preprocess, section 4.1.1), invert s -> u by
    Newton, then (a) max_i |wrap(theta_{i+1}-theta_i) - I_i|/ds with I_i = int kappa(u)|r'(u)| du over the sample
    interval (16-pt Gauss-Legendre per knot-split piece); (b) stored kappa_i / theta_i vs the spline at u_i
    (kappa normalised by max|kappa|).  Returns (a, b_kappa, b_theta)."""
    from scipy.interpolate import CubicSpline
    raw = np.loadtxt(raw_path, delimiter=",", comments="#")
    pts = raw[:, :2]
    n_raw = len(pts)
    chord = np.hypot(*(np.roll(pts, -1, axis=0) - pts).T)
    u = np.concatenate([[0.0], np.cumsum(chord)])
    T = float(u[-1])
    cs = CubicSpline(u, np.vstack([pts, pts[:1]]), bc_type="periodic")
    seg = T2._gl_arclength(cs, u[:-1], u[1:])
    S_knot = np.concatenate([[0.0], np.cumsum(seg)])
    s = a["s"]
    N = len(s)
    ds = float(s[1] - s[0])
    k = np.clip(np.searchsorted(S_knot, s, side="right") - 1, 0, n_raw - 1)
    uk = u[k]
    uq = uk + (s - S_knot[k]) * (chord[k] / seg[k])
    for _ in range(6):
        aa = S_knot[k] + T2._gl_arclength(cs, uk, uq)
        d1 = cs(uq, 1)
        uq = uq - (aa - s) / np.hypot(d1[:, 0], d1[:, 1])

    def kd(uu):
        d1 = cs(uu, 1)
        d2 = cs(uu, 2)
        sp = np.hypot(d1[:, 0], d1[:, 1])
        return (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / sp ** 3, sp, np.arctan2(d1[:, 1], d1[:, 0])

    kn = np.concatenate([u[:-1], u[:-1] + T, u[:-1] + 2 * T])
    uend = np.append(uq[1:], uq[0] + T)
    I = np.zeros(N)
    for i in range(N):
        cut = kn[(kn > uq[i]) & (kn < uend[i])]
        ps = np.concatenate([[uq[i]], cut, [uend[i]]])
        tot = 0.0
        for lo, hi in zip(ps[:-1], ps[1:]):
            h = 0.5 * (hi - lo)
            uu = 0.5 * (hi + lo) + h * _XG16
            kap, sp, _ = kd(uu % T)
            tot += float((kap * sp * _WG16).sum()) * h
        I[i] = tot
    dth = np.angle(np.exp(1j * (np.roll(a["theta"], -1) - a["theta"])))
    ea = float(np.max(np.abs(dth - I)) / ds)
    kap, _, th = kd(uq % T)
    ekb = float(np.max(np.abs(a["kappa"] - kap)) / np.max(np.abs(kap)))
    etb = float(np.max(np.abs(np.angle(np.exp(1j * (a["theta"] - th))))))
    return ea, ekb, etb


# ----------------------------------------------------------------- per-track analysis
def analyse_track(args):
    """Worker: all per-track measurements + checks.  args = (data_dir, name, expect, kappa_kin)."""
    data_dir, name, exp, kin = args
    d = Path(data_dir) / name
    a, meta, kc, mask = load_arrays(d)
    res = dict(name=name, fails=[])
    L = float(meta["length_m"])
    N = int(meta["N"])
    ds = L / N
    x, y, s = a["x"], a["y"], a["s"]
    # M1
    rawb = (d / "raw.csv").read_bytes()
    sha = hashlib.sha256(rawb).hexdigest()
    if not (sha.startswith(exp["sha16"]) and sha == meta["raw_sha256"]):
        res["fails"].append("M1 sha")
    src = (d / "SOURCE.md").read_text()
    if "e59595d1f3573b30d1ded6a08984935b957688e0" not in src or sha not in src or not (d / "LICENSE").stat().st_size:
        res["fails"].append("M1 SOURCE/LICENSE")
    # M2
    chord = np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0])))
    res.update(L=L, N=N, max_gap=float(chord.max()), mean_gap=float(chord.mean()), ds=ds)
    if chord.max() > 1.0 + 1e-9:
        res["fails"].append("M2(i) spacing")
    if abs(L - N * ds) >= 1e-9 or N * 1.0 < L:
        res["fails"].append("M2(ii)")
    if abs(L - exp["L"]) > TOL_M_L:
        res["fails"].append(f"M2(iii) L {L:.2f} vs {exp['L']}")
    minw = float((a["wL"] + a["wR"]).min())
    res["minw"] = minw
    if abs(minw - exp["minw"]) > TOL_M_W:
        res["fails"].append(f"M2(iv) minw {minw:.4f} vs {exp['minw']}")
    if not (a["wL"].min() > 2.0 and a["wR"].min() > 2.0):
        res["fails"].append("M2(v) w<=2")
    ea, ekb, etb = m2vi_exact(d / "raw.csv", a)
    res["m2vi"], res["m2vi_bk"], res["m2vi_bth"] = ea, ekb, etb
    if ea >= TOL_M_HDG:
        res["fails"].append(f"M2(vi)(a) {ea:.3e}")
    if ekb > TOL_ALG or etb > TOL_ALG:
        res["fails"].append(f"M2(vi)(b) kappa {ekb:.3e} theta {etb:.3e}")
    if not all(np.all(np.isfinite(v)) for v in (*a.values(), kc)):
        res["fails"].append("M2(vii)")
    # curvature R_min
    res["rmin_raw"] = float(1.0 / np.abs(a["kappa"]).max())
    res["rmin_clean"] = float(1.0 / np.abs(kc).max())
    res["rmin_tab"] = exp["rmin"]
    if abs(res["rmin_raw"] - exp["rmin"]) > 0.05:
        res["fails"].append(f"T51 Rmin {res['rmin_raw']:.2f} vs {exp['rmin']}")
    # crossings
    cr = T2.crossings(Tr(a, meta))
    bf = crossings_bruteforce(x, y, L)
    res["cross"] = [(c["s_a"], c["s_b"], c["angle_deg"]) for c in cr]
    res["ncross"] = len(cr)
    if len(cr) != exp["ncross"]:
        res["fails"].append(f"M4(a) {len(cr)} vs {exp['ncross']}")
    if len(bf) != len(cr) or any(abs(p[0] - q["s_a"]) > TOL_M_X or abs(p[1] - q["s_b"]) > TOL_M_X
                                 for p, q in zip(bf, cr)):
        res["fails"].append(f"M4(b) bruteforce {bf}")
    if name == "suzuka" and len(cr) == 1:
        res["suzuka_err"] = (abs(cr[0]["s_a"] - 2545.8), abs(cr[0]["s_b"] - 4923.5))
        if max(res["suzuka_err"]) > TOL_M_X:
            res["fails"].append("M4(c)")
    # M10 band overlap
    w = a["wL"] + a["wR"]
    P = np.stack([x, y], 1)
    prs = cKDTree(P).query_pairs(r=float(w.max()), output_type="ndarray")
    gi = np.abs(prs[:, 0] - prs[:, 1])
    gap = np.minimum(gi, N - gi) * ds
    prs, gap = prs[gap >= 100.0], gap[gap >= 100.0]
    dist = np.hypot(*(P[prs[:, 0]] - P[prs[:, 1]]).T)
    res["overlap_pairs"] = int(np.sum(dist < 0.5 * (w[prs[:, 0]] + w[prs[:, 1]])))
    # M11 spikes (r4: SDD T.5.6 / V2-M11 with expansion, net-turn preservation, constant mask sign)
    kr, sr = T2.raw_circumscribed_curvature(d / "raw.csv", L)
    regs = T2.detect_spikes(s, a["kappa"], kr, sr, kin)
    spikes = [g for g in regs if g["spike"]]
    res["n_regions"] = len(regs)
    res["n_spike"] = len(spikes)
    res["regions"] = [(round(float(g["length"]), 1), round(float(g["ratio"]), 3), bool(g["spike"])) for g in regs]
    res["hairpin"] = any(not g["spike"] for g in regs)
    res["kr_max"] = float(kr.max())
    # (a) region-by-region against the T.5.1 finding-2 table
    expr = EXPECT_REGIONS.get(name, [])
    got = [(int(round(g["length"])), bool(g["spike"]), float(g["ratio"])) for g in regs]
    if len(got) != len(expr) or any(g[0] != e[0] or g[1] != e[1] or abs(g[2] - e[2]) > 0.006
                                    for g, e in zip(got, expr)):
        res["fails"].append(f"M11(a) regions {got} != {expr}")
    # true hairpins kept: every non-spike region has spike_mask False within +-6 m
    for g in regs:
        if g["spike"]:
            continue
        i_lo = min(r["start"] for r in g["runs"])
        i_hi = max(r["start"] + r["n"] - 1 for r in g["runs"])
        w6 = int(round(6.0 / ds))
        ii = np.arange(i_lo - w6, i_hi + w6 + 1) % N
        if mask[ii].any():
            res["fails"].append(f"M11(a) mask within 6 m of kept region at s={s[g['runs'][0]['ipk']]:.1f}")
    if res["n_spike"] and not mask.any() or (not res["n_spike"] and mask.any()):
        res["fails"].append("M11 mask/spike inconsistent")
    res["net_dev"] = 0.0
    res["mask_sign_flips"] = 0
    res["max_clean_ratio"] = 0.0
    if not spikes:
        if not (np.array_equal(kc, a["kappa"]) and not mask.any()):
            res["fails"].append("M11(b) clean != kappa")
    else:
        if not np.array_equal(kc[~mask], a["kappa"][~mask]):
            res["fails"].append("M11(b) outside mask changed")
        kc2, mk2, info = T2.clean_curvature(s, a["kappa"], a["theta"], regs, True)
        if not (np.array_equal(kc2, kc) and np.array_equal(mk2, mask)):
            res["fails"].append("M11 stored curvature_clean != clean_curvature()")
        res["mask_info"] = [(int(m["n"]), int(m["n_expand"])) for m in info]
        for m in info:
            ii = m["idx"]
            if np.abs(kc[ii]).max() > 1.1 * m["env"] + 1e-15:
                res["fails"].append("M11(b) clamp in mask")
            res["max_clean_ratio"] = max(res["max_clean_ratio"], float(np.abs(kc[ii]).max() / (1.1 * m["env"])))
            flips = int(np.sum(np.diff(np.sign(kc[ii])) != 0))
            res["mask_sign_flips"] += flips
            if flips:
                res["fails"].append("M11(b') sign flip inside a mask")
            dev = abs(float(kc[ii].sum() - a["kappa"][ii].sum()) * ds)
            res["net_dev"] = max(res["net_dev"], dev)
            if dev >= 1e-9:
                res["fails"].append(f"M11 net turn deviates {dev:.3e} rad")
        if np.abs(kc[mask]).max() > 1.1 * kr.max() + 1e-12:
            res["fails"].append("M11(b) max |clean| in mask > 1.1 max raw")
    # M5
    ws, wn, ed = window_walk(a, meta)
    res.update(m5_s=ws, m5_n=wn, m5_edge=ed)
    if ws >= TOL_M_S or wn >= TOL_M_S or ed:
        res["fails"].append(f"M5 s{ws:.3g} n{wn:.3g} edge{ed}")
    return res


# ----------------------------------------------------------------- synthetic checks
def synth_checks(tmp, kin):
    """V2-M4(d)(e), V2-M5(b) on FIG8/TREFOIL/LIMACON/OVAL; V2-M11(c) on stadium tracks."""
    lines, fails = [], []
    tmp = Path(tmp)
    for kind in ("FIG8", "TREFOIL", "LIMACON", "OVAL"):
        write_raw(tmp / kind / "raw.csv", synth_param(kind))
        meta, regs, kr, sr = T2.build_track(kind, tmp, kin)
        a, m, kc, mask = load_arrays(tmp / kind)
        cr = T2.crossings(Tr(a, m))
        bf = crossings_bruteforce(a["x"], a["y"], m["length_m"])
        exp = SYNTH_CROSS[kind]
        ok = len(cr) == len(exp) == len(bf)
        maxerr = 0.0
        used = set()
        for c in cr:
            pa = _lin_pose(a, c["s_a"], m["length_m"])
            pb = _lin_pose(a, c["s_b"], m["length_m"])
            dists = [math.hypot(pa[0] - e[0], pa[1] - e[1]) for e in exp]
            k = int(np.argmin(dists)) if dists else -1
            if k < 0 or k in used:
                ok = False
                continue
            used.add(k)
            e = exp[k]
            maxerr = max(maxerr, dists[k], math.hypot(pb[0] - e[0], pb[1] - e[1]),
                         math.hypot(pa[0] - pb[0], pa[1] - pb[1]))
        ok = ok and maxerr <= TOL_M_X
        ws, wn, ed = window_walk(a, m, offsets=(-3.0, -1.0, 0.0, 1.0, 3.0)) if kind != "OVAL" else \
            window_walk(a, m, offsets=(-3.0, -1.0, 0.0, 1.0, 3.0))
        ok5 = ws < TOL_M_S and wn < TOL_M_S and ed == 0
        lines.append(f"{kind:8s} L={m['length_m']:.1f} crossings={len(cr)} (expected {len(exp)}, brute {len(bf)}) "
                     f"max pos err={maxerr:.3f} m  M5(b): max|ds|={ws:.2e} max|dn|={wn:.2e} edge={ed}  "
                     f"Rmin={1/np.abs(a['kappa']).max():.1f}  "
                     + ("OK" if ok and ok5 else "FAIL"))
        if kind == "FIG8":
            lines[-1] += f"  s_b/L={cr[0]['s_b']/m['length_m']:.4f} s_a={cr[0]['s_a']:.2f}"
        if not (ok and ok5):
            fails.append(kind)
    # M11(c) stadium (r4): (i) R=7 hairpin; (ii) R=60 displaced 1.0 / 0.3 m, BOTH directions must pass;
    # extra: R=200 displaced 1.0 m both directions (mask-expansion regression, T.5.6 step 6(b)).
    cases = [("(i) R=7 hairpin", 7.0, 0.0), ("(ii) R=60 disp 1.0", 60.0, 1.0),
             ("(ii) R=60 disp 0.3", 60.0, 0.3), ("(extra) R=200 disp 1.0", 200.0, 1.0)]
    for tag, R, disp in cases:
        for sign in ((+1.0,) if disp == 0.0 else (+1.0, -1.0)):
            name = f"STAD_{R:g}_{disp:g}_{'in' if sign > 0 else 'out'}"
            write_raw(tmp / name / "raw.csv", stadium(R, disp=disp, disp_sign=sign))
            meta, regs, kr, sr = T2.build_track(name, tmp, kin)
            a, m, kc, mask = load_arrays(tmp / name)
            ds = float(a["s"][1] - a["s"][0])
            ns = sum(g["spike"] for g in regs)
            rmin = 1 / np.abs(a["kappa"]).max()
            env = max([g["env"] for g in regs if g["spike"]] or [0])
            _, mk2, info = T2.clean_curvature(a["s"], a["kappa"], a["theta"], regs, True)
            dev = max([abs(float(kc[i["idx"]].sum() - a["kappa"][i["idx"]].sum()) * ds) for i in info] or [0.0])
            flips = sum(int(np.sum(np.diff(np.sign(kc[i["idx"]])) != 0)) for i in info)
            lens = [float(g["length"]) for g in regs]
            if R == 7.0:
                ok = (len(regs) == 2 and ns == 0 and all(6.0 < l <= math.pi * R + 1e-9 for l in lens)
                      and not mask.any() and np.array_equal(kc, a["kappa"]))
            elif disp == 1.0:
                ok = (ns == 1 and np.abs(kc).max() <= 1.1 * env + 1e-12 and dev < 1e-9 and flips == 0
                      and np.array_equal(kc[~mask], a["kappa"][~mask]))
            else:
                ok = len(regs) == 0 and ns == 0
            direction = "" if disp == 0.0 else (" displaced toward centre" if sign > 0 else " displaced outward")
            lines.append(f"stadium {tag}{direction}: spline Rmin={rmin:.2f} m, regions={len(regs)} spikes={ns} "
                         f"(len m, p/env)={[(round(float(g['length']), 1), round(float(g['ratio']), 2)) for g in regs]} "
                         f"max|kappa_clean|={np.abs(kc).max():.4f} vs 1.1*env={1.1*env:.4f}  "
                         f"mask expansions={[i['n_expand'] for i in info]} mask samples={[i['n'] for i in info]} "
                         f"net-turn dev={dev:.1e} rad sign flips={flips}  " + ("OK" if ok else "FAIL"))
            if not ok:
                fails.append(f"stadium {tag}{direction}")
    # step 6 overlap must raise (never merge silently)
    name = "STAD_60_1_in"
    a, m, kc, mask = load_arrays(tmp / name)
    regs = T2.detect_spikes(a["s"], a["kappa"], *T2.raw_circumscribed_curvature(tmp / name / "raw.csv", m["length_m"]), kin)
    try:
        T2.clean_curvature(a["s"], a["kappa"], a["theta"], regs + regs)
        raised = False
    except RuntimeError:
        raised = True
    lines.append(f"overlapping spike masks raise RuntimeError: {'OK' if raised else 'FAIL'}")
    if not raised:
        fails.append("overlap does not raise")
    return lines, fails


def _lin_pose(a, s, L):
    N = len(a["s"])
    ds = L / N
    s = s % L
    i = int(s / ds) % N
    j = (i + 1) % N
    f = (s - i * ds) / ds
    return a["x"][i] + (a["x"][j] - a["x"][i]) * f, a["y"][i] + (a["y"][j] - a["y"][i]) * f


# ----------------------------------------------------------------- V2-M9 AST scan
def m9_scan(names):
    hits = []
    files = [p for p in (ROOT / "ruler_v2").rglob("*.py") if "tests" not in p.parts] + \
            [p for p in (ROOT / "harness_v2").rglob("*.py") if p.name != "splits.py"]
    for p in files:
        tree = ast.parse(p.read_text())
        doc = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body \
                    and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant):
                doc.add(id(n.body[0].value))
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc:
                v = n.value.lower()
                for t in names:
                    if t in v:
                        hits.append((str(p.relative_to(ROOT)), n.lineno, t, n.value))
    return files, hits
