"""V2-P1, V2-P2, V2-P3 (SDD_v2 T.4): vertical loads, lateral load transfer, left-right mirror symmetry.

References: [SD] identities I1-I4 (T.1.3) written out in the test; [OR] ruler_v3.tests.oracle for the per-wheel
formula comparison; [TB] RCVD  dW = W a_y h / t  anchor.  Tolerance classes: TOL-ALG (A), TOL-P2 (B).
Numerical thresholds that the SDD text states but does not register in T.9.1 are module constants below
(named, with their clause), never float literals inside comparisons (V2-G3).
"""
import math

import numpy as np

from ruler_v3 import vehicle as veh
from ruler_v3.controllers.reference import ReferenceController
from ruler_v3.tests import oracle, phys_common as pc, tolerances

SEED_P1 = 7
N_P1 = 20000
MIN_PER_REGION = 1000          # V2-P1: each region at least 1000 samples
N_P2 = 2000
DH = 0.05                      # V2-P2(b)(d): h -> h + 0.05
DH_RC = 0.03                   # V2-P2(b): h_rf / h_rr + 0.03
T_SCALE = 1.25                 # V2-P2(d): t_f -> 1.25 t_f
RHO_LO_P2, RHO_HI_P2 = 0.3, 0.7


def _geometry(p):
    L = p["lf"] + p["lr"]
    h_ra = (p["lr"] * p["h_rf"] + p["lf"] * p["h_rr"]) / L
    return L, h_ra, p["h"] - h_ra


def _expected_axle_loads(p, vx, a_x):
    """T.1.3 axle loads before the >= 0 clamp (test-local formulas)."""
    L = p["lf"] + p["lr"]
    Fd = pc.f_down(p, vx)
    return (p["m"] * p["g"] * p["lr"] / L - p["m"] * a_x * p["h"] / L + p["b_aero"] * Fd,
            p["m"] * p["g"] * p["lf"] / L + p["m"] * a_x * p["h"] / L + (1.0 - p["b_aero"]) * Fd)


def _expected_dF(p, a_y):
    L, h_ra, h_phi = _geometry(p)
    rho_f = p["roll_dist_f"]
    dFf = p["m"] * a_y * (rho_f * h_phi + p["lr"] / L * p["h_rf"]) / p["t_f"]
    dFr = p["m"] * a_y * ((1.0 - rho_f) * h_phi + p["lf"] / L * p["h_rr"]) / p["t_r"]
    return dFf, dFr


def _scan_p1(p, P, lat_on):
    """N_P1 random states (seed 7); returns the statistics V2-P1 asserts on."""
    rng = np.random.default_rng(SEED_P1)
    weight = p["m"] * p["g"]
    st = dict(n_free=0, n_lift=0, max_err=0.0, min_Fz=np.inf, min_axle=np.inf, lift_bad=0.0)
    for _ in range(N_P1):
        vx = rng.uniform(0.0, 85.0)
        a_x = rng.uniform(-14.0, 10.0)
        a_y = rng.uniform(-30.0, 30.0)
        ws = veh.wheel_state([0.0, 0.0, 0.0, vx, 0.0, 0.0], (0.0, 0.0), (a_x, a_y, 1, 1, 0), P)
        Fzf, Fzr = _expected_axle_loads(p, vx, a_x)
        st["min_axle"] = min(st["min_axle"], Fzf, Fzr)
        dFf, dFr = _expected_dF(p, a_y) if lat_on else (0.0, 0.0)
        scale = weight + pc.f_down(p, vx)
        st["max_err"] = max(st["max_err"], abs(float(np.sum(ws["Fz"])) - scale) / scale)
        st["min_Fz"] = min(st["min_Fz"], float(np.min(ws["Fz"])))
        if abs(dFf) > Fzf / 2.0 or abs(dFr) > Fzr / 2.0:
            st["n_lift"] += 1
            Fz = ws["Fz"]
            pairs = ((Fzf, dFf, 0 if a_y >= 0 else 1, 1 if a_y >= 0 else 0),
                     (Fzr, dFr, 2 if a_y >= 0 else 3, 3 if a_y >= 0 else 2))
            for F_ax, dF, i_in, i_out in pairs:
                if abs(dF) > F_ax / 2.0:       # lifted axle: inner wheel exactly 0, outer wheel carries the whole axle
                    st["lift_bad"] = max(st["lift_bad"], abs(Fz[i_in]) / scale, abs(Fz[i_out] - F_ax) / scale)
        else:
            st["n_free"] += 1
    return st


