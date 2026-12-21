"""V3-G2 ... V3-G10, V3-D3 (SDD v3 s6.2, s6.1).  Tolerances from docs/v3_thresholds.json (T-7, T-12), read at run time.
Run: python3 -I -B -m pytest -q ruler_v3/tests_v3/test_v3_g.py   (single process)"""
import json
import math
from pathlib import Path

import numpy as np
import pytest

import ruler_v3.params as p3
import ruler_v3.sim as s3
import ruler_v3.track as t3
import ruler_v3.vehicle as v3
from ruler_v3.road import road_terms
from ruler_v3.tests_v3.helpers3 import G, const_road, lossless_params, run, wheel

ROOT = Path(__file__).resolve().parents[2]
TH = json.load(open(ROOT / "docs" / "v3_thresholds.json"))
T12 = TH["T-12"]
T7 = TH["T-7"]


def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)


# ---------------------------------------------------------------------------------------------------------------- G2
@pytest.mark.parametrize("mu", [0.08, -0.06, 0.15])
def test_V3_G2_constant_slope_coasting(mu):
    """Coasting on a constant slope, no drag/aero/rolling, no tyre force: v(t) = v0 - g sin(mu) t, path length l = v0 t - g sin(mu) t^2/2."""
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    v0, T, theta = 40.0, 6.0, 0.7
    E = const_road(mu=mu)
    (X, Y, psi, vx, vy, r, ax, ay), RS = run(P, (0.0, 0.0, theta, v0, 0.0, 0.0), E, int(T * 1000), rs0=(0.0, 0.0, theta))
    a = G * math.sin(mu)
    assert rel(vx, v0 - a * T) <= T12["G2"]
    ell = v0 * T - 0.5 * a * T * T
    assert rel(RS[0], ell * math.cos(mu)) <= T12["G2"]                      # planar arc length = l cos(mu)
    sh = (X * math.cos(theta) + Y * math.sin(theta))
    assert rel(sh, ell * math.cos(mu)) <= T12["G2"]                         # horizontal displacement along the heading
    assert abs(-X * math.sin(theta) + Y * math.cos(theta)) <= 1e-9 * max(1.0, abs(sh))


# ---------------------------------------------------------------------------------------------------------------- G3
@pytest.mark.parametrize("mu", [0.07, -0.05, 0.0])
def test_V3_G3_braking_distance_on_slope(mu):
    """Constant commanded brake force F (below the tyre limit): d = v0^2 / (2 (a_b + g sin(mu))), a_b = F/m (up-slope mu > 0 shortens)."""
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    F, v0, theta = 6000.0, 45.0, -0.4
    ab = F / p["m"]
    aeff = ab + G * math.sin(mu)
    E = const_road(mu=mu)
    state = (0.0, 0.0, theta, v0, 0.0, 0.0)
    nfull = int((v0 / aeff) * 1000) - 2
    st, RS = run(P, state, E, nfull, Fx=-F, rs0=(0.0, 0.0, theta))
    vx_left = st[3]
    hfin = vx_left / aeff                                                   # exact remaining time (polynomial solution is RK4-exact)
    st2, RS2 = run(P, st[:6], E, 1, Fx=-F, rs0=tuple(RS), h=hfin)
    assert abs(st2[3]) <= 1e-9 * v0                                          # stopped
    ell = RS2[0] / math.cos(mu)
    assert rel(ell, v0 * v0 / (2.0 * aeff)) <= T12["G3"]


# ---------------------------------------------------------------------------------------------------------------- G4
def test_V3_G4_normal_load_identity(loops=None):
    """sum Fz = N_s + F_down for random (mu, phi, kappa_n, v, a_x, a_y) whenever no wheel/axle is clamped."""
    p = p3.load_params({"flat": False})
    P = p3.params_array(p)
    rng = np.random.default_rng(4)
    used = 0
    for _ in range(4000):
        mu, phi = rng.uniform(-0.15, 0.15), rng.uniform(-0.2, 0.2)
        kn = rng.uniform(-2e-4, 3e-3)
        vx, vy = rng.uniform(10.0, 60.0), rng.uniform(-3.0, 3.0)
        ax, ay = rng.uniform(-9.0, 9.0), rng.uniform(-9.0, 9.0)
        E = const_road(mu=mu, phi=phi, kv=0.0)
        E[0][4, :] = kn                                                      # kappa_n row set directly (identity test)
        out = wheel(P, vx, vy, 0.1, ax, ay, E)
        Fz = out[v3.O_FZ:v3.O_FZ + 4]
        Ns = p["m"] * (((G * math.cos(mu)) * math.cos(phi)) + ((vx * vx + vy * vy) * kn))
        Fdown = 0.5 * p["rho"] * p["ClA"] * vx * vx
        if Fz.min() <= 0.0 or out[v3.O_FZF] <= 0.0 or out[v3.O_FZR] <= 0.0:
            continue
        used += 1
        assert rel(Fz.sum(), Ns + Fdown) <= T12["G4_unclamped"]
    assert used > 1500


