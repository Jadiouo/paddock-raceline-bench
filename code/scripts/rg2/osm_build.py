"""OSM highway=raceway -> auxiliary training tracks (data_aux/tracks/osm_<wayid>/).

Pipeline per connected component of raceway ways:
  exclusions (test-group names / 6 km around the four test circuits' public coordinates)  -> excluded_test_group
  drop pit lanes / service ways / kart-motocross parts, snap endpoints <= 6 m, prune spurs, contract chains,
  enumerate simple cycles, for every cycle in descending length: orient, local metric projection, 2 m resample,
  Gaussian coordinate smoothing (sigma 10 -> 40 m until |kappa| <= 0.95 kappa_kin), 5 m resample, start line at the
  longest gentle run, widths (OSM tag if present, else sampled from the TRAIN width distribution, floor 12 m,
  slope limiter), ruler preprocessing (ruler_v2.track.build_track), rule checks, signature checks.
Failures are recorded with a reason in data_aux/osm_report.json.  No test-group data is read here; the test check
goes through heldout_oracle.py (max NCC only)."""
import json
import math
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from common import ROOT, KAPPA_KIN, RAW_DS, W_MIN, NCC_AUX, LEN_MIN, LEN_MAX, RUNUP_MIN  # noqa: E402

CACHE = ROOT / ".scratch" / "osm"
TRY = ROOT / ".scratch" / "osm_try"
SEED = 20261016
DRY = "--dry" in sys.argv
SNAP_M = 6.0
TARGET_OSM = 150             # total OSM tracks to admit; existing admitted data_aux/tracks/osm_* are never rewritten, spares fill the gap in fixed-seed order
PROX_M = 3000.0              # venue-proximity guard radius
SMOOTH_SIGMAS = (10.0, 14.0, 20.0, 28.0, 40.0)

# test-group circuits: names (any language seen on OSM) and public coordinates (radius 6 km)
TEST_NAME_RE = re.compile(r"suzuka|鈴鹿|铃鹿|鈴鹿|monza|モンツァ|spa[- ]?francorchamps|francorchamps|スパ・フランコルシャン|hungaroring|"
                          r"ハンガロリンク|budapest|mogyor[oó]d|magyar nagydíj|autodromo nazionale|nazionale monza|circuit de spa", re.I)
VAL_NAME_RE = re.compile(r"indianapolis|norisring|silverstone|moscow raceway|московский рейсвей", re.I)
# validation-group circuits (public coordinates), same 6 km exclusion as the test group
VAL_SITES = [(39.7950, -86.2347), (49.4272, 11.1269), (52.0786, -1.0169), (56.0337, 36.2246)]
# not road-racing circuits: ovals, speedways, driving academies, proving grounds, rally/autocross/kart/drag/skid
NOT_TRACK_RE = re.compile(r"oval|speedway|academy|test ?course|testcourse|テストコース|試験|proving ground|övningsväg|rallisprint|"
                          r"autocross|автокрос|autocross|karting|\bkart|drag ?strip|skid ?pad|handling track|anneau de vitesse|"
                          r"driving (academy|centre|center|school)|rallycross|motocross|スピードウェイ", re.I)
DENY_WAY_IDS = {198326166, 91693872, 910651794, 30997349, 97744375, 191172211, 200854505, 1119086439}   # reviewer list
# Extension batch (name review by eye, 2026-10-16): new named candidates dropped because the name is generic / not a venue
# (turn lists, "Road Course"), a test track / handling course / smart highway / ramps, a speedway or oval venue (incl. road
# courses of ovals), drag strips, rally dirt, a proposed (unbuilt) circuit, or because the venue could not be identified (ambiguous -> out).
DENY_TRACKS = {
    "osm_1005772615", "osm_1011942069", "osm_1061184414", "osm_1131916351", "osm_115967924", "osm_149466058", "osm_273873265",
    "osm_640496290", "osm_1362831361", "osm_717955196", "osm_323649196", "osm_1177670196", "osm_1303392413", "osm_489800868",
    "osm_796521737", "osm_180617876", "osm_243204271", "osm_1536357672", "osm_260695307", "osm_297294983", "osm_182180341",
    "osm_210537849", "osm_345816065", "osm_288529113", "osm_810244075", "osm_317682155", "osm_377564192", "osm_144359489",
    "osm_1458857603", "osm_1557375603", "osm_1514087122", "osm_444205375", "osm_1540171449", "osm_461244538", "osm_96982412",
    "osm_917054622", "osm_505109409", "osm_307017434", "osm_478876097", "osm_169361659", "osm_240211101", "osm_651693293",
    "osm_387019117", "osm_180008696", "osm_1067436974", "osm_400713789", "osm_412134875", "osm_33691667", "osm_231449083",
    "osm_290177251", "osm_676510969", "osm_242987768", "osm_503107902", "osm_596603809", "osm_89374807", "osm_561657472",
    "osm_158623219", "osm_165882186", "osm_113961777", "osm_914202229", "osm_892351904", "osm_338163706", "osm_187997126",
    "osm_295452674", "osm_945572053", "osm_832058003"}
