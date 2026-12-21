"""P7: 3D (R6/R7a) version of the R-B2 plan builder: OCP solution of studies.B_study_v3.ocp_v3 -> time-varying LQR gains (periodic Riccati) + reference tables.
Linearises the exact RK4 step map of ocp_v3 (with the road vector [kappa_h, sin mu, cos mu, sin phi, cos phi, kappa_n, Omega_z] at the three stage positions).  專精研究，不排名.
Original docstring follows.

python -m studies.B_study.rb2_plan --track sakhir --npz <ocp.npz> [--nolsd] [--out plans/sakhir.npz]
Linearises the exact RK4 step map of ocp_v2 (M1) about the OCP solution; (a_x, a_y) are eliminated implicitly through
their residual equations (so the load-transfer feedback is in A, B).  CPU, single thread.
"""
import argparse
import json
from studies.B_study.common import *  # noqa: F401,F403
import casadi as ca
from studies.B_study_v3 import ocp_v3 as O
from studies.B_study.ocp_v2 import periodic_interp
import ruler_v3.track as _trk3

NX, NU = 7, 2
Q_SIGMA = [0.0749, 0.018837, 0.89795, 0.45529, 0.13445, 0.020607, 337.64]   # v1 B (read-only reference), starting point
R_SIGMA = [0.40178, 1.4156e5]


def linearise(track, z, lsd, lat=True, mu_scale=1.0, lam=1.0):
    T, p = load(track)
    T3 = _trk3.load_track(track)
    R = O.road_table(T3, lam)
    s, X, U, AL = z["s"], z["X"], z["U"], z["AL"]
    N = X.shape[1]
    ds = float(z["ds"]) if "ds" in z else float(s[1] - s[0])
    L = T.length
    dyn = O.make_dynamics(p, mu_scale, lsd, lat)
    x = ca.SX.sym("x", NX); u = ca.SX.sym("u", NU); al = ca.SX.sym("al", 2)
    k0, km, k1 = ca.SX.sym("k0", O.NROAD), ca.SX.sym("km", O.NROAD), ca.SX.sym("k1", O.NROAD)
    step = O.make_step(dyn, ds)
    xn, _, res, _ = step(x, u, al, k0, km, k1)
    fJ = ca.Function("J", [x, u, al, k0, km, k1],
                     [ca.jacobian(xn, x), ca.jacobian(xn, u), ca.jacobian(xn, al),
                      ca.jacobian(res, x), ca.jacobian(res, u), ca.jacobian(res, al)])
    kap = lambda q: np.array([periodic_interp(q, T3.s, R[i], L) for i in range(O.NROAD)]).ravel()
    A = np.zeros((N, NX, NX)); B = np.zeros((N, NX, NU))
    for k in range(N):
        Jx, Ju, Ja, Rx, Ru, Ra = [np.array(m) for m in fJ(X[:, k], U[:, k], AL[:, k], kap(s[k]), kap(s[k] + 0.5 * ds), kap(s[k] + ds))]
        Ri = np.linalg.inv(Ra)
        A[k] = Jx - Ja @ Ri @ Rx
        B[k] = Ju - Ja @ Ri @ Ru
    return A, B, ds


def linearise_ct(track, z, lsd, lat=True, mu_scale=1.0, lam=1.0):
    """Continuous-time Jacobians of the time-domain error dynamics about the plan ((a_x, a_y) eliminated)."""
    T, p = load(track)
    s, X, U, AL = z["s"], z["X"], z["U"], z["AL"]
    N = X.shape[1]
    L = T.length
    T3 = _trk3.load_track(track)
    R = O.road_table(T3, lam)
    dyn = O.make_dynamics(p, mu_scale, lsd, lat)
    x = ca.SX.sym("x", NX); u = ca.SX.sym("u", NU); al = ca.SX.sym("al", 2); kap = ca.SX.sym("kap", O.NROAD)
    f_s, dt_ds, res, _ = dyn(x, u, al, kap)
    f_t = f_s / dt_ds
    fJ = ca.Function("Jc", [x, u, al, kap],
                     [ca.jacobian(f_t, x), ca.jacobian(f_t, u), ca.jacobian(f_t, al),
                      ca.jacobian(res, x), ca.jacobian(res, u), ca.jacobian(res, al)])
    A = np.zeros((N, NX, NX)); B = np.zeros((N, NX, NU))
    for k in range(N):
        kk = np.array([periodic_interp(np.array([s[k]]), T3.s, R[i], L)[0] for i in range(O.NROAD)])
        Jx, Ju, Ja, Rx, Ru, Ra = [np.array(m) for m in fJ(X[:, k], U[:, k], AL[:, k], kk)]
        Ri = np.linalg.inv(Ra)
        A[k] = Jx - Ja @ Ri @ Rx
        B[k] = Ju - Ja @ Ri @ Ru
    return A, B


