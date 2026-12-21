"""Road-frame terms (SDD v3 s3.3, Frenet-Serret ribbon).  Sign convention (S0 appendix s1, checked against Perantoni & Limebeer 2015):
R = Rz(theta) Ry(-mu) Rx(-phi); mu > 0 climbing; phi > 0 left edge lower; kappa_v > 0 valley (compression).
    kappa_g = kappa_h cos^2(mu)
    Omega_z = kappa_g cos(phi) - kappa_v sin(phi)
    kappa_n = kappa_v cos(phi) + kappa_g sin(phi)
    Omega_x = (dphi/ds) cos(mu) - kappa_g tan(mu)          (only when dphi/ds is given; used by the body model, P4)
The evaluation order below is the one the simulator uses (E table), so tests and simulator share the same doubles."""
import numpy as np


def road_terms(kappa_h, mu, phi, kappa_v, dphi_ds=None):
    cmu = np.cos(mu)
    smu = np.sin(mu)
    cphi = np.cos(phi)
    sphi = np.sin(phi)
    kg = kappa_h * (cmu * cmu)
    Oz = kg * cphi - kappa_v * sphi
    kn = kappa_v * cphi + kg * sphi
    Ox = None if dphi_ds is None else dphi_ds * cmu - kg * np.tan(mu)
    return dict(smu=smu, cmu=cmu, sphi=sphi, cphi=cphi, kg=kg, Oz=Oz, kn=kn, Ox=Ox)


def road_table(kappa_h, mu, phi, kappa_v, ds=None):
    """(9, N) table [sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z, kappa_h, dphi/dl, d2phi/dl2] for the simulator kernels.
    The last two rows (banking rate along the 3D arc length, for the body-roll road forcing) need the grid spacing `ds`; without it they are 0."""
    t = road_terms(kappa_h, mu, phi, kappa_v)
    N = len(np.atleast_1d(mu))
    if ds is None:
        d1 = d2 = np.zeros(N)
    else:
        dphi_ds = (np.roll(phi, -1) - np.roll(phi, 1)) / (2.0 * ds)            # periodic central differences
        d2phi_ds2 = (np.roll(phi, -1) - 2.0 * phi + np.roll(phi, 1)) / (ds * ds)   # compact 3-point stencil
        dmu_ds = (np.roll(mu, -1) - np.roll(mu, 1)) / (2.0 * ds)
        d1 = dphi_ds * t["cmu"]                                                 # d/dl = cos(mu) d/ds
        d2 = t["cmu"] * t["cmu"] * d2phi_ds2 - t["cmu"] * t["smu"] * dmu_ds * dphi_ds   # d2/dl2 = cos^2 phi_ss - cos sin mu_s phi_s
    return np.ascontiguousarray(np.vstack([t["smu"], t["cmu"], t["sphi"], t["cphi"], t["kn"], t["Oz"], kappa_h, d1, d2]))