# Review 3 (2026-10-16, after viewing candidate NAMES only; name/venue-level decision, no test geometry involved):
DENY_TRACKS |= {
    "osm_1235494683",   # Sochi (same venue as training track sochi)
    "osm_138566993",    # Interlagos (same venue as training track saopaulo)
    "osm_1311879069",   # Zandvoort (same venue as training track zandvoort)
    "osm_136717490",    # Montreal (same venue as training track montreal)
    "osm_772754605",    # Mexico City (same venue as training track mexicocity)
    "osm_438021322",    # Tsukuba, duplicate of osm_110390474
    "osm_10440074",     # Willow Springs, duplicate of osm_10431309
    "osm_220556257",    # "Shennandoah Circuit", same venue as Summit Point Circuit (osm_572443699, kept)
    "osm_486868843",    # Exotics Racing Course (driving experience inside LVMS)
    "osm_198626420",    # generic / unidentifiable name ("Trkacka pateka")
    "osm_313109296",    # "Whiskey Hill Raceway": venue could not be identified (ambiguous -> out; found in the refill name review)
    "osm_346649664",    # "Circuito Principal; El Frijol": generic name (found in the refill name review)
    "osm_68045732",     # Dunsfold (Top Gear test track)
    "osm_82985183",     # Circuit Goodyear (tyre proving ground)
    "osm_98211795",     # "Sports Car/Motorcycle Racing" (generic name)
}
# Venue-proximity guard: a candidate whose centre is within PROX_M of an already admitted aux track, a training site or a
# validation site is rejected.  Training / validation site coordinates are the circuits' public coordinates (hard-coded;
# the repo's data_v2 metadata carries no lat/lon).  Test sites are NOT used here (6 km name/coordinate rule above).
TRAIN_SITES = {
    "austin": (30.1328, -97.6411), "brandshatch": (51.3569, 0.2631), "catalunya": (41.5700, 2.2611),
    "hockenheim": (49.3278, 8.5658), "melbourne": (-37.8497, 144.9680), "mexicocity": (19.4042, -99.0907),
    "montreal": (45.5000, -73.5228), "nuerburgring": (50.3356, 6.9475), "oschersleben": (52.0278, 11.2808),
    "sakhir": (26.0325, 50.5106), "saopaulo": (-23.7036, -46.6997), "sepang": (2.7608, 101.7381),
    "shanghai": (31.3389, 121.2200), "sochi": (43.4057, 39.9578), "spielberg": (47.2197, 14.7647),
    "yasmarina": (24.4672, 54.6031), "zandvoort": (52.3888, 4.5409)}
OVAL_KAPPA = 0.02            # fixed in advance: max |kappa| < 0.02 (R > 50 m everywhere) = near-oval, not a road course
TEST_SITES = [(34.8431, 136.5407), (45.6199, 9.2812), (50.4372, 5.9714), (47.5789, 19.2486)]
PIT_RE = re.compile(r"\bpit|boxen|box lane|paddock|service road|access road|\bgarage", re.I)
SKIP_SPORT = {"motocross", "rc_car", "karting", "speedway", "rallycross", "bmx", "cycling", "athletics",
              "horse_racing", "equestrian"}
LICENSE_TXT = ("Data (c) OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0: "
               "https://www.openstreetmap.org/copyright  https://opendatacommons.org/licenses/odbl/1-0/\n"
               "Derived database: geometry smoothed/resampled, widths partly sampled (see meta.json).  Internal research "
               "use; any public release must attribute OpenStreetMap contributors and keep this derived database under "
               "ODbL (share-alike).\n")