def test_V2_P1_vertical_load_conservation(p, P, suzuka, loops):
    """V2-P1: sum Fz_i = m g + F_down at 20,000 random states (both regions >= 1000 samples), anchors,
    lat_transfer=off repeat, and the Simulator(record=True) supplement."""
    loops(1)
    st = _scan_p1(p, P, True)
    assert st["min_axle"] > 0                       # V2-G4 item 5: no axle clamp inside the sampling box
    assert st["n_free"] >= MIN_PER_REGION and st["n_lift"] >= MIN_PER_REGION
    assert st["max_err"] < tolerances.TOL_ALG
    assert st["min_Fz"] >= 0
    assert st["lift_bad"] < tolerances.TOL_ALG
    # lat_transfer = off repeat
    p_off, P_off = pc.make_params({"lat_transfer": "off", "t_f": 0.0, "t_r": 0.0})
    st_off = _scan_p1(p_off, P_off, False)
    assert st_off["n_free"] >= MIN_PER_REGION and st_off["n_lift"] == 0
    assert st_off["max_err"] < tolerances.TOL_ALG
    assert st_off["min_Fz"] >= 0
    # anchors (no simulation, no oracle): static loads, F_down at 60 m/s
    L = p["lf"] + p["lr"]
    w0 = veh.wheel_state([0.0, 0.0, 0.0, 0.0, 0.0, 0.0], (0.0, 0.0), (0.0, 0.0, 1, 1, 0), P)["Fz"]
    static = np.array([p["m"] * p["g"] * p["lr"] / L / 2.0] * 2 + [p["m"] * p["g"] * p["lf"] / L / 2.0] * 2)
    assert float(np.max(np.abs(w0 - static) / static)) < tolerances.TOL_ALG
    w60 = veh.wheel_state([0.0, 0.0, 0.0, 60.0, 0.0, 0.0], (0.0, 0.0), (0.0, 0.0, 1, 1, 0), P)["Fz"]
    dn = 0.5 * p["rho"] * p["ClA"] * 3600.0
    assert abs(float(np.sum(w60)) - p["m"] * p["g"] - dn) / (p["m"] * p["g"] + dn) < tolerances.TOL_ALG

    # --- simulation level: reference controller through acceleration, corners and braking, recorded log
    from ruler_v3 import sim as simmod
    sim = simmod.Simulator(suzuka, p, None, record=True)
    ctrl = ReferenceController("suzuka")
    errs = []
    for _ in range(int(round(10.0 / pc.DT))):                              # SDD V2-P1: the script runs 10 s
        if sim.finished:
            break
        d, F, g = ctrl.act(sim.obs())
        vx_used = pc.vx_before_last_substep(sim, d, F, g)
        sim.step(d, F, g)
        row = sim.log[-1]                       # LOG_COLS order
        Fz_sum = row[16] + row[17] + row[18] + row[19]
        expect = p["m"] * p["g"] + pc.f_down(p, vx_used)
        errs.append(abs(Fz_sum - expect) / expect)
    assert len(errs) == int(round(10.0 / pc.DT))                         # the whole 10 s were logged (the run did not end early)
    assert max(errs) < tolerances.TOL_ALG


# ---------------------------------------------------------------------------------------------- V2-P2
def _states_p2(n, seed, p, ay_max=30.0, vx_lo=0.0):
    rng = np.random.default_rng(seed)
    return [(rng.uniform(vx_lo, 85.0), rng.uniform(-14.0, 10.0), rng.uniform(-ay_max, ay_max)) for _ in range(n)]


def _fz(P, vx, a_x, a_y):
    return veh.wheel_state([0.0, 0.0, 0.0, vx, 0.0, 0.0], (0.0, 0.0), (a_x, a_y, 1, 1, 0), P)


def test_V2_P2_a_formula_matches_oracle(p, P, oP, loops):
    """V2-P2(a): per-wheel Fz of 2000 random states (lifted region included) equals the T.1.3 oracle."""
    loops(1)
    scale_err = 0.0
    lifted = 0
    for vx, a_x, a_y in _states_p2(N_P2, 21, p):
        g = _fz(P, vx, a_x, a_y)["Fz"]
        e = oracle.ref_wheel_state([0.0, 0.0, 0.0, vx, 0.0, 0.0], (0.0, 0.0), (a_x, a_y, 1, 1, 0), oP)
        scale = p["m"] * p["g"] + pc.f_down(p, vx)
        scale_err = max(scale_err, float(np.max(np.abs(g - e["Fz"]))) / scale)
        lifted += int(abs(e["dF_f"]) > e["Fz_f_axle"] / 2.0 or abs(e["dF_r"]) > e["Fz_r_axle"] / 2.0)
    assert lifted > 0                              # the lifted region is really part of the sample
    assert scale_err < tolerances.TOL_ALG