# ---------------------------------------------------------------------------------------------------------------- G5
def test_V3_G5_vertical_circle_valley_crest_liftoff():
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    m = p["m"]
    for kv in (1.0 / 300.0, 1.0 / 1000.0):                                   # valley: N = m (g + v^2 kv)
        for v in (20.0, 45.0):
            out = wheel(P, v, 0.0, 0.0, 0.0, 0.0, const_road(kv=kv))
            assert rel(out[v3.O_FZ:v3.O_FZ + 4].sum(), m * (G + v * v * kv)) <= T12["G5"]
    R = 400.0                                                                # crest, kappa_v = -1/R: lift-off at v = sqrt(g R)
    vlo = math.sqrt(G * R)
    below = wheel(P, vlo * (1 - 1e-4), 0.0, 0.0, 0.0, 0.0, const_road(kv=-1.0 / R))
    assert below[v3.O_FZ:v3.O_FZ + 4].sum() > 0.0
    assert rel(below[v3.O_FZ:v3.O_FZ + 4].sum(), m * (G - (vlo * (1 - 1e-4)) ** 2 / R)) <= 1e-6
    above = wheel(P, vlo * 1.2, 0.0, 0.0, 0.0, 0.0, const_road(kv=-1.0 / R))   # airborne: N_s < 0 -> axle loads clamp at 0 (v2 T.1.3 r5)
    assert above[v3.O_FZ:v3.O_FZ + 4].sum() == 0.0
    assert (above[v3.O_FZ:v3.O_FZ + 4] >= 0.0).all()
    # with aero (nothing clamped here): sum Fz = N_s + F_down exactly, N_s < 0
    pa = p3.load_params({"flat": False})
    Pa = p3.params_array(pa)
    ab = wheel(Pa, vlo * 1.2, 0.0, 0.0, 0.0, 0.0, const_road(kv=-1.0 / R))
    Fd = 0.5 * pa["rho"] * pa["ClA"] * (vlo * 1.2) ** 2
    Ns_a = pa["m"] * (G - (vlo * 1.2) ** 2 / R)
    assert Ns_a < 0.0
    assert rel(ab[v3.O_FZ:v3.O_FZ + 4].sum(), Ns_a + Fd) <= 1e-12


def test_V3_G5_airborne_counter_in_simulator():
    """result['airborne_steps'] counts sub-steps with N_s <= 0; zero on a flat track and on the unmodified silverstone profile."""
    tr = t3.load_track("silverstone")
    assert s3.Simulator(tr, p3.load_params({"flat": True})).result()["airborne_steps"] == 0
    tr.elev = dict(tr.elev)
    tr.elev["kappa_v"] = np.full(tr.N, -0.05)                                # crest everywhere: N_s <= 0 above sqrt(g/0.05) = 14 m/s (v0 = 20 m/s)
    sim = s3.Simulator(tr, p3.load_params({"flat": False}))
    for _ in range(5):
        sim.step(0.0, 0.0, sim.gear0)
    assert sim.result()["airborne_steps"] > 0                              


