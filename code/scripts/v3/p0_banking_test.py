"""End-to-end sign/magnitude test of p0_process.banking() with a synthetic banked circle (left turn, inside edge lower => phi>0), through the lat/lon path.
python3 -I -B scripts/v3/p0_banking_test.py"""
import os, sys, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo, p0_process as P
lon0 = 9.0; R = 120.0; ds = 1.0; N = int(2*math.pi*R/ds)
th = np.arange(N)/N*2*math.pi
cx, cy = 600000.0, 5400000.0
U = np.column_stack([cx+R*np.cos(th), cy+R*np.sin(th)])        # CCW => left turn, left normal points to centre
phi0 = math.radians(8.0)
class Samp:
    def sample(self, lat, lon):
        x, y = geo.fwd(lat, lon, lon0); r = np.hypot(x-cx, y-cy)
        return np.tan(phi0)*(r-R)                                 # outside higher => inside (left) lower
wL = np.full(N, 6.0); wR = np.full(N, 6.0)
phi, vf, rms = P.banking(U, 0.0, wL, wR, Samp(), lon0, 2*math.pi*R/N)
err = np.degrees(phi)-8.0
print('recovered mean %.4f deg, max abs err %.4f deg, valid %.3f' % (np.degrees(phi).mean(), np.abs(err).max(), vf))
assert np.abs(err).max() < 0.05 and vf == 1.0
# right turn (CW): same surface sign => phi negative
phi2, _, _ = P.banking(U[::-1].copy(), 0.0, wL, wR, Samp(), lon0, 2*math.pi*R/N)
print('CW (right turn, same surface): mean %.3f deg (expect -8 + small curvature effect)' % np.degrees(phi2).mean())
assert abs(np.degrees(phi2).mean()+8.0) < 0.05
print('OK')

# ---- addendum 2: locally mis-registered sections are skipped (phi = 0, not interpolated, not "measured")
skip = np.zeros(N, bool)
skip[300:420] = True                                   # a 120 m arc
phi3, vf3, _ = P.banking(U, 0.0, wL, wR, Samp(), lon0, 2*math.pi*R/N, skip=skip)
d3 = np.degrees(phi3)
assert np.abs(d3[330:390]).max() < 1e-9, 'inside the skipped arc (beyond the 40 m average) phi must be exactly 0'
assert np.abs(d3[:260] - 8.0).max() < 0.05 and np.abs(d3[460:] - 8.0).max() < 0.05, 'outside the arc phi is recovered'
assert abs(vf3 - (1 - 120.0/N)) < 0.01 + 4.0/N * 2, 'valid fraction excludes the skipped sections'
print('masking OK: arc phi=0, rest 8.000 deg, valid fraction %.3f' % vf3)