def _free_states(p, seed, n, ay_max=30.0):
    """random (vx, a_x, a_y) without a lifted wheel for the parameters p"""
    out = []
    for vx, a_x, a_y in _states_p2(8 * n, seed, p, ay_max):
        Fzf, Fzr = _expected_axle_loads(p, vx, a_x)
        dFf, dFr = _expected_dF(p, a_y)
        if abs(dFf) <= Fzf / 2.0 and abs(dFr) <= Fzr / 2.0:
            out.append((vx, a_x, a_y))
        if len(out) == n:
            break
    return out


def test_V2_P2_b_roll_moment_identity(p, loops):
    """V2-P2(b): dF_f t_f + dF_r t_r = m a_y h (I2), independent of h_rf, h_rr, rho_f; 6 override sets
    (default, h+0.05, h_rf+0.03, h_rr+0.03, rho_f=0.3, rho_f=0.7) + the [TB] t_f=t_r, h_rf=h_rr=0 anchor.
    Checked on the Fz of the four wheels (not on the reported dF fields) and on the dF fields."""
    sets = [{}, {"h": p["h"] + DH}, {"h_rf": p["h_rf"] + DH_RC}, {"h_rr": p["h_rr"] + DH_RC},
            {"roll_dist_f": RHO_LO_P2}, {"roll_dist_f": RHO_HI_P2}]
    loops(len(sets) + 1)
    for ov in sets:
        pp, PP = pc.make_params(ov)
        sts = _free_states(pp, 31, 300)
        assert len(sts) == 300
        err_fz = 0.0
        err_df = 0.0
        for vx, a_x, a_y in sts:
            ws = _fz(PP, vx, a_x, a_y)
            Fz = ws["Fz"]
            mom = (Fz[1] - Fz[0]) / 2.0 * pp["t_f"] + (Fz[3] - Fz[2]) / 2.0 * pp["t_r"]
            ref = pp["m"] * a_y * pp["h"]
            err_fz = max(err_fz, abs(mom - ref) / (pp["m"] * pp["g"] * pp["h"]))
            mom2 = ws["dF_f"] * pp["t_f"] + ws["dF_r"] * pp["t_r"]
            err_df = max(err_df, abs(mom2 - ref) / (pp["m"] * pp["g"] * pp["h"]))
        assert err_fz < tolerances.TOL_ALG
        assert err_df < tolerances.TOL_ALG
    # [TB] anchor: t_f = t_r = t, h_rf = h_rr = 0, any rho_f:  dF_f + dF_r = W a_y h / t   (W = m)
    t_eq = 1.6
    pp, PP = pc.make_params({"t_f": t_eq, "t_r": t_eq, "h_rf": 0.0, "h_rr": 0.0, "roll_dist_f": 0.4})
    err = 0.0
    for vx, a_x, a_y in _free_states(pp, 32, 200):
        Fz = _fz(PP, vx, a_x, a_y)["Fz"]
        dsum = (Fz[1] - Fz[0]) / 2.0 + (Fz[3] - Fz[2]) / 2.0
        err = max(err, abs(dsum - pp["m"] * a_y * pp["h"] / t_eq) / (pp["m"] * pp["g"] * pp["h"] / t_eq))
    assert err < tolerances.TOL_ALG


def test_V2_P2_c_direction(p, P, loops):
    """V2-P2(c): a_y > 0 -> Fz_FR > Fz_FL and Fz_RR > Fz_RL; a_y < 0 the reverse (strictly, difference > 1 N)."""
    loops(1)
    rng = np.random.default_rng(41)
    worst_pos = np.inf
    worst_neg = np.inf
    for _ in range(500):
        vx = rng.uniform(5.0, 80.0)
        a_x = rng.uniform(-10.0, 8.0)
        a_y = rng.uniform(1.0, 12.0)
        Fz = _fz(P, vx, a_x, a_y)["Fz"]
        worst_pos = min(worst_pos, Fz[1] - Fz[0], Fz[3] - Fz[2])
        Fz = _fz(P, vx, a_x, -a_y)["Fz"]
        worst_neg = min(worst_neg, Fz[0] - Fz[1], Fz[2] - Fz[3])
    assert worst_pos > tolerances.THR_P2C_MINDIFF
    assert worst_neg > tolerances.THR_P2C_MINDIFF


