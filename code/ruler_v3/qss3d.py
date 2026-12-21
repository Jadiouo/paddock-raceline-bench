"""Independent quasi-steady-state point-mass lap time on the FIXED centre line (SDD v3 s6.4 item 3, V3-X1 style; T_QSS,v3 of T-11): g-g-g friction
limit with N_s, gravity along the road, no tyre model, no OCP code shared.  Used only as a direction-of-effect cross-check (sign of
the 3D - flat lap time difference); it is not a physical validation.
Per node (Omega_z, kappa_n, mu, phi from the SDD v3 s3.3 formulas):
  lateral force needed   Fy = m (v^2 Omega_z - g cos(mu) sin(phi))
  normal load            N  = m (g cos(mu) cos(phi) + v^2 kappa_n) + F_down(v)
  available longitudinal sqrt((mu_t N)^2 - Fy^2), drive also <= min(Fd_max, P_max / v), brake <= Fb_max
  dv^2/dl = 2 (F_x - F_drag - F_roll -+ m g sin(mu)) / m  (forward/backward passes, repeated around the lap)"""
import numpy as np


def lap_time(p, s, kh, mu, phi, kv, mu_t=None, laps=3):
    m, g, rho = p["m"], p["g"], p["rho"]
    mu_t = 0.5 * (p["mu0_f"] + p["mu0_r"]) if mu_t is None else mu_t
    N = len(s)
    L = s[-1] + (s[1] - s[0])
    ds = L / N
    cmu, smu, cphi, sphi = np.cos(mu), np.sin(mu), np.cos(phi), np.sin(phi)
    kg = kh * cmu * cmu
    Oz = kg * cphi - kv * sphi
    kn = kv * cphi + kg * sphi
    dl = ds / cmu
    vg = np.arange(4.0, 95.0, 0.25)[:, None]
    Fy = m * (vg ** 2 * Oz[None, :] - g * cmu[None, :] * sphi[None, :])
    Fdown = 0.5 * rho * p["ClA"] * vg ** 2
    Nn = m * (g * cmu[None, :] * cphi[None, :] + vg ** 2 * kn[None, :]) + Fdown
    feas = (np.abs(Fy) <= mu_t * np.maximum(Nn, 0.0))
    bad = ~feas
    first_bad = np.where(bad.any(axis=0), bad.argmax(axis=0), len(vg))
    vlim = np.where(first_bad > 0, vg[np.maximum(first_bad - 1, 0), 0], 4.0)
    vlim = np.minimum(vlim, 90.0)

    def fx_avail(v, i, brake):
        Fy_ = m * (v * v * Oz[i] - g * cmu[i] * sphi[i])
        N_ = m * (g * cmu[i] * cphi[i] + v * v * kn[i]) + 0.5 * rho * p["ClA"] * v * v
        lim = np.sqrt(max((mu_t * max(N_, 0.0)) ** 2 - Fy_ ** 2, 0.0))
        return min(lim, p["Fb_max"]) if brake else min(lim, p["Fd_max"], p["P_max"] / max(v, 1.0))

    v = vlim.copy()
    for _ in range(laps):
        for i in range(2 * N):                                    # forward
            a, b = i % N, (i + 1) % N
            Fd = 0.5 * rho * p["CdA"] * v[a] ** 2 + p["F_roll"]
            acc = (fx_avail(v[a], a, False) - Fd - m * g * smu[a]) / m
            v[b] = min(v[b], np.sqrt(max(v[a] ** 2 + 2.0 * acc * dl[a], 1.0)))
        for i in range(2 * N, 0, -1):                             # backward
            b, a = i % N, (i - 1) % N
            Fd = 0.5 * rho * p["CdA"] * v[b] ** 2 + p["F_roll"]
            dec = (fx_avail(v[b], b, True) + Fd + m * g * smu[a]) / m
            v[a] = min(v[a], np.sqrt(max(v[b] ** 2 + 2.0 * dec * dl[a], 1.0)))
    vn = np.roll(v, -1)
    return float(np.sum(2.0 * dl / (v + vn)))