def are_gains(Ac, Bc, qs, rs):
    from scipy.linalg import solve_continuous_are
    Q = np.diag(1.0 / np.asarray(qs) ** 2); R = np.diag(1.0 / np.asarray(rs) ** 2)
    N = Ac.shape[0]
    K = np.zeros((N, NU, NX))
    for k in range(N):
        P = solve_continuous_are(Ac[k], Bc[k], Q, R)
        K[k] = np.linalg.solve(R, Bc[k].T @ P)
    return K


def riccati(A, B, qs, rs, laps=8):
    N = A.shape[0]
    Q = np.diag(1.0 / np.asarray(qs) ** 2); R = np.diag(1.0 / np.asarray(rs) ** 2)
    P = Q.copy()
    K = np.zeros((N, NU, NX)); Ps = np.zeros((N, NX, NX))
    for lap in range(laps):
        for k in range(N - 1, -1, -1):
            S = R + B[k].T @ P @ B[k]
            Kk = np.linalg.solve(S, B[k].T @ P @ A[k])
            P = Q + A[k].T @ P @ (A[k] - B[k] @ Kk)
            P = 0.5 * (P + P.T)
            K[k] = Kk; Ps[k] = P
    return K, Ps


def rho_mono(A, B, K):
    M = np.eye(NX)
    for k in range(A.shape[0]):
        M = (A[k] - B[k] @ K[k]) @ M
    return float(np.max(np.abs(np.linalg.eigvals(M))))


def build(track, npz, out, lsd, qs=Q_SIGMA, rs=R_SIGMA, margin=0.2, mu_scale=1.0, warm_npz=None):
    z = dict(np.load(npz))
    A, B, ds = linearise(track, z, lsd, True, mu_scale, 1.0)
    K, Ps = riccati(A, B, qs, rs)
    Ac, Bc = linearise_ct(track, z, lsd, True, mu_scale, 1.0)
    Kc = are_gains(Ac, Bc, qs, rs)
    T, p = load(track)
    s = z["s"]; L = T.length
    hw = 0.5 * p["width"]
    wl = periodic_interp(s, T.s, T.wL, L) - hw
    wr = periodic_interp(s, T.s, T.wR, L) - hw
    env = envelope(p)
    sel = np.arange(0, len(env["v"]), 5)
    extra = {}
    if warm_npz:       # slow (small slip-angle caps) plan for the unscored warm-up lap
        zw = dict(np.load(warm_npz))
        Aw, Bw, _ = linearise(track, zw, False, True, mu_scale, 1.0)
        Kw, _ = riccati(Aw, Bw, qs, rs)
        extra = dict(w_X=zw["X"].T, w_U=zw["U"].T, w_AL=zw["AL"].T, w_K=Kw)
    np.savez(out, **extra, ev=env['v'][sel], eF=env['F_eff'][sel], gv=env["v"][sel], gbest=env["gear"][sel], s=s, ds=ds, L=L, X=z["X"].T, U=z["U"].T, AL=z["AL"].T, K=K, Kc=Kc, A=A, B=B, P=Ps,
             wl=wl, wr=wr, lsd=int(lsd), margin=margin, mu_scale=mu_scale, qs=np.asarray(qs), rs=np.asarray(rs),
             src=str(npz), rho=rho_mono(A, B, K))
    print(track, "nodes", len(s), "ds", ds, "monodromy rho", rho_mono(A, B, K), "T_ocp", float(np.sum(z["dT"])), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--npz", required=True)
    ap.add_argument("--nolsd", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--margin", type=float, default=0.2)
    ap.add_argument("--warm-npz", default=None)
    ap.add_argument("--qs", default=None, help="json list of 7 Q sigmas")
    ap.add_argument("--rs", default=None, help="json list of 2 R sigmas")
    ap.add_argument("--mu-scale", type=float, default=1.0)
    a = ap.parse_args()
    out = a.out or str(ROOT / ".scratch" / "p7" / f"{a.track}_plan3d.npz")
    build(a.track, a.npz, out, lsd=not a.nolsd, margin=a.margin, mu_scale=a.mu_scale, warm_npz=a.warm_npz,
          qs=json.loads(a.qs) if a.qs else Q_SIGMA, rs=json.loads(a.rs) if a.rs else R_SIGMA)
