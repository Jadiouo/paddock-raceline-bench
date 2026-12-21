"""Profile smoothing primitives (SDD v3 s2.5, T-15). Periodic (closed-loop) Savitzky-Golay on a uniform 1 m grid."""
import numpy as np
from scipy.signal import savgol_coeffs
def _odd(n): n = int(round(n)); return n if n % 2 else n+1
def sg_periodic(y, ds, window_m, order, deriv):
    """derivative of order `deriv` of the local polynomial (degree `order`) fit over `window_m`, periodic wrap. Units: y/m^deriv."""
    w = _odd(window_m/ds)
    h = w//2
    c = savgol_coeffs(w, order, deriv=deriv, delta=ds, use='dot')   # dot with window
    yp = np.concatenate([y[-h:], y, y[:h]])
    out = np.correlate(yp, c[::-1][::-1], mode='valid') if False else np.convolve(yp, c[::-1], mode='valid')
    return out
def grade_from_z(z, ds, window_m, order):
    """g1 = dz/ds from local fit"""
    return sg_periodic(z, ds, window_m, order, 1)
def kappa_v_from_z(z, ds, window_m=100.0):
    g = sg_periodic(z, ds, window_m, 2, 1); zz = sg_periodic(z, ds, window_m, 2, 2)
    return zz/(1+g*g)**1.5
def close_profile(g1, ds):
    """enforce sum(g1)*ds = 0 by subtracting the mean; return (g1c, closure = sum(g1)*ds before)"""
    clo = g1.sum()*ds
    return g1-g1.mean(), clo
def integrate_z(g1, ds):
    z = np.concatenate([[0.0], np.cumsum(0.5*(g1[:-1]+g1[1:]))*ds])
    # closing segment contributes g1 mean ~0 by construction
    return z