def test_V2_P2_d_scaling(p, P, loops):
    """V2-P2(d): dF linear in a_y (no lifted wheel); t_f -> 1.25 t_f gives dF_f / 1.25 and dF_r unchanged;
    h -> h + 0.05 adds m a_y rho_f 0.05 / t_f to dF_f and m a_y rho_r 0.05 / t_r to dF_r (h_ra does not depend on h)."""
    loops(1)
    p_t, P_t = pc.make_params({"t_f": p["t_f"] * T_SCALE})
    p_h, P_h = pc.make_params({"h": p["h"] + DH})
    e_lin = e_t = e_h = 0.0
    for vx, a_x, a_y in _free_states(p_h, 51, 200, ay_max=12.0):    # free of lifted wheels also with h + 0.05
        # a_y and 2 a_y both without a lifted wheel for every compared parameter set
        a_y = a_y / 2.0

        def dF(PP, ay):
            Fz = _fz(PP, vx, a_x, ay)["Fz"]
            return (Fz[1] - Fz[0]) / 2.0, (Fz[3] - Fz[2]) / 2.0
        f1, r1 = dF(P, a_y)
        f2, r2 = dF(P, 2.0 * a_y)
        ft, rt = dF(P_t, a_y)
        fh, rh = dF(P_h, a_y)
        unit = p["m"] * p["g"]
        e_lin = max(e_lin, abs(f2 - 2.0 * f1) / unit, abs(r2 - 2.0 * r1) / unit)
        e_t = max(e_t, abs(ft - f1 / T_SCALE) / unit, abs(rt - r1) / unit)
        e_h = max(e_h, abs((fh - f1) - p["m"] * a_y * p["roll_dist_f"] * DH / p["t_f"]) / unit,
                  abs((rh - r1) - p["m"] * a_y * (1.0 - p["roll_dist_f"]) * DH / p["t_r"]) / unit)
    assert e_lin < tolerances.TOL_ALG
    assert e_t < tolerances.TOL_ALG
    assert e_h < tolerances.TOL_ALG


def test_V2_P2_e_switch_off(loops):
    """V2-P2(e): lat_transfer=off with t_f = t_r = 0: dF == 0, no exception, no NaN / Inf, loads symmetric."""
    loops(1)
    p0, P0 = pc.make_params({"lat_transfer": "off", "t_f": 0.0, "t_r": 0.0})
    worst = 0.0
    finite = True
    sym = 0.0
    for vx, a_x, a_y in _states_p2(500, 61, p0):
        ws = _fz(P0, vx, a_x, a_y)
        finite = finite and bool(np.all(np.isfinite(ws["Fz"])))
        worst = max(worst, abs(ws["dF_f"]), abs(ws["dF_r"]))
        sym = max(sym, abs(ws["Fz"][0] - ws["Fz"][1]), abs(ws["Fz"][2] - ws["Fz"][3]))
    assert finite
    assert worst == 0
    assert sym == 0
    # also through derivs / rk4_step with the degenerate geometry
    x1, aux1 = veh.rk4_step(np.array([0.0, 0.0, 0.0, 30.0, 0.5, 0.1]), (0.05, 3000.0), (1.0, 2.0, 2, 2, 0), P0, pc.H)
    assert bool(np.all(np.isfinite(x1))) and all(math.isfinite(a) for a in aux1[:2])


def test_V2_P2_f_steady_circle_log(p, P, oP, loops):
    """V2-P2(f): steady circle R = 100 m, v = 30 m/s (PI speed hold, 40 s), last 5 s: per-wheel Fz equals T.1.3 with
    the held (a_x, a_y), to TOL-ALG * m g; and |a_y - vx r| <= TOL-P2.  (Vector level: the Simulator needs a
    track and ends the run at the first invalid step; the Simulator log is covered by the V2-P1 supplement.)"""
    loops(1)
    R, V = 100.0, 30.0
    k = pc.k_T2(p)
    z = oracle.steady_solve(R, V, oP, k, np.array([0.0, (p["lf"] + p["lr"]) / R, 2000.0]))
    assert z["ok"]
    hist = pc.pi_circle_run(p, P, float(z["z"][1]), V, 40.0, k)
    last = hist[-250:]
    assert float(np.ptp(last[:, 5])) < tolerances.THR_STEADY_PTP_VY                         # steady
    radius = float(np.mean(last[:, 4] / last[:, 6]))
    assert abs(radius - R) < tolerances.THR_P2F_RSLACK                                  # the set-up really is the R = 100 m circle
    err_fz = 0.0
    err_ay = 0.0
    for row in last:
        vx, a_x, a_y = row[4], row[7], row[8]
        ws = veh.wheel_state(row[1:7], (row[9], row[10]), (a_x, a_y, k, k, 0), P)
        Fzf, Fzr = _expected_axle_loads(p, vx, a_x)
        dFf, dFr = _expected_dF(p, a_y)
        Fin_f, Fin_r = max(0.0, Fzf / 2.0 - abs(dFf)), max(0.0, Fzr / 2.0 - abs(dFr))
        exp = np.array([Fin_f, Fzf - Fin_f, Fin_r, Fzr - Fin_r]) if a_y >= 0 else \
            np.array([Fzf - Fin_f, Fin_f, Fzr - Fin_r, Fin_r])
        err_fz = max(err_fz, float(np.max(np.abs(ws["Fz"] - exp))) / (p["m"] * p["g"]))
        err_ay = max(err_ay, abs(a_y - vx * row[6]))
    assert err_fz < tolerances.TOL_ALG
    assert err_ay <= tolerances.TOL_P2


