"""Driver: plan | fetch | process.   Single process.   OMP_NUM_THREADS=1.
python3 -I -B scripts/v3/p0_run.py plan|fetch|process <track...|all>
"""
import os, sys, json, math, glob, hashlib, time, urllib.request
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p0_process as P, p0_sources as S, fetch as F, geo, rlite
from georef import TEST, APPROX
ROOT = P.ROOT
def glo_tiles(lat, lon, m=0.003):
    t = set()
    for a in (lat.min()-m, lat.max()+m):
        for b in (lon.min()-m, lon.max()+m):
            la, lo = math.floor(a), math.floor(b)
            t.add(f"Copernicus_DSM_COG_10_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM")
    return sorted(t)
def dgm1by_tiles(tr, margin=200.0):
    U = tr['U']; t = set()
    for x, y in U[::3]:
        for dx in (-margin, 0, margin):
            for dy in (-margin, 0, margin): t.add((int((x+dx)//1000), int((y+dy)//1000)))
    return sorted(t)
def gsi_tiles(lat, lon, z=15):
    px, py = rlite.GsiDem5a.pix(lat, lon, z); t = set()
    for dx in (-6, 0, 6):
        for dy in (-6, 0, 6): t.add((int((px.min()+dx)//256), int((py.min()+dy)//256))); t.add((int((px.max()+dx)//256), int((py.max()+dy)//256)))
    # fill rectangle
    xs = sorted({a for a, b in t}); ys = sorted({b for a, b in t})
    return [(x, y) for x in range(xs[0], xs[-1]+1) for y in range(ys[0], ys[-1]+1)]
def plan(names):
    rows = []
    for n in names:
        tr = P.load_track(n); gt = glo_tiles(tr['lat'], tr['lon']); h = S.HIRES.get(n)
        hn, hsz = 0, 0.0
        if h:
            if h['source'] in F.REQ:
                hn = F.fetch(h['source'], n, tr['lat'], tr['lon'], '', dry=True)
                hsz = hn*{'3dep': 1.2, 'ea': 4.0, 'ahn': 1.2, 'hrdem': 1.2}[h['source']]
            elif h['source'] == 'dgm1by': hn = len(dgm1by_tiles(tr)); hsz = hn*2.9
            elif h['source'] == 'gsi5a': hn = len(gsi_tiles(tr['lat'], tr['lon'])); hsz = hn*0.4
        rows.append((n, len(gt), len(gt)*31.0, h['source'] if h else '-', hn, hsz))
    return rows
def dl(url, out, tries=3):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': F.UA}); data = urllib.request.urlopen(req, timeout=180).read()
            open(out, 'wb').write(data); return len(data)
        except Exception as e: err = e; time.sleep(3*(t+1))
    raise RuntimeError(f'{url}: {err}')
def do_fetch(n):
    tr = P.load_track(n)
    d = os.path.join(P.RAW, f'glo30_{n}')
    if not os.path.exists(os.path.join(d, 'manifest.json')):
        os.makedirs(d, exist_ok=False) if not os.path.exists(d) else None
        man = {}
        for t in glo_tiles(tr['lat'], tr['lon']):
            url = f'https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif'; p = os.path.join(d, t + '.tif')
            try: nb = dl(url, p)
            except Exception as e: man[t] = dict(url=url, error=str(e)); continue
            man[t] = dict(url=url, bytes=nb, sha256=F.sha(p))
        json.dump(man, open(os.path.join(d, 'manifest.json'), 'w'), indent=0)
    h = S.HIRES.get(n)
    if not h: return
    if load_geo_q(n) != 'hires_ok': return
    src = h['source']; d = os.path.join(P.RAW, f'{src}_{n}')
    if src in F.REQ: F.fetch(src, n, tr['lat'], tr['lon'], P.RAW)
    elif src == 'dgm1by':
        os.makedirs(d, exist_ok=True); man = json.load(open(os.path.join(d, 'manifest.json'))) if os.path.exists(os.path.join(d, 'manifest.json')) else {}
        for (e, nn) in dgm1by_tiles(tr):
            name = f'{e}_{nn}.tif'
            if name in man: continue
            url = f'https://download1.bayernwolke.de/a/dgm/dgm1/{name}'; p = os.path.join(d, name)
            try: nb = dl(url, p)
            except Exception as ex: man[name] = dict(url=url, error=str(ex)); continue
            man[name] = dict(url=url, bytes=nb, sha256=F.sha(p))
        json.dump(man, open(os.path.join(d, 'manifest.json'), 'w'), indent=0)
    elif src == 'gsi5a':
        os.makedirs(d, exist_ok=True); man = {}
        for (x, y) in gsi_tiles(tr['lat'], tr['lon']):
            name = f'15_{x}_{y}.txt'; url = f'https://cyberjapandata.gsi.go.jp/xyz/dem5a/15/{x}/{y}.txt'; p = os.path.join(d, name)
            try: nb = dl(url, p)
            except Exception as ex: man[name] = dict(url=url, error=str(ex)); continue
            man[name] = dict(url=url, bytes=nb, sha256=F.sha(p))
        for k in [k for k, v in man.items() if 'error' in v]: pass
        json.dump(man, open(os.path.join(d, 'manifest.json'), 'w'), indent=0)
def prov(name, out, hires):
    srcs = []
    gm = out.pop('_glo_manifest', {})
    s = dict(S.SOURCES['glo30']); s['retrieved'] = S.RET
    s['files'] = [dict(name=k, bytes=v.get('bytes'), sha256=v.get('sha256'), tile_id=k, url=v.get('url')) for k, v in gm.items() if 'error' not in v]
    srcs.append(s)
    if hires and out.get('tier') in ('A', 'B'):
        s2 = dict(S.SOURCES[hires['source']]); s2['retrieved'] = S.RET
        hm = json.load(open(os.path.join(P.RAW, f"{hires['source']}_{name}", 'manifest.json')))
        s2['files'] = [dict(name=k, bytes=v.get('bytes'), sha256=v.get('sha256'), url=v.get('url')) for k, v in hm.items() if 'error' not in v]
        srcs.append(s2)
    g = load_geo(name)
    return dict(track=name, tier=out.get('tier'), tier_reason=reason(name, out, hires), sources=srcs,
        track_modified_year=None, vintage_mismatch=None, vintage_note='track_modified_year not researched in P0 (D16 list pending user decision)',
        georef=dict(method='similarity fit (rotation, translation, scale clamped to [0.995,1.005]) of TUMFTM centerline to OSM %s geometry in UTM; mirror=%s; OSM geometry not stored' % (g.get('osm_kind', 'raceway'), g.get('mirror')),
                    crs_note=f"WGS84 UTM central meridian {g['zone_lon0']} deg", params=dict(theta_rad=g['theta_rad'], scale=g['scale'], t_utm=g['t_utm']),
                    residual_rms_m=g['resid_rms_m'], residual_p95_m=g['resid_p95_m']),
        processing=dict(script='scripts/v3/p0_process.py', script_sha256=P.sha_file(os.path.join(ROOT, 'scripts', 'v3', 'p0_process.py')),
                        thresholds_sha256=P.sha_file(os.path.join(ROOT, 'docs', 'v3_thresholds.json')), params=dict(mu_glo30_window_m=200, kv_window_m=100, mu_hires_window_m=100, banking='4 m sections, 40 m mean')),
        quality={k: v for k, v in out.items() if k in ('georef_quality', 'local_resid_max_m', 'local_resid_masked_fraction', 'glo_nan_fraction', 'glo_masked_fraction', 'glo_closure_g1_raw', 'hires_masked_fraction', 'L3_over_L', 'T4', 'bank_valid_fraction', 'bank_fit_rms_median_m', 'hires_rejected', 'kv_known', 'bank_known')},
        raw_in_git=False, raw_fetch='see sources[].files[].url; raw files kept untracked under .scratch/raw/<source>_<track>/')
def load_geo_q(name):
    g = load_geo(name); return g.get('quality', 'hires_ok' if g.get('resid_rms_m', 99) <= 3.0 else 'glo30_only')
def load_geo(name):
    return json.load(open(os.path.join(ROOT, *(('.scratch', 'protected_logs') if name in TEST else ('data_v3', '_georef')), name + '_georef.json')))
def reason(name, out, hires):
    if out.get('tier') in ('A', 'B'): return f"{hires['source']} at {hires['res_m']} m, T-4 passed, licence_verified={S.SOURCES[hires['source']]['license_verified']}"
    if name in S.NOACCESS: return 'GLO-30 only: ' + S.NOACCESS[name]
    if out.get('hires_rejected'): return 'GLO-30 only: ' + out['hires_rejected']
    return 'GLO-30 only: no open high-resolution source identified'
def do_process(n):
    if load_geo_q(n) == 'fail':
        # SDD v3 s2.4a: georef failed -> track runs flat in v3 (zero profile, elevation_used=false)
        import shutil
        d = os.path.join(ROOT, 'data_v3', 'tracks', n); os.makedirs(d, exist_ok=True)
        for f in ('raw.csv', 'processed.npz', 'curvature_clean.npz', 'meta.json', 'SOURCE.md', 'LICENSE'):
            shutil.copyfile(os.path.join(ROOT, 'data_v2', 'tracks', n, f), os.path.join(d, f))
        pz = np.load(os.path.join(d, 'processed.npz')); N = len(pz['s']); z0 = np.zeros(N)
        np.savez(os.path.join(d, 'elevation.npz'), s=pz['s'], z=z0, mu=z0.copy(), kappa_v=z0.copy(), phi=z0.copy(), wL3=pz['wL'].copy(), wR3=pz['wR'].copy(),
                 mu_common=z0.copy(), mu_sigma=z0.copy(), valid=np.zeros(N, bool), kv_known=np.bool_(False), bank_known=np.bool_(False), source_tier=np.str_('C'),
                 closure_z_m=np.float64(0), closure_g1=np.float64(0), elevation_used=np.bool_(False))
        g = load_geo(n)
        json.dump(dict(track=n, tier='C', tier_reason=f"georef failed (rms {g['resid_rms_m']:.1f} m > 15 m): elevation not used in v3 (SDD s2.4a)", sources=[], elevation_used=False,
                       georef=dict(residual_rms_m=g['resid_rms_m']), raw_in_git=False), open(os.path.join(d, 'PROVENANCE.json'), 'w'), indent=1)
        return dict(track=n, tier='C', no_elevation=True)
    h = S.HIRES.get(n)
    out, el = P.process(n, h)
    if out.get('hires_rejected') and 'georef' in out['hires_rejected']: h = None
    if el is None: return out
    d = P.write(n, out, el, h)
    pv = prov(n, dict(out), h)
    json.dump(pv, open(os.path.join(d, 'PROVENANCE.json'), 'w'), indent=1, default=str)
    return out
if __name__ == '__main__':
    cmd = sys.argv[1]; names = sorted(APPROX) if sys.argv[2:] == ['all'] else sys.argv[2:]
    if cmd == 'plan':
        tot = 0
        print('track glo_tiles glo_MB hires cells hires_MB')
        for r in plan(names): print(*[f'{x:.0f}' if isinstance(x, float) else x for x in r]); tot += r[2]+r[5]
        print('TOTAL MB est', round(tot))
    elif cmd == 'fetch':
        for n in names: do_fetch(n); print('fetched', n if n not in TEST else 'test-track', flush=True)
    elif cmd == 'process':
        for n in names:
            o = do_process(n)
            if n in TEST:
                os.makedirs(os.path.join(ROOT, '.scratch', 'protected_logs'), exist_ok=True)
                json.dump({k: v for k, v in o.items() if not k.startswith('_')}, open(os.path.join(ROOT, '.scratch', 'protected_logs', n + '_process.json'), 'w'), indent=1, default=str)
                print('test-track processed, tier', o.get('tier'), flush=True)
            else:
                print(n, o.get('tier'), {k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items() if k not in ('track', '_glo_manifest', 'T4')}, 'T4:', o.get('T4'), flush=True)
