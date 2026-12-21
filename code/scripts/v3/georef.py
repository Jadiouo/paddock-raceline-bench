"""Register TUMFTM local centerline to the Earth via rigid(+scale) fit to OSM raceway geometry.
Only transform params + residuals are saved (no OSM geometry in git). OSM cache lives in .scratch/ (untracked).
Usage: python3 -I -B scripts/v3/georef.py <track> [<track>...]   |  all
Test-group tracks: output goes to (untracked) .scratch/protected_logs/ only; stdout shows pass/fail only.
"""
import sys, os, json, time, math, urllib.request, urllib.parse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo
from scipy.spatial import cKDTree
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TEST = {'suzuka', 'monza', 'spa', 'budapest'}
# approximate circuit centres (from memory; validated only by registration residual)
APPROX = dict(austin=(30.1328,-97.6411), brandshatch=(51.3569,0.2631), budapest=(47.5789,19.2486),
 catalunya=(41.5700,2.2611), hockenheim=(49.3278,8.5658), ims=(39.7950,-86.2347), melbourne=(-37.8497,144.9680),
 mexicocity=(19.4042,-99.0907), montreal=(45.5017,-73.5228), monza=(45.6156,9.2811), moscowraceway=(56.0366,36.2248),
 norisring=(49.4272,11.1264), nuerburgring=(50.3356,6.9475), oschersleben=(52.0259,11.2763), sakhir=(26.0325,50.5106),
 saopaulo=(-23.7036,-46.6997), sepang=(2.7608,101.7381), shanghai=(31.3389,121.2197), silverstone=(52.0786,-1.0169),
 sochi=(43.4057,39.9578), spa=(50.4372,5.9714), spielberg=(47.2197,14.7647), suzuka=(34.8431,136.5407),
 yasmarina=(24.4672,54.6031), zandvoort=(52.3888,4.5409))
OVP = ['https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass-api.de/api/interpreter',
       'https://overpass.kumi.systems/api/interpreter']
UA = 'paddock-v3-research/0.1 (academic project; contact@example.invalid)'
def fetch_osm(name, half_km=4.5, kind='raceway'):
    cache = os.path.join(ROOT, '.scratch', 'osm', name + ('' if kind == 'raceway' else '_' + kind) + '.json')
    if os.path.exists(cache): return json.load(open(cache))
    lat, lon = APPROX[name]
    dl = half_km/111.0; dn = half_km/(111.0*math.cos(math.radians(lat)))
    bb = f'({lat-dl},{lon-dn},{lat+dl},{lon+dn})'
    if kind == 'raceway':
        q = f'[out:json][timeout:60];(way["highway"="raceway"]{bb};way["leisure"="track"]["sport"~"motor|racing|karting"]{bb};);out geom;'
    else:   # street circuit fallback: ordinary roads
        q = f'[out:json][timeout:60];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|living_street)$"]{bb};out geom;'
    last = None
    for attempt in range(6):
        for u in OVP:
            try:
                req = urllib.request.Request(u, data=urllib.parse.urlencode({'data': q}).encode(), headers={'User-Agent': UA})
                r = urllib.request.urlopen(req, timeout=90).read()
                d = json.loads(r); break
            except Exception as e:
                last = e; d = None
        if d is not None: break
        time.sleep(5*(attempt+1))
    if d is None: raise RuntimeError(f'overpass failed: {last}')
    os.makedirs(os.path.dirname(cache), exist_ok=True); json.dump(d, open(cache, 'w'))
    return d
def osm_points(d, lon0, step=3.0):
    pts = []
    for el in d['elements']:
        g = el.get('geometry')
        if not g or len(g) < 2: continue
        la = np.array([p['lat'] for p in g]); lo = np.array([p['lon'] for p in g])
        x, y = geo.fwd(la, lo, lon0)
        for i in range(len(x)-1):
            L = math.hypot(x[i+1]-x[i], y[i+1]-y[i]); k = max(1, int(L/step))
            t = np.arange(k)/k
            pts.append(np.column_stack([x[i]+t*(x[i+1]-x[i]), y[i]+t*(y[i+1]-y[i])]))
    return np.vstack(pts) if pts else np.zeros((0, 2))
def sim_apply(P, th, sc, t): 
    c, s = math.cos(th), math.sin(th)
    return sc*(P@np.array([[c, s], [-s, c]])) + t   # rows: x' = sc*(c x - s y)+tx ; y' = sc*(s x + c y)+ty