# ---------------------------------------------------------------------------------------------------------------- G6
@pytest.mark.parametrize("phi_deg,R", [(8.0, 120.0), (15.0, 90.0), (3.0, 300.0)])
def test_V3_G6_zero_lateral_force_banked_circle(phi_deg, R):
    """Horizontal circle (radius R), constant banking phi, speed v = sqrt(R g tan(phi)): the tyre lateral force needed is zero
    (|m (v^2 Omega_z - g cos(mu) sin(phi))| / (m g) <= T-7), and a tyre-free body (mu0 = 0, so every tyre force is exactly 0) stays in
    steady circular motion for 5 s: speed, yaw rate and n unchanged, psi advancing at kappa_h * v."""
    phi = math.radians(phi_deg)
    kh = 1.0 / R
    v = math.sqrt(R * G * math.tan(phi))
    t = road_terms(np.array([kh]), np.array([0.0]), np.array([phi]), np.array([0.0]))
    Oz = float(t["Oz"][0])
    need = abs(v * v * Oz - G * math.cos(0.0) * math.sin(phi)) / G                  # |F_y,required| / (m g)
    assert need <= T7["abs_sumFyb_over_mg_max"]
    p = lossless_params(flat=False, mu0_f=0.0, mu0_r=0.0)
    P = p3.params_array(p)
    E = const_road(phi=phi, kh=kh, N=8, ds=2 * math.pi * R / 8.0)
    r0 = Oz * v
    st, RS = run(P, (0.0, 0.0, 0.3, v, 0.0, r0), E, 5000, rs0=(0.0, 0.0, 0.3))
    assert abs(st[3] - v) / v <= T12["G6_vmax"]
    assert abs(st[4]) <= 1e-6
    assert abs(st[5] - r0) <= 1e-6 * abs(r0)
    assert abs(RS[1]) <= 1e-6
    assert abs((st[2] - 0.3) - kh * v * 5.0) <= 1e-6                                 # psi advanced by kappa_h * v * T


def test_V3_G6_vmax_with_friction():
    """Point-mass limit with friction (v_max^2 = R g (sin phi + mu cos phi)/(cos phi - mu sin phi)) from the 3D force balance
    m v^2 Omega_z = F_y + m g sin(phi) with |F_y| = mu_t N, N = m (g cos(phi) + v^2 kappa_n) (kappa_n = kappa_g sin(phi))."""
    R, phi, mut = 100.0, math.radians(10.0), 1.3
    kh = 1.0 / R
    t = road_terms(np.array([kh]), np.array([0.0]), np.array([phi]), np.array([0.0]))
    Oz, kn = float(t["Oz"][0]), float(t["kn"][0])
    # solve m v^2 Oz - m g sin(phi) = mut m (g cos(phi) + v^2 kn)
    v2 = G * (math.sin(phi) + mut * math.cos(phi)) / (Oz - mut * kn)
    vmax_ref = math.sqrt(R * G * (math.sin(phi) + mut * math.cos(phi)) / (math.cos(phi) - mut * math.sin(phi)))
    assert rel(math.sqrt(v2), vmax_ref) <= T12["G6_vmax"]


# ---------------------------------------------------------------------------------------------------------------- G7
def _frame(th, mu, ph):
    def Rz(a): return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    def Ry(a): return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    def Rx(a): return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    return Rz(th) @ Ry(-mu) @ Rx(-ph)


def test_V3_G7_road_terms_vs_frame_derivative():
    """Omega_z = e_y.de_x/dl, kappa_n = e_z.de_x/dl, Omega_x = -e_z.de_y/dl from a numerically differentiated frame; and the invariant."""
    rng = np.random.default_rng(7)
    for _ in range(40):
        th0, mu0, ph0 = rng.uniform(-3, 3), rng.uniform(-0.2, 0.2), rng.uniform(-0.25, 0.25)
        thp, mup, php = rng.uniform(-0.02, 0.02), rng.uniform(-0.005, 0.005), rng.uniform(-0.01, 0.01)    # d/dl of each angle
        h = 1e-6
        Rp = _frame(th0 + thp * h, mu0 + mup * h, ph0 + php * h)
        Rm = _frame(th0 - thp * h, mu0 - mup * h, ph0 - php * h)
        R0 = _frame(th0, mu0, ph0)
        dR = (Rp - Rm) / (2 * h)
        S = R0.T @ dR
        Oz_fd, kn_fd, Ox_fd = S[1, 0], S[2, 0], -S[2, 1]
        kg = thp * math.cos(mu0)                                              # kappa_g = theta' cos(mu)
        kh = kg / math.cos(mu0) ** 2                                          # kappa_h = kappa_g / cos^2(mu)
        t = road_terms(np.array([kh]), np.array([mu0]), np.array([ph0]), np.array([mup]), np.array([php / math.cos(mu0)]))   # dphi/ds = php / cos(mu)
        assert abs(float(t["Oz"][0]) - Oz_fd) <= 1e-8
        assert abs(float(t["kn"][0]) - kn_fd) <= 1e-8
        assert abs(float(t["Ox"][0]) - Ox_fd) <= 1e-8
        assert abs(float(t["kn"][0]) ** 2 + float(t["Oz"][0]) ** 2 - (mup ** 2 + kg ** 2)) <= 1e-14