# ---------------------------------------------------------------------------------------------- V2-P3
def _mirror(s):
    x, u, aux = s
    xm = np.array([x[0], -x[1], -x[2], x[3], -x[4], -x[5]])
    return xm, (-u[0], u[1]), (aux[0], -aux[1], aux[2], aux[3], aux[4])


def test_V2_P3_left_right_mirror(p, P, loops):
    """V2-P3: 2000 random states s and their mirror M(s): derivatives, wheel forces, loads, differential outputs
    transform as the left-right symmetry demands (FL<->FR, RL<->RR, lateral quantities change sign)."""
    loops(1)
    states = pc.rand_box_states(2000, 71, p)
    err = dict(dx=0.0, dy=0.0, dpsi=0.0, vxd=0.0, vyd=0.0, rd=0.0, ax=0.0, ay=0.0, Fz=0.0, Fx=0.0, Fy=0.0, Mz=0.0,
               drv=0.0, Fyb=0.0, Fxb=0.0)

    def rel(a, b):
        return float(np.max(np.abs(np.asarray(a) - np.asarray(b)) / (1.0 + np.abs(np.asarray(b)))))
    swap = [1, 0, 3, 2]
    for s in states:
        sm = _mirror(s)
        d, ax, ay = veh.derivs(s[0], s[1], s[2], P)
        dm, axm, aym = veh.derivs(sm[0], sm[1], sm[2], P)
        err["dx"] = max(err["dx"], rel(dm[0], d[0]))
        err["dy"] = max(err["dy"], rel(dm[1], -d[1]))
        err["dpsi"] = max(err["dpsi"], rel(dm[2], -d[2]))
        err["vxd"] = max(err["vxd"], rel(dm[3], d[3]))
        err["vyd"] = max(err["vyd"], rel(dm[4], -d[4]))
        err["rd"] = max(err["rd"], rel(dm[5], -d[5]))
        err["ax"] = max(err["ax"], rel(axm, ax))
        err["ay"] = max(err["ay"], rel(aym, -ay))
        w = veh.wheel_state(s[0], s[1], s[2], P)
        wm = veh.wheel_state(sm[0], sm[1], sm[2], P)
        err["Fz"] = max(err["Fz"], rel(wm["Fz"], w["Fz"][swap]))
        err["Fx"] = max(err["Fx"], rel(wm["Fx"], w["Fx"][swap]))
        err["Fy"] = max(err["Fy"], rel(wm["Fy"], -w["Fy"][swap]))
        err["Fxb"] = max(err["Fxb"], rel(wm["Fxb"], w["Fxb"][swap]))
        err["Fyb"] = max(err["Fyb"], rel(wm["Fyb"], -w["Fyb"][swap]))
        err["drv"] = max(err["drv"], rel(wm["Fdrv_pre"], w["Fdrv_pre"][swap]))
        err["Mz"] = max(err["Mz"], rel(wm["Mz"], -w["Mz"]))
    assert all(v < tolerances.TOL_ALG for v in err.values()), err
    # differential alone: swapping the wheels and reversing the speed difference swaps the outputs
    rng = np.random.default_rng(72)
    e_diff = 0.0
    for _ in range(500):
        F_r = rng.uniform(0.0, 14000.0)
        dv = rng.uniform(-2.0, 2.0)
        lRL, lRR = rng.uniform(0.0, 8000.0, 2)
        a = veh.diff_split(F_r, dv, lRL, lRR, P)
        b = veh.diff_split(F_r, -dv, lRR, lRL, P)
        e_diff = max(e_diff, abs(a[0] - b[1]) / (1.0 + F_r), abs(a[1] - b[0]) / (1.0 + F_r))
    assert e_diff < tolerances.TOL_ALG