def register(P, Q, mirror=False, center=None):
    """P: TUMFTM (n,2) local; Q: OSM points in UTM. Return th, sc, t, resid array."""
    if mirror: P = P*np.array([1, -1])
    tree = cKDTree(Q)
    Ps = P[::max(1, len(P)//100)]
    # coarse: rotation x translation grid on distance-transform-like trimmed cost
    qc = Q.mean(0) if center is None else np.asarray(center, float); pc = Ps.mean(0)
    best = (1e18, None)
    # translation search window around OSM centroid (+-1500 m, 30 m step), 3-deg rotation steps
    W = 2800 if os.environ.get('GEOREF_WIDE') == '1' else 1500
    gx = np.arange(-W, W+1, 60.0)
    G = np.array([(a, b) for a in gx for b in gx])
    for th in np.radians(np.arange(0, 360, 4.0 if os.environ.get('GEOREF_WIDE') == '1' else 6.0)):
        R = sim_apply(Ps-pc, th, 1.0, np.zeros(2))
        # evaluate cost per translation on a coarser sample of translations via KD query (vectorised in chunks)
        for i in range(0, len(G), 1500):
            Gc = G[i:i+1500]
            X = R[None, :, :] + (qc+Gc)[:, None, :]
            d, _ = tree.query(X.reshape(-1, 2), distance_upper_bound=200.0)
            d = np.where(np.isfinite(d), d, 200.0).reshape(len(Gc), -1)
            c = np.sort(d, axis=1)[:, :int(0.8*d.shape[1])].mean(1)
            j = c.argmin()
            if c[j] < best[0]: best = (c[j], (th, Gc[j]))
    th, g = best[1]; sc = 1.0; t = qc+g-sc*sim_apply(pc[None], th, 1.0, np.zeros(2))[0]*1.0
    t = qc+g - sim_apply(pc[None], th, sc, np.zeros(2))[0]
    # ICP refine (similarity)
    for it in range(60):
        X = sim_apply(P, th, sc, t)
        d, idx = tree.query(X)
        keep = d <= np.quantile(d, 0.9)
        A_, B_ = P[keep], Q[idx[keep]]
        ma, mb = A_.mean(0), B_.mean(0)
        H = (A_-ma).T@(B_-mb)
        # our map x' = sc*(x c - y s ... ) corresponds to rotation matrix Rm with x'=Rm x
        U, S_, Vt = np.linalg.svd(H); Rm = (U@Vt).T
        if np.linalg.det(Rm) < 0: Vt[-1] *= -1; Rm = (U@Vt).T
        th_new = math.atan2(Rm[1, 0], Rm[0, 0])
        sc_new = np.sum(S_)/np.sum((A_-ma)**2)
        sc_new = min(max(sc_new, 0.995), 1.005)
        t_new = mb - sim_apply(ma[None], th_new, sc_new, np.zeros(2))[0]
        dth = abs(th_new-th); th, sc, t = th_new, sc_new, t_new
        if dth < 1e-9 and it > 5: break
    d, _ = tree.query(sim_apply(P, th, sc, t))
    return th, sc, t, d
def point_residual(name, U=None):
    """Per-point registration residual [m] of the PROCESSED centre line (data_v2 processed.npz points, 1 m spacing) to the OSM geometry used for
    the fit (addendum 2).  Only distances are returned; OSM geometry is never stored."""
    import p0_process as _P
    g = json.load(open(os.path.join(ROOT, *(('.scratch', 'protected_logs') if name in TEST else ('data_v3', '_georef')), name + '_georef.json')))
    kind = g.get('osm_kind', 'raceway')
    d = fetch_osm(name) if kind == 'raceway' else fetch_osm(name, half_km=3.5, kind='roads')
    Q = osm_points(d, g['zone_lon0'], step=1.0)
    if U is None:
        U = _P.load_track(name)['U']
    dist, _ = cKDTree(Q).query(U)
    return dist
def run(name):
    base = os.path.join(ROOT, 'data_v2', 'tracks', name)
    raw = np.loadtxt(os.path.join(base, 'raw.csv'), delimiter=',', comments='#')
    P = raw[:, :2]
    lat0, lon0 = APPROX[name]; z0 = (geo.utm_zone(lon0)-1)*6-180+3
    kind = 'raceway'
    d = fetch_osm(name); Q = osm_points(d, z0)
    if len(Q) < 50 or os.environ.get('GEOREF_ROADS') == '1':
        kind = 'roads'; d = fetch_osm(name, half_km=3.5, kind='roads'); Q = osm_points(d, z0)
    out = dict(track=name, zone_lon0=z0, n_osm_ways=len(d['elements']), n_osm_pts=int(len(Q)), osm_kind=kind)
    if len(Q) < 50: out['ok'] = False; out['why'] = 'no OSM geometry'; return out
    res = {}
    for mir in (False, True):
        cen = None
        if os.environ.get('GEOREF_CENTER') == 'approx':
            cx, cy = geo.fwd(lat0, lon0, z0); cen = (float(cx), float(cy))
        th, sc, t, dd = register(P, Q, mir, cen)
        res[mir] = (np.sqrt((dd**2).mean()), th, sc, t, dd)
        if res[mir][0] <= 10.0: break
    mir = min(res, key=lambda k: res[k][0])
    rms, th, sc, t, dd = res[mir]
    out.update(ok=bool(rms <= 15.0), quality=('hires_ok' if rms <= 3.0 else ('glo30_only' if rms <= 15.0 else 'fail')), mirror=bool(mir), theta_rad=th, scale=sc, t_utm=[float(t[0]), float(t[1])],
               resid_rms_m=float(rms), resid_p95_m=float(np.quantile(dd, .95)), resid_max_m=float(dd.max()),
               rms_other_hypothesis=float(res[not mir][0]) if (not mir) in res else None)
    return out
if __name__ == '__main__':
    names = list(APPROX) if sys.argv[1:] == ['all'] else sys.argv[1:]
    os.makedirs(os.path.join(ROOT, '.scratch', 'protected_logs'), exist_ok=True)
    for n in names:
        o = run(n)
        tgt = os.path.join(ROOT, *(('.scratch', 'protected_logs') if n in TEST else ('data_v3', '_georef')), n + '_georef.json')
        os.makedirs(os.path.dirname(tgt), exist_ok=True); json.dump(o, open(tgt, 'w'), indent=1)
        if n in TEST: print(n, 'georef', 'OK' if o['ok'] else 'FAIL')
        else: print(n, o.get('quality'), 'rms=%.2f p95=%.2f max=%.1f mirror=%s scale=%.5f other=%.1f' % (o.get('resid_rms_m', -1), o.get('resid_p95_m', -1), o.get('resid_max_m', -1), o.get('mirror'), o.get('scale', 0), (o.get('rms_other_hypothesis') or -1)) if o.get('resid_rms_m') is not None else o)
