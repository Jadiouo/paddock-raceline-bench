"""Minimal geodesy: WGS84 UTM (Krueger series), no external packages."""
import math
import numpy as np
A_W, F_W = 6378137.0, 1/298.257223563
K0 = 0.9996
def _coef(a=A_W, f=F_W):
    n = f/(2-f)
    A = a/(1+n)*(1+n**2/4+n**4/64)
    al = [n/2-2*n**2/3+5*n**3/16, 13*n**2/48-3*n**3/5, 61*n**3/240]
    be = [n/2-2*n**2/3+37*n**3/96, n**2/48+n**3/15, 17*n**3/480]
    de = [2*n-2*n**2/3-2*n**3, 7*n**2/3-8*n**3/5, 56*n**3/15]
    return n, A, al, be, de
def utm_zone(lon): return int((lon+180)//6)+1
def fwd(lat, lon, lon0_deg, k0=K0, fe=500000.0, a=A_W, f=F_W):
    n, A, al, _, _ = _coef(a, f)
    p, dl = np.radians(lat), np.radians(np.asarray(lon)-lon0_deg)
    e = math.sqrt(f*(2-f)); 
    sp = np.sin(p)
    t = np.sinh(np.arctanh(sp) - e*np.arctanh(e*sp))
    xi = np.arctan2(t, np.cos(dl)); eta = np.arctanh(np.sin(dl)/np.sqrt(1+t*t))
    x = eta.copy(); y = xi.copy()
    for j in (1, 2, 3):
        x = x + al[j-1]*np.cos(2*j*xi)*np.sinh(2*j*eta)
        y = y + al[j-1]*np.sin(2*j*xi)*np.cosh(2*j*eta)
    return fe + k0*A*x, k0*A*y
def inv(x, y, lon0_deg, k0=K0, fe=500000.0, a=A_W, f=F_W):
    n, A, _, be, de = _coef(a, f)
    xi = np.asarray(y)/(k0*A); eta = (np.asarray(x)-fe)/(k0*A)
    xp, ep = xi.copy(), eta.copy()
    for j in (1, 2, 3):
        xp = xp - be[j-1]*np.sin(2*j*xi)*np.cosh(2*j*eta)
        ep = ep - be[j-1]*np.cos(2*j*xi)*np.sinh(2*j*eta)
    chi = np.arcsin(np.sin(xp)/np.cosh(ep))
    p = chi.copy()
    for j in (1, 2, 3): p = p + de[j-1]*np.sin(2*j*chi)
    lam = np.arctan2(np.sinh(ep), np.cos(xp))
    return np.degrees(p), lon0_deg+np.degrees(lam)
if __name__ == '__main__':
    lat, lon = np.array([50.4372, -37.85, 0.0]), np.array([5.9714, 144.968, 3.0])
    for la, lo in zip(lat, lon):
        l0 = (utm_zone(lo)-1)*6-180+3
        x, y = fwd(la, lo, l0); la2, lo2 = inv(x, y, l0)
        print(la, lo, x, y, abs(la2-la), abs(lo2-lo))
    print('equator lon0+1deg expect x-500000 ~ 111319.49*0.9996=', 111319.49*0.9996, fwd(0.0, 4.0, 3.0)[0]-500000)
