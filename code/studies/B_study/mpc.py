"""Boundary-guard linear MPC around the OCP plan (R-B2).  專精研究，不排名.

Error model e+ = A_k e + B_k v (node k -> k+1, the same linearisation as the LQR in rb2_plan.py), cost
sum e'Qe + v'Rv + e_H' P e_H (P = periodic Riccati cost-to-go: with no active constraint the result is the LQR).
Soft quadratic-penalty constraints on the predicted lateral position  n_lo <= n <= n_up  (track edge less a guard
distance) and a box on the rate inputs.  Projected semismooth Newton, fixed iteration cap, deterministic.
The QP is only built if the closed-loop LQR rollout over the horizon violates the lateral bound (cheap path).
"""
import numpy as np

NX, NU = 7, 2
USC = np.array([0.5, 1.0e5])


class Guard:
    def __init__(self, A, B, Acl, P, nup, nlo, Uref, qs, rs, ds, vlim, H=12, T_h=0.7, H_min=4, rho_n=3e4, maxit=12):
        self.A, self.B, self.Acl, self.P = A, B, Acl, P
        self.nup, self.nlo, self.U = nup, nlo, Uref
        self.N = A.shape[0]
        self.Q = np.diag(1.0 / np.asarray(qs) ** 2)
        self.R = np.diag(1.0 / np.asarray(rs) ** 2)
        self.ds, self.Hmax, self.T_h, self.H_min = ds, int(H), T_h, H_min
        self.rho_n, self.maxit, self.vlim = rho_n, maxit, vlim
        self.H = self.Hmax
        self.nqp = 0

    def set_speed(self, vx):
        self.H = int(min(self.Hmax, max(self.H_min, round(self.T_h * vx / self.ds))))

    def violated(self, e0, i):
        H, N = self.H, self.N
        e = e0
        for j in range(H):
            e = self.Acl[(i + j) % N] @ e
            k = (i + j + 1) % N
            if e[0] > self.nup[k] or e[0] < self.nlo[k]:
                return True
        return False

    def solve(self, e0, i):
        H, N = self.H, self.N
        nu = NU * H
        Phi = np.empty((NX * H, NX))
        Gam = np.zeros((NX * H, nu))
        Pj = np.eye(NX)
        for j in range(H):
            k = (i + j) % N
            r0, r1 = NX * j, NX * (j + 1)
            Pj = self.A[k] @ Pj
            Phi[r0:r1] = Pj
            if j > 0:
                Gam[r0:r1, :NU * j] = self.A[k] @ Gam[NX * (j - 1):r0, :NU * j]
            Gam[r0:r1, NU * j:NU * (j + 1)] = self.B[k]
        sc = np.tile(USC, H)
        Gs = Gam * sc[None, :]
        Qb = np.zeros((NX * H, NX * H))
        for j in range(H - 1):
            Qb[NX * j:NX * (j + 1), NX * j:NX * (j + 1)] = self.Q
        Qb[NX * (H - 1):, NX * (H - 1):] = self.P[(i + H) % N]
        Rs = np.diag(sc) @ np.kron(np.eye(H), self.R) @ np.diag(sc)
        PhE = Phi @ e0
        Hh = Gs.T @ Qb @ Gs + Rs
        gq = Gs.T @ (Qb @ PhE)
        idx = (i + 1 + np.arange(H)) % N
        Mn = np.zeros((H, nu)); off = np.empty(H)
        for j in range(H):
            Mn[j] = Gs[NX * j, :]
            off[j] = PhE[NX * j]
        G = np.vstack([Mn, -Mn])
        h = np.concatenate([self.nup[idx] - off, -self.nlo[idx] + off])
        uref = self.U[(i + np.arange(H)) % N]
        lo = np.minimum(((-self.vlim[None, :] - uref) / USC[None, :]).ravel(), 0.0)
        hi = np.maximum(((self.vlim[None, :] - uref) / USC[None, :]).ravel(), 0.0)
        rho = self.rho_n

        def fobj(w):
            vi = np.maximum(G @ w - h, 0.0)
            return 0.5 * w @ Hh @ w + gq @ w + rho * vi @ vi

        w = np.zeros(nu)
        for it in range(self.maxit):
            vi = G @ w - h
            act = vi > 0.0
            Ga = G[act]
            grad = Hh @ w + gq + 2.0 * rho * (Ga.T @ vi[act])
            Hs = Hh + 2.0 * rho * (Ga.T @ Ga)
            atb = ((w <= lo + 1e-12) & (grad > 0)) | ((w >= hi - 1e-12) & (grad < 0))
            fr = ~atb
            dw = np.zeros(nu)
            if fr.any():
                try:
                    dw[fr] = -np.linalg.solve(Hs[np.ix_(fr, fr)], grad[fr])
                except np.linalg.LinAlgError:
                    break
            if np.max(np.abs(dw)) < 1e-7:
                break
            a = 1.0
            fc = fobj(w)
            ok = False
            for _ in range(8):
                wn = np.clip(w + a * dw, lo, hi)
                if fobj(wn) <= fc - 1e-12 * abs(fc):
                    ok = True
                    break
                a *= 0.5
            if not ok:
                break
            w = wn
        self.nqp += 1
        return w[:NU] * USC
