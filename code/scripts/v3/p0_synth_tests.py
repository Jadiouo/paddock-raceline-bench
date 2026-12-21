"""P0 synthetic recovery tests T-1 (grade from GLO-30-like data), T-2 (kappa_v), T-3 (banking). Thresholds from docs/v3_thresholds.json.
Protocol fixed BEFORE running: wavelengths log-uniform [400,2000] m (T-1) / [150,1500] m amplitude-limited curvature (T-2), 3 components,
scaled so that max|grade| = 8% (worst-case amplitude in the spec's 'amplitude <= 8%'). 25 seeds 0..24.
Run: python3 -I -B scripts/v3/p0_synth_tests.py
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prof
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TH = json.load(open(os.path.join(ROOT, 'docs', 'v3_thresholds.json')))
L, ds = 6000.0, 1.0
s = np.arange(0, L, ds)
def synth_z(rng, lam_lo, lam_hi, gmax):
    z = np.zeros_like(s)
    for _ in range(3):
        lam = np.exp(rng.uniform(np.log(lam_lo), np.log(lam_hi)))
        lam = L/np.round(L/lam)                      # periodic
        z += rng.uniform(0.3, 1.0)*np.sin(2*np.pi*s/lam + rng.uniform(0, 2*np.pi))*lam/(2*np.pi)
    g = np.gradient(z, ds); z *= gmax/np.abs(g).max()
    return z
def t1():
    c = TH['T-1']; out = []
    for seed in range(25):
        rng = np.random.default_rng(seed)
        z = synth_z(rng, c['wavelength_min_m'], 2000.0, c['grade_amp_max'])
        node = np.arange(0, L, c['grid_m']); zn = np.interp(node, s, z, period=L) + rng.normal(0, c['sigma_z_m'], len(node))
        zi = np.interp(s, np.append(node, L), np.append(zn, zn[0]))     # bilinear along line
        gh = prof.grade_from_z(zi, ds, c['window_m'], 1); gt = np.gradient(z, ds)
        # compare with the TRUE local-linear-smoothed grade too (noise-only part)
        gts = prof.grade_from_z(z, ds, c['window_m'], 1)
        out.append((np.sqrt(np.mean((gh-gt)**2)), np.quantile(np.abs(gh-gt), .99), np.sqrt(np.mean((gh-gts)**2))))
    o = np.array(out); r = dict(rmse_mean=float(o[:,0].mean()), rmse_max=float(o[:,0].max()), p99_max=float(o[:,1].max()), noise_only_rmse_mean=float(o[:,2].mean()))
    r['pass_rmse'] = bool(o[:,0].max() <= c['rmse_max_grade']); r['pass_p99'] = bool(o[:,1].max() <= c['p99_abs_err_max_grade'])
    return r
def t2():
    c = TH['T-2']; out = []
    for seed in range(25):
        rng = np.random.default_rng(100+seed)
        # truth: smooth profile with 100-300 m scale curvature ~ up to 1/300; wavelengths >= 400 m dominated by design (below-100 m content excluded per spec)
        z = np.zeros_like(s)
        for _ in range(3):
            lam = L/np.round(L/np.exp(rng.uniform(np.log(400), np.log(1500))))
            z += rng.uniform(0.3, 1)*np.sin(2*np.pi*s/lam+rng.uniform(0, 6.28))*(lam/(2*np.pi))**2
        kv_t = prof.kappa_v_from_z(z, ds, 1e-9+3.0) if False else np.gradient(np.gradient(z, ds), ds)
        z *= (1/300)/np.abs(kv_t).max()
        zn = z + rng.normal(0, c['sigma_z_m'], len(s))
        kh = prof.kappa_v_from_z(zn, ds, c['window_m'])
        kt = prof.kappa_v_from_z(z, ds, c['window_m'])          # truth seen through same window (spec: <100 m content not in the test)
        ktrue = np.gradient(np.gradient(z, ds), ds)/(1+np.gradient(z, ds)**2)**1.5
        out.append((np.sqrt(np.mean((kh-ktrue)**2)), np.sqrt(np.mean((kh-kt)**2))))
    o = np.array(out)
    return dict(rmse_vs_truth_max=float(o[:,0].max()), rmse_noise_only_max=float(o[:,1].max()), pass_=bool(o[:,0].max() <= c['rmse_max_per_m']))
def t3():
    c = TH['T-3']; res = []
    for seed in range(25):
        rng = np.random.default_rng(200+seed)
        # banking truth: smooth profile, up to ~10 deg, 1 section/4 m, cross-section 10 m wide sampled at 1 m
        nsec = int(L/c['xsec_spacing_m']); ss = np.arange(nsec)*c['xsec_spacing_m']
        ph = np.zeros(nsec)
        for _ in range(3):
            lam = L/np.round(L/np.exp(rng.uniform(np.log(150), np.log(1500))))
            ph += rng.uniform(0.3, 1)*np.sin(2*np.pi*ss/lam+rng.uniform(0, 6.28))
        ph *= np.radians(10)/np.abs(ph).max()
        n = np.arange(-5, 5.01, 1.0)
        # z(n) = -tan(phi)*n (phi>0: left (n>0) lower) + noise; fit slope per section
        bank = np.empty(nsec)
        for k in range(nsec):
            zz = -np.tan(ph[k])*n + rng.normal(0, c['sigma_z_m'], len(n))
            bank[k] = -np.arctan(np.polyfit(n, zz, 1)[0])
        w = int(c['along_avg_m']/c['xsec_spacing_m'])
        k_ = np.ones(w)/w; pad = np.concatenate([bank[-(w//2):], bank, bank[:w//2+1]])
        sm = np.convolve(pad, k_, mode='valid')[:nsec]
        # truth through same averaging
        pt = np.concatenate([ph[-(w//2):], ph, ph[:w//2+1]]); st = np.convolve(pt, k_, mode='valid')[:nsec]
        e = np.degrees(sm-ph); res.append((np.sqrt(np.mean(e**2)), np.abs(e).max(), np.degrees(np.sqrt(np.mean((sm-st)**2)))))
    o = np.array(res)
    return dict(rmse_max_deg=float(o[:,0].max()), maxerr_max_deg=float(o[:,1].max()), noise_only_rmse_max_deg=float(o[:,2].max()),
                pass_=bool(o[:,0].max() <= c['rmse_max_deg'] and o[:,1].max() <= c['max_err_deg']))
if __name__ == '__main__':
    r = dict(T1=t1(), T2=t2(), T3=t3()); print(json.dumps(r, indent=1))
