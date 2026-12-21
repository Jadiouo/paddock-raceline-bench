"""P0d width-override machinery (SDD v3 s2.6, T-5, V3-W3). No overrides are applied in P0 because no independent width measurement was obtained
(see report/v3_progress.md). This module + self-test exist so the rule is written and tested BEFORE any measurement is seen.
Rule: override a side only where |measured - tumftm| >= 0.5 m over a run >= 200 m; blend with a cosine ramp of length max(50 m, pi*D/(2*0.04)) so |dw/ds| <= 0.04.
Run self-test: python3 -I -B scripts/v3/p0_width.py
"""
import json, os
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
T5 = json.load(open(os.path.join(ROOT, 'docs', 'v3_thresholds.json')))['T-5']
def runs(mask):
    m = np.concatenate([[0], mask.astype(int), [0]]); d = np.diff(m); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))
def apply_override(w, meas, ds):
    """w: TUMFTM one-side width (N,), meas: measured width (N,) or NaN. Returns new width (N,) and list of override records. Periodic."""
    N = len(w); out = w.copy(); recs = []
    diff = meas-w; ok = np.isfinite(diff) & (np.abs(diff) >= T5['side_diff_min_m'])
    for a, b in runs(ok):
        if (b-a)*ds < T5['run_min_m']: continue
        D = float(np.median(diff[a:b])); Ltr = max(T5['cos_transition_m'], np.pi*abs(D)/(2*T5['max_abs_dw_ds'])); nt = int(np.ceil(Ltr/ds))
        out[a:b] = meas[a:b]
        for k in range(1, nt+1):                    # ramps outside the run, cosine from measured edge value to tumftm
            f = 0.5*(1+np.cos(np.pi*k/(nt+1)))
            for idx in ((b-1+k) % N, (a-k) % N):
                edge = meas[b-1] if idx == (b-1+k) % N else meas[a]; base = w[idx]
                out[idx] = base+(edge-base)*f if abs(edge-base) > 0 else base
        recs.append(dict(start=int(a), end=int(b), delta_m=D, ramp_m=float(Ltr)))
    return out, recs
def selftest():
    ds = 1.0; N = 3000; rng = np.random.default_rng(0); w = 6.0+0.3*np.sin(np.arange(N)/200.0)
    meas = np.full(N, np.nan); meas[1000:1400] = w[1000:1400]+0.8        # 400 m run, +0.8 m
    meas[2000:2100] = w[2000:2100]+0.9                                    # 100 m run -> must be ignored
    meas[500:900] = w[500:900]+0.3                                        # < 0.5 m -> ignored
    out, recs = apply_override(w, meas, ds)
    far = np.ones(N, bool); far[1000-60:1400+60] = False
    assert out[far].tobytes() == w[far].tobytes(), 'outside override not bytes-identical'
    assert len(recs) == 1 and recs[0]['start'] == 1000 and recs[0]['end'] == 1400, recs
    # slope only inside transitions (core follows w's own variation)
    tr = slice(1400, 1400+int(np.ceil(recs[0]['ramp_m']))+1); sl = np.abs(np.diff(out[tr])).max()
    assert sl <= T5['max_abs_dw_ds']+0.001, sl                              # +0.001: the underlying width itself varies 0.0015/m
    # large step: D=3 m forces longer ramp
    meas2 = np.full(N, np.nan); meas2[1000:1400] = w[1000:1400]+3.0
    out2, rec2 = apply_override(w, meas2, ds); assert rec2[0]['ramp_m'] >= np.pi*3/(2*0.04)-1e-9
    return dict(ok=True, ramp_for_0p8_m=recs[0]['ramp_m'], ramp_for_3p0_m=rec2[0]['ramp_m'], max_slope=float(sl))
if __name__ == '__main__': print(selftest())