def test_V3_G7_helix_closed_form():
    """Helix (phi = 0, radius a, climb angle mu): kappa_g = cos^2(mu)/a, kappa_n = 0, Omega_x = -sin(mu) cos(mu)/a."""
    a, mu = 50.0, 0.12
    t = road_terms(np.array([1.0 / a]), np.array([mu]), np.array([0.0]), np.array([0.0]), np.array([0.0]))
    assert rel(float(t["kg"][0]), math.cos(mu) ** 2 / a) <= T12["G2"]
    assert rel(float(t["Oz"][0]), math.cos(mu) ** 2 / a) <= T12["G2"]
    assert float(t["kn"][0]) == 0.0
    assert rel(float(t["Ox"][0]), -math.sin(mu) * math.cos(mu) / a) <= T12["G2"]


# ---------------------------------------------------------------------------------------------------------------- G8
def test_V3_G8_energy_conservation_closed_profile():
    """Lossless coasting along a straight with a closed (periodic) elevation profile: 1/2 m v^2 + m g z is conserved."""
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    N, ds = 20000, 0.05
    L = N * ds
    s = np.arange(N) * ds
    z = 6.0 * np.sin(2 * math.pi * s / L * 2) + 3.0 * np.sin(2 * math.pi * s / L * 5 + 1.0)
    gz = np.gradient(z, ds)                                                   # periodic profile: use wrap-around differences
    gz = (np.roll(z, -1) - np.roll(z, 1)) / (2 * ds)
    mu = np.arctan(gz)
    zz = (np.roll(gz, -1) - np.roll(gz, 1)) / (2 * ds)
    kv = zz / (1 + gz * gz) ** 1.5
    from ruler_v3.road import road_table
    E = (road_table(np.zeros(N), mu, np.zeros(N), kv), ds, N, L)
    v0 = 25.0
    T = 20.0
    zs = [0.0]
    ls = [0.0]

    def tr(i, st, RS):
        pass
    # z along the path from the profile: z(s_planar) by interpolation; compare energy at several times
    X = 0.0
    res = []
    state = (0.0, 0.0, 0.0, v0, 0.0, 0.0)
    RSv = (0.0, 0.0, 0.0)
    for chunk in range(20):
        state, RSv = run(P, state[:6], E, 1000, rs0=RSv)
        spos = RSv[0] % L
        zpos = np.interp(spos, np.append(s, L), np.append(z, z[0]))
        E_tot = 0.5 * state[3] ** 2 + G * zpos
        res.append(E_tot)
    drift = (max(res) - min(res)) / (0.5 * v0 * v0)
    assert drift <= T12["G8_drift"]


# ---------------------------------------------------------------------------------------------------------------- G9
def test_V3_G9_closure_all_data_files():
    names = sorted(p.name for p in (ROOT / "data_v3" / "tracks").iterdir())
    assert len(names) == 25
    for n in names:
        d = ROOT / "data_v3" / "tracks" / n
        e = np.load(d / "elevation.npz")
        meta = json.loads((d / "meta.json").read_text())
        ds = meta["length_m"] / len(e["s"])
        g = np.tan(e["mu"])
        assert abs(g.sum() * ds) <= T12["G9_m"]
        zc = np.concatenate([[0.0], np.cumsum(0.5 * (g[:-1] + g[1:])) * ds])
        assert np.abs(e["z"] - zc).max() <= T12["G9_m"]
        assert abs(float(e["z"][-1]) + 0.5 * (g[-1] + g[0]) * ds - float(e["z"][0])) <= T12["G9_m"]      # z(L) = z(0)
        L3 = np.sum(np.sqrt(1.0 + g * g)) * ds
        assert L3 >= meta["length_m"]
        assert abs(float(e["phi"][0]) - float(e["phi"][-1])) <= math.radians(1.0)          # phi periodic (continuous across the seam)


