"""P0 processing: per-track elevation profile (GLO-30 baseline + optional high-res), writes data_v3/tracks/<name>/{elevation.npz,PROVENANCE.json}.
Usage: python3 -I -B scripts/v3/p0_process.py <track> [...]|all     (single process; set OMP_NUM_THREADS=1)
Test-group tracks (suzuka, monza, spa, budapest): outputs under data_v3/tracks/<name>/ (git-ignored), log lines only to .scratch/protected_logs/, stdout prints tier only.
Everything here uses only geometry + elevation. No lap times are read anywhere.
"""
import os, sys, json, math, glob, hashlib, shutil, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo, rlite, prof
import p0_sources as _S
from georef import sim_apply, TEST, APPROX
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TH = json.load(open(os.path.join(ROOT, 'docs', 'v3_thresholds.json')))
RAW = os.path.join(ROOT, '.scratch', 'raw')
W_MU_GLO, W_KV, W_MU_HI = 200.0, 100.0, 100.0
R_LOCAL_M = 3.0      # addendum 2: points whose georef residual to the OSM geometry exceeds this get no high-res data
def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for ch in iter(lambda: f.read(1 << 20), b''): h.update(ch)
    return h.hexdigest()
def load_track(name):
    base = os.path.join(ROOT, 'data_v2', 'tracks', name)
    d = np.load(os.path.join(base, 'processed.npz')); meta = json.load(open(os.path.join(base, 'meta.json')))
    g = json.load(open(os.path.join(ROOT, *(('.scratch', 'protected_logs') if name in TEST else ('data_v3', '_georef')), name + '_georef.json')))
    P = np.column_stack([d['x'], d['y']])
    if g.get('mirror'): P = P*np.array([1, -1])
    U = sim_apply(P, g['theta_rad'], g['scale'], np.array(g['t_utm']))
    lat, lon = geo.inv(U[:, 0], U[:, 1], g['zone_lon0'])
    return dict(s=d['s'], wL=d['wL'], wR=d['wR'], U=U, lat=lat, lon=lon, meta=meta, geo=g, N=len(d['s']), L=meta['length_m'])
def fill_nan(z, valid):
    z = z.copy(); idx = np.arange(len(z))
    if valid.sum() < 2: return z
    xp = np.concatenate([idx[valid]-len(z), idx[valid], idx[valid]+len(z)]); fp = np.tile(z[valid], 3)
    z[~valid] = np.interp(idx[~valid], xp, fp); return z
def mask_outliers(z, ds, win_m=91.0, thr=6.0):
    w = int(win_m/ds)|1; h = w//2
    zp = np.concatenate([z[-h:], z, z[:h]])
    from numpy.lib.stride_tricks import sliding_window_view
    med = np.median(sliding_window_view(zp, w), axis=1)
    return np.abs(z-med) <= thr
def profile_from_z(z, ds, window_m, order):
    """smoothed grade, closed (mean removed), mu, z integrated; returns dict"""
    g1 = prof.grade_from_z(z, ds, window_m, order)
    g1c, clo = prof.close_profile(g1, ds)
    return dict(g1=g1c, mu=np.arctan(g1c), closure_g1_raw=float(clo), z=prof.integrate_z(g1c, ds))
def asc(z): return float(np.maximum(np.diff(np.append(z, z[0])), 0).sum())
def local_residual(name):
    """Per-point georef residual (addendum 2); cached next to the georef parameters (test group: protected dir)."""
    base = os.path.join(ROOT, *(('.scratch', 'protected_logs') if name in TEST else ('data_v3', '_georef')))
    f = os.path.join(base, name + '_resid.npy')
    if os.path.exists(f):
        return np.load(f)
    import georef
    r = georef.point_residual(name)
    os.makedirs(base, exist_ok=True)
    np.save(f, r)
    return r
