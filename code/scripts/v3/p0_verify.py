"""Verify P0 outputs from the files themselves (not from process return codes).
Checks per track: s identical bytes to processed.npz; wL3/wR3 identical bytes to TUMFTM widths (W1); V3-G9 closure |sum tan(mu) ds|, z/mu consistency,
L3>=L; phi periodic; flags consistent with tier (C => kv_known=bank_known=False and kappa_v==0 and phi==0); PROVENANCE has licence quote+sha256 for each file.
Prints a table; for the 4 test-group tracks prints ONLY tier (and OK/FAIL), details go to .scratch/protected_logs/verify.json.
"""
import os, sys, json, glob
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
TEST = {'suzuka', 'monza', 'spa', 'budapest'}
def check(name):
    d = os.path.join(ROOT, 'data_v3', 'tracks', name); r = dict(track=name)
    if not os.path.exists(os.path.join(d, 'elevation.npz')): return dict(track=name, ok=False, why='no elevation.npz')
    e = np.load(os.path.join(d, 'elevation.npz')); p = np.load(os.path.join(d, 'processed.npz'))
    pv = json.load(open(os.path.join(d, 'PROVENANCE.json')))
    ds = float(json.load(open(os.path.join(d, 'meta.json')))['length_m'] if os.path.exists(os.path.join(d, 'meta.json')) else json.load(open(os.path.join(ROOT, 'data_v2', 'tracks', name, 'meta.json')))['length_m'])/len(e['s'])
    ok = True; msgs = []
    def chk(c, m):
        nonlocal ok
        if not c: ok = False; msgs.append(m)
    chk(e['s'].tobytes() == p['s'].tobytes(), 's differs')
    chk(e['wL3'].tobytes() == p['wL'].tobytes() and e['wR3'].tobytes() == p['wR'].tobytes(), 'widths differ from TUMFTM')
    g = np.tan(e['mu']); clo = abs(g.sum()*ds)
    zc = np.concatenate([[0.0], np.cumsum(0.5*(g[:-1]+g[1:]))*ds])
    r['closure_sum_g1_ds'] = clo; r['z_mu_consistency'] = float(np.abs((e['z']-e['z'][0])-zc).max())
    chk(clo <= 1e-9, f'closure {clo}'); chk(r['z_mu_consistency'] <= 1e-9, 'z/mu inconsistent')
    chk(abs(e['z'][0]) <= 1e-12, 'z[0] != 0')
    r['L3_over_L'] = float(np.sum(np.sqrt(1+g*g))*ds/(len(g)*ds)); chk(r['L3_over_L'] >= 1.0, 'L3<L')
    tier = str(e['source_tier']); kv, bk = bool(e['kv_known']), bool(e['bank_known'])
    chk(tier in 'ABC', 'bad tier')
    if tier == 'C': chk((not kv) and (not bk) and not e['kappa_v'].any() and not e['phi'].any(), 'C-tier flags/zeros inconsistent')
    if not kv: chk(not e['kappa_v'].any(), 'kv zero when unknown')
    if not bk: chk(not e['phi'].any(), 'phi zero when unknown')
    chk(abs(e['phi'][0]-e['phi'][-1]) <= np.radians(1.0), 'phi not ~periodic')
    chk(all(s.get('license_verified') in ('primary', 'secondary', 'none') and s.get('license_text_quote') for s in pv['sources']), 'licence quote missing')
    chk(all(f.get('sha256') for s in pv['sources'] for f in s['files']), 'file sha256 missing')
    chk(pv['tier'] == tier, 'PROVENANCE tier mismatch')
    r.update(tier=tier, kv_known=kv, bank_known=bk, ok=ok, msgs=msgs,
             mu_max_pct=float(100*np.abs(g).max()), z_range_m=float(e['z'].max()-e['z'].min()), masked=float(1-e['valid'].mean()))
    return r
if __name__ == '__main__':
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, 'data_v3', 'tracks', '*')))
    prot = {}; allok = True
    print('track tier kv bank ok')
    for n in names:
        r = check(n); allok &= r['ok']
        if n in TEST: prot[n] = r; print('test-track', 'OK' if r['ok'] else 'FAIL')
        else: print(n, r.get('tier'), r.get('kv_known'), r.get('bank_known'), 'OK' if r['ok'] else 'FAIL', '; '.join(r.get('msgs', [])), f"| |sum g|={r.get('closure_sum_g1_ds', 0):.1e} L3/L={r.get('L3_over_L', 0):.5f} range={r.get('z_range_m', 0):.1f} m maxgrade={r.get('mu_max_pct', 0):.1f}% masked={r.get('masked', 0):.3f}")
    os.makedirs(os.path.join(ROOT, '.scratch', 'protected_logs'), exist_ok=True)
    json.dump(prot, open(os.path.join(ROOT, '.scratch', 'protected_logs', 'verify.json'), 'w'), indent=1)
    print('ALL OK' if allok else 'SOME FAILED', len(names), 'tracks')