# ---------------------------------------------------------------------------------------------------------------- G10
@pytest.mark.parametrize("mu,phi,R", [(0.06, 0.1, 80.0), (-0.1, -0.05, 150.0), (0.0, 0.12, 60.0)])
def test_V3_G10_helix_path_closes(mu, phi, R):
    """psi_rel = 0, constant speed on a helix (constant mu, phi, radius R): after one turn the horizontal path closes (<= 1e-6 m)
    and psi has advanced by exactly 2 pi.  Uses the kernel derivative (Xd, Yd, psid, sdot, thd), integrated with RK4."""
    p = lossless_params(flat=False)
    P = p3.params_array(p)
    kh = 1.0 / R
    t = road_terms(np.array([kh]), np.array([mu]), np.array([phi]), np.array([0.0]))
    Oz = float(t["Oz"][0])
    v = 30.0
    r = Oz * v / 1.0                                                            # r = Omega_z * l_dot  (n = 0, l_dot = v)
    E = const_road(mu=mu, phi=phi, kh=kh, N=8, ds=2 * math.pi * R / 8.0)
    sdot = v * math.cos(mu)
    Tlap = 2.0 * math.pi / (kh * sdot)
    nstep = 20000
    h = Tlap / nstep
    out = np.zeros(v3.N_OUT)
    T3 = np.zeros(v3.N_T3)

    def f(y):
        X, Y, psi, th = y
        T3[v3.T_TH] = th
        T3[v3.T_N] = 0.0
        v3.road_at(E[0], E[1], E[2], E[3], 0.0, T3)
        d = v3._derivs(psi, v, 0.0, r, 0.0, 0.0, 0.0, 0.0, 1, 0, P, T3, out)
        return np.array([d[0], d[1], d[2], d[10]])
    y = np.array([0.0, 0.0, 0.2, 0.2])
    y0 = y.copy()
    for _ in range(nstep):
        k1 = f(y)
        k2 = f(y + 0.5 * h * k1)
        k3 = f(y + 0.5 * h * k2)
        k4 = f(y + h * k3)
        y = y + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
    assert math.hypot(y[0] - y0[0], y[1] - y0[1]) <= 1e-6
    assert abs((y[2] - y0[2]) - 2 * math.pi) <= 1e-9
    assert abs((y[3] - y0[3]) - 2 * math.pi) <= 1e-9


def test_V3_G10_flat_psidot_equals_r_bytes():
    p = p3.load_params({"flat": True, "force_3d": True})
    P = p3.params_array(p)
    out = np.zeros(v3.N_OUT)
    for r in (0.3, -0.0, 0.0, -1.7):
        E, ds, N, L = v3.flat_road(0.02)
        T3 = v3.t3_flat(0.02, 0.5, 2.0)
        d = v3._derivs(1.1, 30.0, 1.0, r, 0.1, 100.0, 0.0, 0.0, 3, 0, P, T3, out)
        assert np.array([d[2]]).tobytes() == np.array([r]).tobytes()


# ---------------------------------------------------------------------------------------------------------------- D3
def _lap_log(name, over):
    from ruler_v2.controllers.reference import ReferenceController
    tr = t3.load_track(name)
    ctrl = ReferenceController(name)
    return s3.run_policy(ctrl.act, tr, p3.load_params(over), record=True)


def test_V3_D3_switches_off_equal_v2():
    import ruler_v2.params as p2
    import ruler_v2.sim as s2
    import ruler_v2.track as t2
    from ruler_v2.controllers.reference import ReferenceController
    ctrl = ReferenceController("austin")
    r2 = s2.run_policy(ctrl.act, t2.load_track("austin"), p2.load_params(), record=True)
    off = _lap_log("austin", {"gravity": False, "normal_curv": False, "bank": False, "dyn_body": False})
    assert r2["log"].shape == off["log"].shape
    assert r2["log"].tobytes() == off["log"].tobytes()
    assert np.array([r2["lap2"]]).tobytes() == np.array([off["lap2"]]).tobytes()


@pytest.mark.parametrize("sw", ["gravity", "normal_curv", "bank"])
def test_V3_D3_each_switch_alone_matters(sw):
    """Anti-vacuity: with only one new term ON the log differs from v2 (each switch really controls something)."""
    over = {"gravity": False, "normal_curv": False, "bank": False, "dyn_body": False}
    over[sw] = True
    import ruler_v2.params as p2
    import ruler_v2.sim as s2
    import ruler_v2.track as t2
    from ruler_v2.controllers.reference import ReferenceController
    r2 = s2.run_policy(ReferenceController("austin").act, t2.load_track("austin"), p2.load_params(), record=True)
    on = _lap_log("austin", over)
    assert r2["log"].tobytes() != on["log"].tobytes()