def banking(U, lat0, wL, wR, sampler, geo_lon0, ds, spacing_m=4.0, avg_m=40.0, skip=None):
    """cross-section slope fits every spacing_m; returns phi on the N grid (periodic, avg_m mean), valid fraction"""
    N = len(wL); step = int(round(spacing_m/ds)); idx = np.arange(0, N, step)
    T = np.roll(U, -1, 0)-np.roll(U, 1, 0); T /= np.linalg.norm(T, axis=1, keepdims=True); Nl = np.column_stack([-T[:, 1], T[:, 0]])
    ph = np.full(len(idx), np.nan); rms = np.full(len(idx), np.nan)
    for k, i in enumerate(idx):
        lo, hi = -(wR[i]-0.5), (wL[i]-0.5)
        n = np.arange(math.ceil(lo), math.floor(hi)+1, 1.0)
        if len(n) < 5: continue
        P = U[i]+np.outer(n, Nl[i]); la, lo_ = geo.inv(P[:, 0], P[:, 1], geo_lon0)
        z = sampler.sample(la, lo_)
        ok = np.isfinite(z)
        if ok.sum() < max(5, 0.8*len(n)): continue
        b, a = np.polyfit(n[ok], z[ok], 1); r = z[ok]-(a+b*n[ok])
        rms[k] = r.std(); ph[k] = -math.atan(b)
    valid = np.isfinite(ph) & (rms < 0.5)
    forced = np.zeros(len(idx), bool) if skip is None else np.asarray(skip)[idx]      # addendum 2: locally mis-registered sections
    valid &= ~forced
    ph2 = fill_nan(np.where(valid, ph, 0.0), valid | forced) if valid.sum() > 10 else np.zeros(len(idx))
    ph2 = np.where(forced, 0.0, ph2)                                                  # forced-invalid: phi = 0 with valid = False (NOT a measured flat)
    w = int(round(avg_m/spacing_m)); pad = np.concatenate([ph2[-(w//2):], ph2, ph2[:w//2+1]])
    sm = np.convolve(pad, np.ones(w)/w, mode='valid')[:len(idx)]
    full = np.interp(np.arange(N), np.append(idx, N), np.append(sm, sm[0]))
    return full, float(valid.mean()), float(np.nanmedian(rms[valid])) if valid.any() else float('nan')
def open_glo30(name, tr):
    d = os.path.join(RAW, f'glo30_{name}')
    rs = [rlite.Raster(p) for p in sorted(glob.glob(os.path.join(d, '*.tif')))]
    man = json.load(open(os.path.join(d, 'manifest.json'))) if os.path.exists(os.path.join(d, 'manifest.json')) else {}
    return rlite.Mosaic(rs), man
def open_hires(name, source, tr):
    d = os.path.join(RAW, f'{source}_{name}')
    man = json.load(open(os.path.join(d, 'manifest.json')))
    if source == 'dgm1by':
        return rlite.UtmTiles(sorted(glob.glob(os.path.join(d, '*.tif'))), 9.0), man
    if source == 'gsi5a':
        px = {}
        for fn in glob.glob(os.path.join(d, '*.txt')):
            z_, x_, y_ = os.path.basename(fn)[:-4].split('_'); px[(int(x_), int(y_))] = fn
        return rlite.GsiDem5a(px), man
    return rlite.Mosaic([rlite.Raster(p) for p in sorted(glob.glob(os.path.join(d, 'b*.tif')))]), man
def process(name, hires=None, lic=None):
    t0 = time.time(); tr = load_track(name); N, L = tr['N'], tr['L']; ds = L/N
    out = dict(track=name, N=N, L=L)
    # ---- GLO-30 baseline
    try:
        mos, gman = open_glo30(name, tr)
        zg_raw = mos.sample(tr['lat'], tr['lon'])
    except Exception as e:
        out.update(tier='C', error=f'GLO-30 unavailable: {e}'); return out, None
    v0 = np.isfinite(zg_raw)
    v1 = v0 & mask_outliers(np.where(v0, zg_raw, np.nanmedian(zg_raw)), ds)
    out['glo_nan_fraction'] = float(1-v0.mean()); out['glo_masked_fraction'] = float(1-v1.mean())
    # Suzuka grade-separated crossing (T.5.1): mask +-60 m around both crossing arc-lengths (geometry only)
    if name == 'suzuka':
        for sc_ in (2546.58, 4923.56):
            d_ = np.abs(((tr['s']-sc_+L/2) % L)-L/2); v1 &= d_ > 60.0
    zg = fill_nan(zg_raw, v1)
    pg = profile_from_z(zg, ds, W_MU_GLO, 1)
    mu_common, mu_glo = pg['mu'], pg['mu']
    res = dict(mu_common=mu_common, z_glo=pg['z'])
    out['glo_closure_g1_raw'] = pg['closure_g1_raw']
    # ---- high-res
    tier, kv_known, bank_known = 'C', False, False
    z_use, mu, kv, phi = pg['z'], mu_glo.copy(), np.zeros(N), np.zeros(N)
    valid = v1.copy(); mu_sigma = np.full(N, 0.0076)
    hi = None
    gq = tr['geo'].get('quality', 'hires_ok' if tr['geo'].get('resid_rms_m', 99) <= 3.0 else 'glo30_only')
    out['georef_quality'] = gq
    if hires and gq != 'hires_ok':
        out['hires_rejected'] = f"georef rms {tr['geo']['resid_rms_m']:.1f} m > 3 m -> hi-res DEM not used"; hires = None
    if hires:
        src, res_m = hires['source'], hires['res_m']
        samp, hman = open_hires(name, src, tr)
        zh_raw = samp.sample(tr['lat'], tr['lon']); vh = np.isfinite(zh_raw)
        rloc = local_residual(name)
        loc_bad = rloc > R_LOCAL_M
        vh &= ~loc_bad
        out['local_resid_max_m'] = float(rloc.max()); out['local_resid_masked_fraction'] = float(loc_bad.mean())
        if name == 'suzuka':
            for sc_ in (2546.58, 4923.56):
                d_ = np.abs(((tr['s']-sc_+L/2) % L)-L/2); vh &= d_ > 60.0
        nanf = 1-vh.mean(); out['hires_masked_fraction'] = float(nanf)
        if nanf <= 0.25:
            zh = fill_nan(zh_raw, vh)
            p_hi = profile_from_z(zh, ds, W_MU_HI, 2)
            # T-4: independent check vs GLO-30, both through the same 200 m linear smoother
            ph_ = profile_from_z(zh, ds, W_MU_GLO, 1)
            a_h, a_g = asc(ph_['z']), asc(pg['z'])
            dpos = lambda za, zb: max(abs(((np.argmax(za)-np.argmax(zb))*ds+L/2) % L-L/2), abs(((np.argmin(za)-np.argmin(zb))*ds+L/2) % L-L/2))
            c4 = TH['T-4']
            t4 = dict(ascent_hires_m=a_h, ascent_glo_m=a_g, ascent_diff_m=abs(a_h-a_g), ascent_tol_m=max(c4['climb_diff_rel']*a_g, c4['climb_diff_abs_m']),
                      extrema_pos_diff_m=dpos(ph_['z'], pg['z']))
            t4['pass'] = bool(t4['ascent_diff_m'] <= t4['ascent_tol_m'] and t4['extrema_pos_diff_m'] <= c4['extrema_pos_diff_m'])
            out['T4'] = t4
            L3 = float(np.sum(np.sqrt(1+p_hi['g1']**2))*ds); out['L3_over_L'] = L3/L
            if t4['pass']:
                kv = prof.kappa_v_from_z(zh, ds, W_KV); kv_known = True
                mu = p_hi['mu']; z_use = p_hi['z']
                mu_sigma = np.full(N, 0.15/math.sqrt(res_m*W_MU_HI**3/12.0) if res_m <= 1.5 else 0.3/math.sqrt(res_m*W_MU_HI**3/12.0))
                valid = vh
                tier = 'A' if (_S.SOURCES[hires['source']]['license_verified'] == 'primary' and res_m <= 1.5) else 'B'
                if res_m <= 1.5:
                    phi, bvf, brms = banking(tr['U'], np.mean(tr['lat']), tr['wL'], tr['wR'], samp, tr['geo']['zone_lon0'], ds, skip=loc_bad)
                    out['bank_valid_fraction'] = bvf; out['bank_fit_rms_median_m'] = brms
                    if bvf >= 0.8: bank_known = True
                    else: phi = np.zeros(N)
            else:
                out['hires_rejected'] = 'T-4 failed -> downgraded to C'
        else:
            out['hires_rejected'] = f'masked fraction {nanf:.2f} > 0.25 -> C'
    if not kv_known: kv = np.zeros(N)
    # closure of final z; phi periodic already
    z_use = z_use - z_use[0]
    el = dict(s=tr['s'], z=z_use, mu=mu, kappa_v=kv, phi=phi if bank_known else np.zeros(N), wL3=tr['wL'].copy(), wR3=tr['wR'].copy(),
              mu_common=mu_common, mu_sigma=mu_sigma, valid=valid, kv_known=np.bool_(kv_known), bank_known=np.bool_(bank_known),
              source_tier=np.str_(tier), closure_z_m=np.float64(z_use[-1]+0.0), closure_g1=np.float64(pg['closure_g1_raw']))
    out.update(tier=tier, kv_known=kv_known, bank_known=bank_known, secs=round(time.time()-t0, 1))
    out['_glo_manifest'] = gman
    return out, el
def write(name, out, el, hires=None):
    d = os.path.join(ROOT, 'data_v3', 'tracks', name); os.makedirs(d, exist_ok=True)
    for f in ('raw.csv', 'processed.npz', 'curvature_clean.npz', 'meta.json', 'SOURCE.md', 'LICENSE'):
        shutil.copyfile(os.path.join(ROOT, 'data_v2', 'tracks', name, f), os.path.join(d, f))
    np.savez(os.path.join(d, 'elevation.npz'), **el)
    return d