def hav_m(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742000.0 * math.asin(math.sqrt(a))


def parse_width(v):
    if v is None:
        return float("nan")
    m = re.match(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(m|meter|metres|meters)?\s*$", str(v))
    if not m:
        return float("nan")
    w = float(m.group(1).replace(",", "."))
    return w if 2.0 <= w <= 60.0 else float("nan")


def load_ways():
    ways = {}
    for f in sorted(CACHE.glob("geom_*.json")):
        for e in json.loads(f.read_text())["elements"]:
            if e["type"] == "way" and len(e.get("geometry", [])) >= 2:
                ways[e["id"]] = dict(tags=e.get("tags", {}), pts=[(g["lat"], g["lon"]) for g in e["geometry"]])
    return ways


def key(p):
    return (round(p[0], 7), round(p[1], 7))


class UF:
    def __init__(s): s.p = {}
    def f(s, a):
        s.p.setdefault(a, a)
        while s.p[a] != a:
            s.p[a] = s.p[s.p[a]]; a = s.p[a]
        return a
    def u(s, a, b): s.p[s.f(a)] = s.f(b)


def components(ways, fail):
    """Group usable ways: shared vertices + endpoint snapping.  Returns list of lists of way ids and snap pairs."""
    uf = UF()
    use = {}
    for wid, w in ways.items():
        t = w["tags"]
        if t.get("sport", "") in SKIP_SPORT:
            continue
        if t.get("area") == "yes":
            continue
        if t.get("service") in ("pit_lane", "pitlane") or PIT_RE.search(t.get("name", "") + " " + t.get("description", "")):
            fail["pit_or_service_way_dropped"] += 1
            continue
        use[wid] = w
    owner = defaultdict(list)
    for wid, w in use.items():
        for p in w["pts"]:
            owner[key(p)].append(wid)
    for k, ids in owner.items():
        for a in ids[1:]:
            uf.u(ids[0], a)
    # endpoint snapping (grid hash on endpoints only)
    eps = []
    for wid, w in use.items():
        for p in (w["pts"][0], w["pts"][-1]):
            eps.append((p[0], p[1], wid))
    grid = defaultdict(list)
    for i, (la, lo, wid) in enumerate(eps):
        grid[(int(la / 0.0001), int(lo / 0.0001))].append(i)
    snaps = []
    for i, (la, lo, wid) in enumerate(eps):
        gi, gj = int(la / 0.0001), int(lo / 0.0001)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for j in grid.get((gi + di, gj + dj), ()):
                    if j <= i:
                        continue
                    la2, lo2, wid2 = eps[j]
                    if key((la, lo)) != key((la2, lo2)) and hav_m(la, lo, la2, lo2) <= SNAP_M:
                        uf.u(wid, wid2)
                        snaps.append(((la, lo), (la2, lo2)))
    comp = defaultdict(list)
    for wid in use:
        comp[uf.f(wid)].append(wid)
    return list(comp.values()), use, snaps


def build_graph(wids, use, snaps):
    """Vertex graph.  Returns adj: key -> dict(nbr -> (edge_len_m, width, wayid)), coords: key -> (lat, lon)."""
    adj = defaultdict(dict)
    coords = {}
    for wid in wids:
        w = use[wid]
        wd = parse_width(w["tags"].get("width"))
        pts = w["pts"]
        for a, b in zip(pts[:-1], pts[1:]):
            ka, kb = key(a), key(b)
            if ka == kb:
                continue
            coords[ka] = a; coords[kb] = b
            d = hav_m(*a, *b)
            adj[ka][kb] = (d, wd, wid)
            adj[kb][ka] = (d, wd, wid)
    for a, b in snaps:
        ka, kb = key(a), key(b)
        if ka in adj and kb in adj and ka != kb:
            coords[ka] = a; coords[kb] = b
            d = hav_m(*a, *b)
            adj[ka].setdefault(kb, (d, float("nan"), -1)); adj[kb].setdefault(ka, (d, float("nan"), -1))
    return adj, coords


def prune_and_contract(adj):
    adj = {k: dict(v) for k, v in adj.items()}
    stack = [k for k, v in adj.items() if len(v) <= 1]
    while stack:
        k = stack.pop()
        if k not in adj:
            continue
        if len(adj[k]) <= 1:
            for n in list(adj[k]):
                del adj[n][k]
                if len(adj[n]) <= 1:
                    stack.append(n)
            del adj[k]
    return adj


def chains_and_cycles(adj, max_cycles=3000):
    """Contract degree-2 chains; enumerate simple cycles of the junction graph.  Returns list of vertex-key cycles."""
    if not adj:
        return []
    junc = [k for k, v in adj.items() if len(v) >= 3]
    if not junc:                                   # pure degree-2 graph: each connected piece is one cycle
        seen, cycles = set(), []
        for k0 in adj:
            if k0 in seen:
                continue
            cyc = [k0]; seen.add(k0); prev, cur = None, k0
            while True:
                nxt = [n for n in adj[cur] if n != prev]
                if not nxt:
                    break
                n = nxt[0]
                if n == k0:
                    cycles.append(cyc); break
                if n in seen:
                    break
                cyc.append(n); seen.add(n); prev, cur = cur, n
        return cycles
    jset = set(junc)
    edges = []                                     # (a, b, [vertex keys from a to b inclusive])
    used = set()
    for j in junc:
        for n in adj[j]:
            if (j, n) in used:
                continue
            path = [j, n]; used.add((j, n))
            prev, cur = j, n
            while cur not in jset:
                nx = [m for m in adj[cur] if m != prev]
                if not nx:
                    break
                prev, cur = cur, nx[0]
                path.append(cur)
            used.add((path[-1], path[-2]))
            if path[-1] in jset:
                edges.append((path[0], path[-1], path))
    # remove duplicate undirected chains
    uniq, seen = [], set()
    for a, b, p in edges:
        sig = (min(a, b), max(a, b), len(p), p[1] if a <= b else p[-2])
        if sig in seen:
            continue
        seen.add(sig); uniq.append((a, b, p))
    if len(uniq) > 60:
        return None                                # too complex
    inc = defaultdict(list)
    for ei, (a, b, p) in enumerate(uniq):
        inc[a].append(ei)
        if b != a:
            inc[b].append(ei)
    cycles, found = [], set()
    steps = [0]

    def dfs(start, cur, visited_v, used_e, path_edges):
        if len(cycles) >= max_cycles or steps[0] > 300000:
            return
        steps[0] += 1
        for ei in inc[cur]:
            if ei in used_e:
                continue
            a, b, p = uniq[ei]
            nxt = b if a == cur else a
            if nxt == start:
                fs = frozenset(path_edges + [ei])
                if fs not in found and (len(path_edges) >= 1 or a == b):
                    found.add(fs)
                    cycles.append(list(path_edges + [ei]) + [("end", cur)])
            elif nxt not in visited_v and junc.index(nxt) > junc.index(start):
                dfs(start, nxt, visited_v | {nxt}, used_e | {ei}, path_edges + [ei])

    for s in junc:
        dfs(s, s, {s}, frozenset(), [])
    out = []
    for cyc in cycles:
        eids = cyc[:-1]
        end_vertex = cyc[-1][1]
        # build the vertex sequence by walking the edges from the start junction
        # start junction = smallest index among cycle vertices (the dfs start); recover by walking
        verts = []
        cur = None
        # find start: vertex of edge0 that is shared with last edge
        a0, b0, _ = uniq[eids[0]]
        if len(eids) == 1:
            verts = list(uniq[eids[0]][2][:-1]); out.append(verts); continue
        a1, b1, _ = uniq[eids[1]]
        cur = a0 if (a0 not in (a1, b1)) else b0
        ok = True
        for ei in eids:
            a, b, p = uniq[ei]
            if a == cur:
                seg = p
            elif b == cur:
                seg = p[::-1]
            else:
                ok = False; break
            verts += seg[:-1]
            cur = seg[-1]
        if ok:
            out.append(verts)
    return out


def smooth_resample(P, spacing=2.0, sigma=10.0):
    """P (N,2) closed polyline in metres -> uniform 2 m resample (linear) -> circular Gaussian smoothing."""
    Pc = np.vstack([P, P[:1]])
    d = np.hypot(*np.diff(Pc, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(d)])
    L = u[-1]
    n = int(round(L / spacing))
    uu = np.arange(n) * (L / n)
    X = np.column_stack([np.interp(uu, u, Pc[:, 0]), np.interp(uu, u, Pc[:, 1])])
    sg = sigma / (L / n)
    Xs = np.column_stack([gaussian_filter1d(X[:, i], sg, mode="wrap") for i in range(2)])
    return Xs, L / n


def curvature_closed(X, ds):
    d1 = (np.roll(X, -1, axis=0) - np.roll(X, 1, axis=0)) / (2 * ds)
    d2 = (np.roll(X, -1, axis=0) - 2 * X + np.roll(X, 1, axis=0)) / ds ** 2
    return (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.maximum(np.hypot(d1[:, 0], d1[:, 1]), 1e-9) ** 3


def resample_even(X, spacing):
    Xc = np.vstack([X, X[:1]])
    d = np.hypot(*np.diff(Xc, axis=0).T)
    u = np.concatenate([[0.0], np.cumsum(d)])
    L = u[-1]
    n = int(round(L / spacing))
    uu = np.arange(n) * (L / n)
    return np.column_stack([np.interp(uu, u, Xc[:, 0]), np.interp(uu, u, Xc[:, 1])]), L


def pick_start(kap, ds):
    """Rotation index so that the run-up (distance to the first |kappa| >= CORNER_K) is max(250, 0.6 * run) m, or None."""
    gentle = np.abs(kap) < C.CORNER_K
    n = len(kap)
    if gentle.all():
        return None
    off = int(np.argmin(gentle))
    g = np.roll(gentle, -off)
    best, bi, run, st = 0, 0, 0, 0
    for i, v in enumerate(g):
        if v:
            if run == 0: st = i
            run += 1
            if run > best: best, bi = run, st
        else:
            run = 0
    Lr = best * ds
    if Lr < RUNUP_MIN + 5:
        return None
    runup = min(Lr - 2 * ds, max(RUNUP_MIN + 10, 0.6 * Lr))
    end = bi + best                                  # index (in rotated frame) just after the run
    s0 = end - int(runup / ds)
    return (s0 + off) % n


def sample_widths(rng, S_arr, L, wtag_arr):
    """Per-sample total width."""
    cal = json.loads((ROOT / "data_aux" / "calib_train.json").read_text())
    WM = np.array(cal["width_mean"])
    tagged = ~np.isnan(wtag_arr)
    if tagged.mean() >= 0.5:
        base = np.where(tagged, wtag_arr, np.nanmedian(wtag_arr))
        src = "osm_tag" if tagged.all() else "osm_tag_partial"
        w = gaussian_filter1d(base, 40.0 / RAW_DS, mode="wrap")
    else:
        W0 = float(rng.choice(WM) + rng.normal(0, 1.2))
        amp = float(rng.uniform(0.0, 2.5))
        ph = rng.uniform(0, 2 * math.pi, 2); per = rng.uniform(300.0, 900.0, 2)
        mod = 0.5 * (np.sin(2 * math.pi * S_arr / per[0] + ph[0]) + np.sin(2 * math.pi * S_arr / per[1] + ph[1])) * 0.5 + 0.5
        w = W0 + amp * mod
        src = "sampled_train_dist"
    raised = bool((w < W_MIN).any())
    w = np.maximum(w, W_MIN)
    return C.limit_slope(w, RAW_DS), src, raised


def process_cycle(vkeys, coords, wmap, cname, wid_main, fail_try):
    """vkeys: ordered closed vertex keys.  Returns (x, y, w, src, raised, info) or reason string."""
    lat0 = np.mean([coords[k][0] for k in vkeys]); lon0 = np.mean([coords[k][1] for k in vkeys])
    kx = 111320.0 * math.cos(math.radians(lat0)); ky = 110574.0
    P = np.array([[(coords[k][1] - lon0) * kx, (coords[k][0] - lat0) * ky] for k in vkeys])
    wv = np.array([wmap.get(k, float("nan")) for k in vkeys])
    keep = np.concatenate([[True], np.hypot(*np.diff(P, axis=0).T) > 0.05])
    P, wv = P[keep], wv[keep]
    if len(P) < 12:
        return "too_few_points"
    Pc = np.vstack([P, P[:1]])
    d = np.hypot(*np.diff(Pc, axis=0).T)
    Lraw = d.sum()
    if not (LEN_MIN * 0.97 <= Lraw <= LEN_MAX * 1.03):
        return "length_out_of_range"
    if d.max() > 700.0:
        return "huge_gap"
    for sg in SMOOTH_SIGMAS:
        Xs, ds2 = smooth_resample(P, 2.0, sg)
        kap = curvature_closed(Xs, ds2)
        if np.abs(kap).max() <= 0.95 * KAPPA_KIN:
            break
    else:
        return "min_radius"
    X5, L = resample_even(Xs, RAW_DS)
    kap5 = curvature_closed(X5, L / len(X5))
    i0 = pick_start(kap5, L / len(X5))
    if i0 is None:
        return "no_runup"
    X5 = np.roll(X5, -i0, axis=0)
    # width tags along the final samples: nearest raw vertex by arc position (raw polyline re-rooted at the same place)
    du = np.concatenate([[0.0], np.cumsum(d)])[:-1]
    rawpos = du / Lraw
    # map each final sample to raw vertex by nearest XY (cheap and robust to smoothing)
    from scipy.spatial import cKDTree
    _, nn = cKDTree(P).query(X5)
    wtag = wv[nn]
    S_arr = np.arange(len(X5)) * (L / len(X5))
    return X5, wtag, S_arr, L, sg, Lraw


def retain(rec, comp, owner_of):
    """An already admitted track whose component fails with the full geometry keeps its (partial-fetch) track."""
    own = {owner_of[w] for w in comp if w in owner_of}
    if len(own) == 1:
        rec["reason_with_full_geometry"] = rec.pop("reason")
        rec["status"] = "ok_retained_from_partial_fetch"
        rec["track"] = own.pop()
        # key order of the committed report: status, reasons_all, track, reason_with_full_geometry
        ra = rec.pop("reasons_all", None)
        rwf = rec.pop("reason_with_full_geometry"); tr = rec.pop("track")
        if ra is not None:
            rec["reasons_all"] = ra
        rec["track"] = tr; rec["reason_with_full_geometry"] = rwf
        RETAINED.add(tr)


RETAINED = set()


def centre_of(way_ids, ways, fallback=None):
    pts = [p for w in way_ids if w in ways for p in ways[w]["pts"]]
    if not pts:
        return fallback
    return (float(np.mean([p[0] for p in pts])), float(np.mean([p[1] for p in pts])))


def main(limit_components=None):
    ways = load_ways()
    print(len(ways), "ways loaded", flush=True)
    fail = defaultdict(int)
    comps, use, snaps = components(ways, fail)
    print(len(comps), "components", flush=True)
    refs_train = C.reference_signatures(sorted(__import__("harness_v2.splits", fromlist=["x"]).TRAIN))
    refs_val = C.reference_signatures(sorted(__import__("harness_v2.splits", fromlist=["x"]).VAL))
    accepted, records = [], []
    TRY.mkdir(parents=True, exist_ok=True)
    oracle = C.HeldoutOracle()
    from harness_v2 import guard as _g
    existing = {d.name for d in (ROOT / "data_aux" / "tracks").glob("osm_*")}
    assert not (existing & DENY_TRACKS), sorted(existing & DENY_TRACKS)       # denied tracks must have been removed from disk
    owner_of = {}                                  # osm way id -> existing admitted track whose geometry contains it
    for nm in existing:
        mj = json.loads((ROOT / "data_aux" / "tracks" / nm / "meta.json").read_text())
        for wid_ in mj.get("osm_way_ids", []):
            owner_of[wid_] = nm
    ex_sigs = []
    for nm in sorted(existing):
        x0, y0 = C.raw_xy(ROOT / "data_aux" / "tracks" / nm / "raw.csv")
        ex_sigs.append(_g.curvature_signature(x0, y0)[0])
    n_done = 0
    for comp in sorted(comps, key=lambda c: min(c)):
        if limit_components and n_done >= limit_components:
            break
        tot = sum(sum(hav_m(*a, *b) for a, b in zip(use[w]["pts"][:-1], use[w]["pts"][1:])) for w in comp)
        names = sorted({use[w]["tags"].get("name", "") for w in comp} - {""})
        c0 = use[comp[0]]["pts"][0]
        rec = dict(comp_min_way=min(comp), n_ways=len(comp), total_len_m=round(tot), names=names[:4], lat=c0[0], lon=c0[1])
        if tot < 2000:
            continue                                    # not a circuit candidate (kart bits etc.), not counted
        n_done += 1
        # --- test-group exclusion (names / proximity), BEFORE any geometry processing
        near = lambda sites: any(min(hav_m(*use[w]["pts"][len(use[w]["pts"]) // 2], *s) for s in sites) < 6000.0 for w in comp[:400])
        if any(TEST_NAME_RE.search(n) for n in names) or near(TEST_SITES):
            rec["status"] = "excluded_test_group"; records.append(rec); continue
        if any(VAL_NAME_RE.search(n) for n in names) or near(VAL_SITES):
            rec["status"] = "excluded_val_group"; records.append(rec); continue
        if any(NOT_TRACK_RE.search(n) for n in names) or any(w in DENY_WAY_IDS for w in comp):
            rec["status"] = "excluded_not_road_circuit"; records.append(rec); continue
        adj, coords = build_graph(comp, use, snaps)
        adj = prune_and_contract(adj)
        cyc = chains_and_cycles(adj)
        if cyc is None:
            rec["status"] = "fail"; rec["reason"] = "too_complex_graph"; retain(rec, comp, owner_of); records.append(rec); continue
        if not cyc:
            rec["status"] = "fail"; rec["reason"] = "no_closed_loop"; retain(rec, comp, owner_of); records.append(rec); continue
        # edge widths / way ids per vertex
        wmap, vway = {}, {}
        for k, nb in adj.items():
            vals = [v[1] for v in nb.values() if not math.isnan(v[1])]
            wmap[k] = float(np.mean(vals)) if vals else float("nan")
            vway[k] = next(iter(nb.values()))[2]
        # candidate cycles by descending length
        def clen(vk):
            return sum(hav_m(*coords[a], *coords[b]) for a, b in zip(vk, vk[1:] + vk[:1]))
        cyc = sorted(cyc, key=clen, reverse=True)
        reasons = defaultdict(int)
        done = False
        for vk in cyc[:12]:
            L0 = clen(vk)
            if L0 < LEN_MIN * 0.97 or L0 > LEN_MAX * 1.03:
                reasons["length_out_of_range"] += 1
                continue
            res = process_cycle(vk, coords, wmap, "", 0, reasons)
            if isinstance(res, str):
                reasons[res] += 1
                continue
            X5, wtag, S_arr, L, sg, Lraw = res
            way_ids = sorted({vway[k] for k in vk if vway.get(k, -1) > 0})
            main_way = max(way_ids, key=lambda w: len(use[w]["pts"])) if way_ids else min(comp)
            name = f"osm_{main_way}"
            rng = np.random.Generator(np.random.PCG64([SEED, main_way]))
            w, wsrc, raised = sample_widths(rng, S_arr, L, wtag)
            m, viol = C.build_and_validate(name, X5[:, 0], X5[:, 1], w / 2, w / 2, out_dir=TRY)
            if viol:
                for v in viol: reasons[v] += 1
                continue
            if m["kappa_max"] < OVAL_KAPPA:
                reasons["near_oval_kappa_max_lt_0.02"] += 1; continue
            if name in DENY_TRACKS:                     # denied clusters never enter the NCC dup lists
                accepted.append(dict(name=name, sig=None, meta=None, rec=rec, named=bool(names), denied=True, way_ids=way_ids))
                rec.update(status="excluded_not_road_circuit_review2", track=name, **{k: m[k] for k in ("length_m", "straight_frac", "longest_straight_m", "kappa_max")}); done = True
                break
            # signature checks: train duplicate, val contamination, test (oracle), earlier accepted OSM tracks
            nt, who_t = C.max_ncc(X5[:, 0], X5[:, 1], refs_train)
            nv, who_v = C.max_ncc(X5[:, 0], X5[:, 1], refs_val)
            nh = oracle.query(X5[:, 0], X5[:, 1])
            if nh > NCC_AUX:
                reasons["sig_test_ncc_gt_0.6"] += 1; continue
            if nv > NCC_AUX:
                reasons["sig_val_ncc_gt_0.6"] += 1; continue
            if nt > 0.9:
                reasons["dup_of_train_track"] += 1; continue
            if name not in existing and any(C.max_ncc(X5[:, 0], X5[:, 1], {"a": a_sig})[0] > 0.9 for a_sig in ex_sigs):
                reasons["dup_of_existing_osm_track"] += 1; continue
            if name not in existing and any(C.max_ncc(X5[:, 0], X5[:, 1], {"a": a_sig})[0] > 0.9 for a_sig in [a["sig"] for a in accepted if not a.get("denied")]):
                reasons["dup_of_other_osm_track"] += 1; continue
            from harness_v2 import guard
            sig = guard.curvature_signature(X5[:, 0], X5[:, 1])[0]
            meta_extra = dict(
                source="OpenStreetMap highway=raceway", osm_way_ids=way_ids, osm_main_way_id=main_way,
                osm_names=names, license="ODbL-1.0", attribution="(c) OpenStreetMap contributors",
                osm_snapshot="2026-10-15 (Overpass)", centre_lat_lon=[c0[0], c0[1]],
                width_source=wsrc, width_raised_to_12m=raised, smoothing_sigma_m=sg, raw_osm_length_m=round(Lraw, 1),
                n_candidate_cycles=len(cyc), max_ncc_train=round(nt, 4), ncc_val_pass=True,
                ncc_test_pass=True, pipeline="scripts/rg2/osm_build.py", metrics=m)
            accepted.append(dict(name=name, sig=sig, meta=meta_extra, rec=rec, named=bool(names), way_ids=way_ids))
            rec.update(status="valid", track=name, **{k: m[k] for k in ("length_m", "straight_frac", "longest_straight_m", "kappa_max")})
            done = True
            break
        if not done:
            rec["status"] = "fail"
            rec["reason"] = max(reasons, key=reasons.get) if reasons else "no_valid_cycle"
            rec["reasons_all"] = dict(reasons)
            retain(rec, comp, owner_of)
        records.append(rec)
        print(n_done, rec.get("status"), rec.get("track", rec.get("reason")), names[:1], flush=True)
    oracle.close()
    rng = np.random.Generator(np.random.PCG64([SEED, 999]))
    order = [int(i) for i in rng.permutation(len(accepted))]
    cand = [i for i in order if accepted[i]["named"] and not accepted[i].get("denied") and accepted[i]["name"] not in existing]
    # venue-proximity guard (admitted aux tracks + training + validation sites), evaluated in fixed-seed order
    sites = list(TRAIN_SITES.values()) + list(VAL_SITES)
    admitted = {}
    for nm in sorted(existing):
        mj = json.loads((ROOT / "data_aux" / "tracks" / nm / "meta.json").read_text())
        admitted[nm] = centre_of(mj.get("osm_way_ids", []), ways, tuple(mj["centre_lat_lon"]))
    need = TARGET_OSM - len(existing)
    chosen, prox_rej = [], {}
    for i in cand:
        a_ = accepted[i]
        ctr = centre_of(a_["way_ids"], ways)
        dmin = min([hav_m(*ctr, *s_) for s_ in sites] + [hav_m(*ctr, *c_) for c_ in admitted.values()])
        a_["centre"] = ctr
        if dmin < PROX_M:
            prox_rej[i] = dmin; continue
        if len(chosen) < need:
            chosen.append(i); admitted[a_["name"]] = ctr
    chosen = set(chosen)
    (ROOT / ".scratch" / "osm_new_candidates.txt").write_text("\n".join(
        f"{accepted[i]['name']}\t{'CHOSEN' if i in chosen else ('PROX' if i in prox_rej else 'spare')}\t{accepted[i]['centre'][0]:.4f},{accepted[i]['centre'][1]:.4f}\t"
        f"{'; '.join(accepted[i]['meta']['osm_names'])}\t{accepted[i]['meta']['metrics']['length_m']:.0f}" for i in cand) + "\n")
    print("need", need, "chosen", len(chosen), "prox_rejected", len(prox_rej), "retained", sorted(RETAINED))
    if DRY:
        return
    for i, a in enumerate(accepted):
        name = a["name"]
        if a.get("denied"):
            continue
        if name in existing:
            if a["rec"].get("status") != "ok_retained_from_partial_fetch":
                a["rec"]["status"] = "ok"
            continue                                     # existing track: untouched
        if i in prox_rej:
            a["rec"]["status"] = "valid_rejected_venue_proximity"; continue
        if i not in chosen:
            a["rec"]["status"] = "valid_not_selected_cap" if a["named"] else "valid_unnamed_not_selected"
            continue
        a["rec"]["status"] = "ok"
        dst = ROOT / "data_aux" / "tracks" / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(TRY / name, dst)
        meta = json.loads((dst / "meta.json").read_text())
        meta.update(a["meta"])
        (dst / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
        (dst / "LICENSE").write_text(LICENSE_TXT)
        mm = a["meta"]
        (dst / "SOURCE.md").write_text(
            f"# Source: OpenStreetMap highway=raceway ways {mm['osm_way_ids']}\n\n- Name tags: {mm['osm_names']}\n- Snapshot: Overpass API 2026-10-15\n"
            f"- License: ODbL 1.0, (c) OpenStreetMap contributors (see LICENSE)\n- Processing: scripts/rg2/osm_build.py (fragments joined, pit lanes/spurs removed, "
            f"Gaussian smoothing sigma={mm['smoothing_sigma_m']} m, resampled to 5 m, width {mm['width_source']}{' (floored to 12 m)' if mm['width_raised_to_12m'] else ''}).\n"
            f"- Use: auxiliary training only (data_aux), not part of the ruler hash.\n")
    out = ROOT / "data_aux" / "osm_report.json"
    out.write_text(json.dumps(records, indent=1) + "\n")
    st = defaultdict(int)
    for r in records:
        st[r["status"] + ":" + r.get("reason", "")] += 1
    print(dict(st))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else None)