# ---------------------------------------------------------------------------------------------------------------- G11
def _ref_derivs_tyrefree(vx, vy, r, psi, T, grav):
    """Independent implementation of the SDD v3 s3.4 equations for a tyre-free, drag-free body (all non-gravity forces are zero)."""
    smu, cmu, sphi, cphi, kn, Oz, kh, th, n = T
    pr = psi - th
    gx, gy = (-G * smu, G * cmu * sphi) if grav else (0.0, 0.0)
    vxd = vy * r + gx * math.cos(pr) + gy * math.sin(pr)
    vyd = -vx * r + (-gx * math.sin(pr) + gy * math.cos(pr))
    vt = vx * math.cos(pr) - vy * math.sin(pr)
    vl = vx * math.sin(pr) + vy * math.cos(pr)
    exh = (cmu * math.cos(th), cmu * math.sin(th))
    eyh = (smu * sphi * math.cos(th) - cphi * math.sin(th), smu * sphi * math.sin(th) + cphi * math.cos(th))
    Xd = vt * exh[0] + vl * eyh[0]
    Yd = vt * exh[1] + vl * eyh[1]
    ldot = vt / (1.0 - n * Oz)
    sdot = ldot * cmu
    psid = r + sdot * (kh - Oz / cmu)
    return Xd, Yd, psid, vxd, vyd, sdot, vl, kh * sdot


@pytest.mark.parametrize("grav", [True, False])
def test_V3_G11_derivs_match_spec_equations(grav):
    p = lossless_params(flat=False, mu0_f=0.0, mu0_r=0.0, gravity=grav)
    P = p3.params_array(p)
    rng = np.random.default_rng(11 + int(grav))
    out = np.zeros(v3.N_OUT)
    for _ in range(300):
        mu, phi, kv = rng.uniform(-0.2, 0.2), rng.uniform(-0.25, 0.25), rng.uniform(-3e-3, 3e-3)
        mu = 0.0 if rng.random() < 0.3 else mu                      # exactly flat longitudinally but banked: the phi-only branch
        kh = rng.uniform(-0.02, 0.02)
        t = road_terms(np.array([kh]), np.array([mu]), np.array([phi]), np.array([kv]))
        T = np.array([float(t["smu"][0]), float(t["cmu"][0]), float(t["sphi"][0]), float(t["cphi"][0]), float(t["kn"][0]), float(t["Oz"][0]), kh,
                      rng.uniform(-3, 3), rng.uniform(-6, 6)])
        vx, vy, r, psi = rng.uniform(5, 70), rng.uniform(-6, 6), rng.uniform(-1, 1), rng.uniform(-3, 3)
        d = v3._derivs(psi, vx, vy, r, 0.0, 0.0, 0.0, 0.0, 1, 0, P, T.copy(), out)
        ref = _ref_derivs_tyrefree(vx, vy, r, psi, T, grav)
        got = (d[0], d[1], d[2], d[3], d[4], d[8], d[9], d[10])
        for g_, r_ in zip(got, ref):
            assert abs(g_ - r_) <= 1e-12 * max(1.0, abs(r_))


def test_V3_G11_step_core_integrates_s_n_theta():
    """RS = [s, n, theta] advance with s_dot, n_dot = v_l, theta_dot = kappa_h s_dot (psi_rel = 0.2 rad, tyre-free body, short time)."""
    p = lossless_params(flat=False, mu0_f=0.0, mu0_r=0.0, gravity=False)
    P = p3.params_array(p)
    E = const_road(mu=0.05, kh=0.004)
    v, psirel, th0 = 30.0, 0.2, 0.5
    st, RS = run(P, (0.0, 0.0, th0 + psirel, v, 0.0, 0.0), E, 100, rs0=(10.0, 1.0, th0))
    Oz = float(road_terms(np.array([0.004]), np.array([0.05]), np.array([0.0]), np.array([0.0]))["Oz"][0])
    cmu = math.cos(0.05)

    def f(y):                                   # y = [s, n, theta, psirel];  body velocity (v, 0) constant (r = 0, no forces)
        s_, n_, th_, pr_ = y
        vt = v * math.cos(pr_)
        vl = v * math.sin(pr_)
        ldot = vt / (1.0 - n_ * Oz)
        sdot = ldot * cmu
        return np.array([sdot, vl, 0.004 * sdot, -ldot * Oz])
    y = np.array([10.0, 1.0, th0, psirel])
    h = 1e-4
    for _ in range(1000):
        k1 = f(y); k2 = f(y + 0.5 * h * k1); k3 = f(y + 0.5 * h * k2); k4 = f(y + h * k3)
        y = y + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
    assert abs(RS[0] - y[0]) <= 1e-6 and abs(RS[1] - y[1]) <= 1e-6 and abs(RS[2] - y[2]) <= 1e-9
    assert abs((st[2] - RS[2]) - y[3]) <= 1e-9                              # psi - theta = psi_rel
