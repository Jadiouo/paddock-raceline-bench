"""B_study R-B2/R-B3 tracking controller: time-varying LQR around the R-B1 OCP optimum + gear state machine
(SDD_v2 4.3 protocol) + (R-B3) online grip estimate and plan library.  專精研究，不排名 (specialist study, not ranked).

Launched by the ruler as `python -s -B policy.py --track <t>` (E2) or policy_e0/e1/e3.py.  Loads
studies/B_study/plans/<track>.npz (nominal plan + warm-up plan, rb2_plan.py) and, for E1/E2/E3,
studies/B_study/plans_lib/<track>/K<kf>_<kr>.npz (rb3_lib.py).  Deterministic; no randomness / wall-clock dependence.

Modes (SDD_v2_RB D-6):  E0 = R-B2 (fixed nominal plan, no estimate);  E1 = single-kappa estimate -> 7-plan diagonal library;
E2 = (kf, kr) estimate -> 3x3 library (bilinear blend);  E3 = no estimate, one conservative plan.  E1/E2 estimate during the
unscored first lap (gripest.py); E1/E2/E3 also limit the longitudinal command in that lap to the estimated friction.
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))   # appended (as the reference controller does)

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DT = 0.02


def load_params():
    import yaml
    with open(ROOT / "params_v2" / "gt3.yaml") as f:
        raw = yaml.safe_load(f)
    return raw


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


CFG = dict(
    emax=[1.5, 0.15, 6.0, 1.5, 0.5, 0.1, 4000.0],   # clip of the error state fed to the gain (linearisation validity)
        fx_more=400.0, fx_less=8000.0, vx_decouple=1,
    gain="dt", guard=0.10, guard_on=0, H=12, T_h=0.7, rho_n=3e4, maxit=12,
    warm_novy=0, warm_acc=0.85, warm_pace=1.0, blend_start=0.75, warm_ramp=0.6, warm_kv=1500.0, warm_rho_min=0.3,
    w_up=0.985, w_dn=0.96, hold_s=0.35, dn_hyst=1.0,
    # R-B3
    sel="bilinear", est_min_n=100, kap_clip=(0.8, 1.2), lim_on=1, q_drive=0.9, q_brake=0.9, lim_floor=0.05, prov_kcap=None,
    # R-B4 (all off = R-B3 behaviour)
    grid=None,        # A3: library axes (default GRID2 = 0.9, 1.0, 1.1); B4 uses GRID5
    sel_off=0.0, sel_z=0.0,   # A2: kappa used for plan selection = estimate - sel_off - sel_z * sigma_post
    alt=None,         # A6: alternative LQR gain set (plans_alt/<tag>/)
    k_pace=0,         # A7: lap-0 speed profile scaled by sqrt(estimated grip) (warm-up lap crashes at low grip)
    obsf=None,        # A5: dict(d_fixed=None|int, gains={...}) -> model-based observer with delay compensation
    est_filt=0,       # A5: grip estimator evaluates its model at the observer's filtered, delay-aligned (vx, vy, r)
    obs_adapt=1,      # A5: observer model uses the current grip estimate
    est_align=1,      # A5: with obsf, feed the grip estimator the commands aligned to the estimated delay
)


GRID2 = (0.90, 1.00, 1.10)                                   # E2 library axes (kf, kr)
GRID5 = (0.80, 0.90, 1.00, 1.10, 1.20)                       # R-B4 A3 extended library axes
B4_CFG = dict(blend_start=0.9, alt="Q2", grid=GRID5, obsf=dict(d0=1, nmin=25), est_filt=1, est_kw=dict(nuis=True))      # A0, A6, A3, A5 + A1  (A2 sel_off/sel_z: tried, dropped)
DIAG1 = (0.90, 0.93, 0.97, 1.00, 1.03, 1.07, 1.10)           # E1 library (kf = kr)
CONS_KAPPA = (0.90, 0.90)                                    # E3 friction assumption for the lap-0 limiter


class _D(dict):
    """dict with the `.files` attribute of an NpzFile (so policy code is the same for both)."""
    @property
    def files(self):
        return list(self.keys())


def _w1(a):
    return np.concatenate([a, a[:1]], axis=0)


class Policy:
    def __init__(self, track, plan_path=None, cfg=None, mode="E0"):
        self.cfg = dict(CFG, **(cfg or {}))
        self.mode = mode
        self.p_true = load_params()
        mm = self.cfg.get("mismatch")                      # R-B4: model mismatch on the policy's OWN copy (never on the ruler)
        if mm:
            from studies.B_study import mismatch as MM
            self.p = MM.apply_params(self.p_true, mm)
            self.chan = MM.ObsChannel(mm)
        else:
            self.p = self.p_true
            self.chan = None
        self.alt = self.cfg.get("alt")                     # R-B4: alternative gain set (plans_alt/<tag>/)
        self.plib = HERE / "plans_lib"                     # X, U, AL, wl, wr always from here (plans_alt holds gains only)
        self.alt_root = Path(self.cfg["alt_dir"]) if self.cfg.get("alt_dir") else (HERE / "plans_alt" / self.alt if self.alt else None)
        if self.cfg.get("lib_dir"):                        # R-B4 12.6: plan library built with a mismatched internal model
            self.plib = Path(self.cfg["lib_dir"])
        self.lib_root = (self.alt_root / "lib") if self.alt else self.plib
        z = np.load(plan_path or (HERE / "plans" / f"{track}.npz"))
        if self.alt:                                       # gains only: K / w_K replaced, the rest of the plan unchanged
            z = dict(z)
            za = np.load(self.alt_root / f"{track}.npz")
            z["K"] = za["K"].astype(np.float64)
            if "w_K" in za.files:
                z["w_K"] = za["w_K"].astype(np.float64)
            z = _D(z)
        self.z = z
        self.L = float(z["L"]); self.ds = float(z["ds"]); self.N = len(z["s"])
        self.X = _w1(z["X"]); self.U = _w1(z["U"]); self.K = _w1(z["Kc"] if self.cfg["gain"] == "ct" else z["K"]); self.AL = _w1(z["AL"])
        self.wl = _w1(z["wl"]); self.wr = _w1(z["wr"])
        self.gv = z["gv"]; self.gb = z["gbest"]
        self.emax = np.array(self.cfg["emax"])
        self.t_last_shift = -1e9
        self.has_warm = "w_X" in z.files
        if self.has_warm:
            self.W = (_w1(z["w_X"]), _w1(z["w_U"]), _w1(z["w_K"]), _w1(z["w_AL"]))
        self.plan_nom = (self.X, self.U, _w1(z["K"]), self.AL)
        if self.cfg.get("nom_plan"):          # dev: replace the nominal plan by a slim library file (e.g. another margin)
            q = np.load(self.plib / track / self.cfg["nom_plan"])
            self.plan_nom = (_w1(q["X"]), _w1(q["U"]), _w1(q["K"].astype(np.float64)), _w1(q["AL"]))
            self.wl = _w1(q["wl"]); self.wr = _w1(q["wr"])
        # ---- R-B3: estimator, library, lap-0 limiter
        self.est = None
        self.kap = (1.0, 1.0)            # friction scale (kf, kr) used by the lap-0 limiter and the plan selection
        self.est_info = None
        self.lib = {}
        self.nstep = 0
        self.final_set = False
        self.prov_set = False
        self.ax_last = 0.0; self.ay_last = 0.0
        if mode in ("E1", "E2", "E3", "EL", "EA"):
            from studies.B_study import gripest
            self.G = gripest
            self.est = gripest.GripEst(self.p, **self.cfg.get("est_kw", {}))
            self._load_lib(track, mode)
            if mode == "E3":
                self.kap = CONS_KAPPA
        self._set_target(self.lib["cons"] if mode == "E3" else self.plan_nom)
        self.mpc = None
        if self.cfg["guard_on"]:
            from studies.B_study.mpc import Guard
            c = self.cfg
            Kn = z["K"]  # guard rollouts use the discrete-time design
            Acl = z["A"] - np.einsum("kij,kjl->kil", z["B"], Kn)
            Xn = z["X"]
            nup = z["wl"] - c["guard"] - Xn[:, 0]
            nlo = -(z["wr"] - c["guard"]) - Xn[:, 0]
            vlim = np.array([0.995 * self.p["delta_dot_max"], 0.995 * self.p["Fx_dot_max"]])
            self.mpc = Guard(z["A"], z["B"], Acl, z["P"], nup, nlo, z["U"], z["qs"], z["rs"], self.ds, vlim,
                             H=c["H"], T_h=c["T_h"], rho_n=c["rho_n"], maxit=c["maxit"])
        self.gears = list(self.p["gears"]); self.NG = len(self.gears)
        self.obsf = None
        if self.cfg["obsf"] is not None:
            from studies.B_study import observer as OB, gripest as GE
            of = dict(self.cfg["obsf"])
            Xn = np.asarray(z["X"])                               # (N, 7) nominal plan: n, xi, vx, vy, r, delta, Fx
            c = Xn[:, 2] * np.cos(Xn[:, 1]) - Xn[:, 3] * np.sin(Xn[:, 1])
            xis = (np.roll(Xn[:, 1], -1) - np.roll(Xn[:, 1], 1)) / (2 * self.ds)
            kap_tab = (Xn[:, 4] - xis * c) / np.maximum(c + Xn[:, 4] * Xn[:, 0], 1.0)
            self.obsf = OB.Observer(GE.Model(self.p), kap_tab, self.ds, self.L, **of)
            self._pg, self._ps = None, False
            self._ch = []                                         # raw command history (delta_prev, Fx_prev, gear, shifting) for estimator alignment

    # ------------------------------------------------------------------ plan library (R-B3)
    def _load_lib(self, track, mode):
        d = self.lib_root / track
        def ld(kf, kr):
            q = np.load(self.plib / track / f"K{kf:.3f}_{kr:.3f}.npz")
            K = q["K"]
            if self.alt:
                K = np.load(self.lib_root / track / f"K{kf:.3f}_{kr:.3f}.npz")["K"]
            return (_w1(q["X"]), _w1(q["U"]), _w1(K.astype(np.float64)), _w1(q["AL"]))
        if mode == "E3":
            q = np.load(d / "CONS.npz")
            self.lib["cons"] = (_w1(q["X"]), _w1(q["U"]), _w1(q["K"].astype(np.float64)), _w1(q["AL"]))
        elif mode in ("EL", "EA"):      # EL: estimate, nominal plan; EA: ablation, no estimate (kappa fixed 1), limiter only
            pass
        elif mode == "E2":
            self.grid = tuple(self.cfg["grid"]) if self.cfg.get("grid") else GRID2
            miss = []
            for kf in self.grid:
                for kr in self.grid:
                    try:
                        self.lib[(kf, kr)] = ld(kf, kr)
                    except FileNotFoundError:
                        miss.append((kf, kr))
            assert self.lib, "empty plan library"
            for (kf, kr) in miss:        # a library pair that could not be solved: nearest available pair (logged in self.lib_missing)
                near = min(self.lib, key=lambda q: math.log(q[0] / kf) ** 2 + math.log(q[1] / kr) ** 2)
                self.lib[(kf, kr)] = self.lib[near]
            self.lib_missing = miss
        else:
            for k in DIAG1:
                self.lib[k] = ld(k, k)

    def _select(self):
        """Plan for the current grip estimate (bilinear / linear blend between library neighbours)."""
        kf, kr = self.kap
        if self.cfg["sel_off"] or self.cfg["sel_z"]:        # A2: conservative selection (plan for slightly less grip than estimated)
            sf, sr = self.est.sigma() if hasattr(self.est, "sigma") else (0.0, 0.0)
            kf = kf - self.cfg["sel_off"] - self.cfg["sel_z"] * sf
            kr = kr - self.cfg["sel_off"] - self.cfg["sel_z"] * sr
        if self.mode == "E3":
            return self.lib["cons"]
        if self.mode == "E1":
            k = min(max(kf, DIAG1[0]), DIAG1[-1])
            ks = DIAG1
            j = int(np.clip(np.searchsorted(ks, k) - 1, 0, len(ks) - 2))
            w = (k - ks[j]) / (ks[j + 1] - ks[j])
            if self.cfg["sel"] == "nearest":
                w = float(round(w))
            return self._mix([(self.lib[ks[j]], 1 - w), (self.lib[ks[j + 1]], w)])
        if self.mode == "E2":
            G = self.grid
            def ax_(k):
                k = min(max(k, G[0]), G[-1])
                j = int(np.clip(np.searchsorted(G, k) - 1, 0, len(G) - 2))
                w = (k - G[j]) / (G[j + 1] - G[j])
                if self.cfg["sel"] == "nearest":
                    w = float(round(w))
                return j, w
            jf, wf = ax_(kf); jr, wr = ax_(kr)
            parts = []
            for a_, wa in ((0, 1 - wf), (1, wf)):
                for b_, wb in ((0, 1 - wr), (1, wr)):
                    if wa * wb > 1e-9:
                        parts.append((self.lib[(G[jf + a_], G[jr + b_])], wa * wb))
            return self._mix(parts)
        return self.plan_nom

    @staticmethod
    def _mix(parts):
        if len(parts) == 1:
            return parts[0][0]
        return tuple(sum(w * pl[i] for pl, w in parts) for i in range(4))

    def _set_target(self, plan):
        """Make `plan` the timed-lap plan and (re)build the lap-0 blend + launch speed profile that ends on it."""
        self.X, self.U, self.K, self.AL = plan
        if self.has_warm:
            w = np.clip((np.arange(self.N + 1) * self.ds / self.L - self.cfg["blend_start"]) / (1.0 - self.cfg["blend_start"]), 0.0, 1.0)
            bl = lambda a, b: (1.0 - w).reshape((-1,) + (1,) * (a.ndim - 1)) * a + w.reshape((-1,) + (1,) * (a.ndim - 1)) * b
            self.X0 = bl(self.W[0], self.X); self.U0 = bl(self.W[1], self.U)
            self.K0 = bl(self.W[2], self.K); self.AL0 = bl(self.W[3], self.AL)
            Xv = self.X0[:-1]
        else:
            self.X0, self.U0, self.K0, self.AL0 = self.X, self.U, self.K, self.AL
            Xv = self.X[:-1]
        self._launch_profile(self.z, Xv, self.AL0[:-1])

    def _launch_profile(self, z, Xv, ALv):
        """Lap-0 speed target: forward pass from v0 under the engine envelope (scaled), capped by the plan speed."""
        p, c = self.p, self.cfg
        N = self.N
        vp = Xv[:, 2] * (c["warm_pace"] + (1.0 - c["warm_pace"]) * np.clip(
            (np.arange(N) * self.ds / self.L - c["warm_ramp"]) / (1.0 - c["warm_ramp"]), 0.0, 1.0))
        pk = getattr(self, "pace_k", 1.0)
        if pk < 1.0:       # A7: grip-scaled warm-up pace, returning to the plan speed over the blend zone
            wb = np.clip((np.arange(N) * self.ds / self.L - c["blend_start"]) / (1.0 - c["blend_start"]), 0.0, 1.0)
            vp = vp * (pk + (1.0 - pk) * wb)
        ev, eF = z["ev"], z["eF"]
        vp = vp.copy()
        adec = np.maximum(-0.85 * ALv[:, 0], 2.0)          # plan's own braking capability (m/s^2), floor 2
        for _ in range(2):                                      # backward pass (periodic)
            for k in range(N - 1, -N, -1):
                i = k % N
                j = (i + 1) % N
                vp[i] = min(vp[i], math.sqrt(vp[j] ** 2 + 2.0 * adec[i] * self.ds))
        v = np.empty(N + 1)
        v[0] = min(float(p["v0"]), vp[0])
        for k in range(N):
            drag = 0.5 * p["rho"] * p["CdA"] * v[k] ** 2 + p["F_roll"]
            a = max((float(np.interp(v[k], ev, eF)) - drag) / p["m"], 0.0) * c["warm_acc"]
            vn = math.sqrt(v[k] ** 2 + 2.0 * a * self.ds)
            v[k + 1] = min(vn, vp[(k + 1) % N])
        # brake: backward pass so the target never demands more than the plan's own deceleration
        self.v_launch = v

    # ------------------------------------------------------------------ gear state machine
    def _omega(self, g, v):
        return self.gears[g - 1] * self.p["i_f"] * v / self.p["R_w"]

    def gear(self, obs, ax_ref):
        c, p = self.cfg, self.p
        k, kt, tau = obs["gear"], obs["gear_target"], obs["shift_left_ms"]
        if tau > 0:
            return kt                                   # repeat the target (anything else is rejected)
        v = max(obs["vx"], 0.0)
        if obs["t"] - self.t_last_shift < c["hold_s"]:
            return k
        vp = v + max(ax_ref, 0.0) * 0.12
        want = int(self.gb[min(np.searchsorted(self.gv, vp), len(self.gb) - 1)])
        cmd = k
        if k < self.NG and (want > k or self._omega(k, v) > c["w_up"] * p["omega_max"]):
            cmd = k + 1
        elif k > 1 and want < k:
            wdn = int(self.gb[min(np.searchsorted(self.gv, v + c["dn_hyst"]), len(self.gb) - 1)])
            vchk = v * 1.03 + 0.5
            if wdn < k and self._omega(k - 1, vchk) <= c["w_dn"] * p["omega_max"]:
                cmd = k - 1
        if cmd != k:
            self.t_last_shift = obs["t"]
        return cmd

    # ------------------------------------------------------------------ steering / thrust
    # ------------------------------------------------------------------ R-B3: estimation, plan switching, lap-0 limiter
    def _observe(self, obs):
        c = self.cfg
        lap = obs["lap"]
        if lap == 0:
            self.est.update(obs, self.obsf.aligned if (self.obsf is not None and self.cfg.get('est_filt')) else None)
            self.nstep += 1
            if self.mode in ("E1", "E2", "EL") and self.nstep % 10 == 0 and self.est.n >= c["est_min_n"]:
                self._refresh_kap()
                if c["k_pace"] and self.nstep % 50 == 0 and not self.prov_set:
                    pk = min(1.0, max(0.5, c["k_pace"] * math.sqrt(min(self.kap))))
                    if abs(pk - getattr(self, "pace_k", 1.0)) > 0.01:
                        self.pace_k = pk
                        self._launch_profile(self.z, self.X0[:-1], self.AL0[:-1])
            if not self.prov_set and self.mode in ("E1", "E2", "EL") and obs["s"] / self.L >= c["blend_start"]:
                self.prov_set = True
                kap0 = self.kap
                if c["prov_kcap"] is not None:       # the lap-0 blend ends on a plan no faster than prov_kcap (nominal = 1.0)
                    self.kap = (min(kap0[0], c["prov_kcap"]), min(kap0[1], c["prov_kcap"]))
                self._set_target(self._select())
                self.kap = kap0
        elif not self.final_set:
            self.final_set = True
            if self.mode in ("E1", "E2", "EL"):
                self._refresh_kap()
                self._set_target(self._select())
            info = self.est.info()
            info.update(mode=self.mode, kap_f=self.kap[0], kap_r=self.kap[1])
            self.est_info = info
            sys.stderr.write("EST " + json.dumps(info) + "\n")
            sys.stderr.flush()

    def _refresh_kap(self):
        c = self.cfg
        self._refresh_kap0()
        if self.obsf is not None and c.get("obs_adapt", 1):       # A5: the observer's model follows the grip estimate
            self.obsf.kf, self.obsf.kr = self.kap

    def _refresh_kap0(self):
        c = self.cfg
        lo, hi = c["kap_clip"]
        if self.mode == "E1":
            k = min(max(self.est.e1(), lo), hi)
            self.kap = (k, k)
        else:
            kf, kr = self.est.e2()
            self.kap = (min(max(kf, lo), hi), min(max(kr, lo), hi))

    def _limit(self, obs, F, delta):
        """Lap-0 longitudinal limiter: keep the command inside the estimated friction (accounting for the lateral use)."""
        c, p = self.cfg, self.p
        kf, kr = self.kap
        t = self.est.mod.terms(max(obs["vx"], 1.0), obs["vy"], obs["r"], delta, 0.0, self.est.ax, self.est.ay, obs["gear"], True)
        uf = min(t["yuf"] / max(t["limf"], 1.0), 1.0)
        ur = min(t["yur"] / max(t["limr"], 1.0), 1.0)
        sf = math.sqrt(max(1.0 - uf * uf, c["lim_floor"]))
        sr = math.sqrt(max(1.0 - ur * ur, c["lim_floor"]))
        if F >= 0:
            return min(F, c["q_drive"] * kr * t["limr"] * sr)
        b = p["beta_brake"]
        cap = min(c["q_brake"] * kf * t["limf"] * sf / b, c["q_brake"] * kr * t["limr"] * sr / (1.0 - b))
        return max(F, -cap)

    def act(self, obs):
        p, c = self.p, self.cfg
        if self.chan is not None:
            obs = self.chan(obs)
        eobs = obs
        if self.obsf is not None:
            if self._pg is None:
                self._pg, self._ps = obs["gear"], obs["shift_left_ms"] > 0
            xh, dst = self.obsf.update(obs, (obs["delta_prev"], obs["Fx_prev"]), self._pg, self._ps)
            self._ch.append((obs["delta_prev"], obs["Fx_prev"], self._pg, self._ps, obs["gear"], obs["shift_left_ms"]))
            if len(self._ch) > 8:
                self._ch.pop(0)
            self._pg, self._ps = obs["gear"], obs["shift_left_ms"] > 0
            if self.cfg["est_align"] and dst > 0 and len(self._ch) > dst:
                a = self._ch[-1 - dst]
                eobs = dict(obs, delta_prev=a[0], Fx_prev=a[1], gear=a[4], shift_left_ms=a[5])
            self.dstar = dst
            obs = dict(obs, s=float(xh[0]) % self.L, n=float(xh[1]), dpsi=float(xh[2]), vx=float(xh[3]), vy=float(xh[4]), r=float(xh[5]))
        self.lap_now = obs["lap"]
        if self.est is not None:
            self._observe(eobs)
        s = obs["s"] % self.L
        x = s / self.ds
        i = int(x) % self.N
        f = x - int(x)
        warm = obs["lap"] == 0
        Xt, Ut, Kt = (self.X0, self.U0, self.K0) if warm else (self.X, self.U, self.K)
        ref = Xt[i] + (Xt[i + 1] - Xt[i]) * f
        uref = Ut[i] + (Ut[i + 1] - Ut[i]) * f
        K = Kt[i] + (Kt[i + 1] - Kt[i]) * f
        if warm:
            vt = self.v_launch[i] + (self.v_launch[i + 1] - self.v_launch[i]) * f
            rho = min(max(vt / max(ref[2], 1.0), c["warm_rho_min"]), 1.0)
            ref = ref.copy()
            ref[3] *= rho; ref[4] *= rho
        e = np.array([obs["n"] - ref[0], wrap(obs["dpsi"] - ref[1]), obs["vx"] - ref[2], obs["vy"] - ref[3],
                      obs["r"] - ref[4], obs["delta_prev"] - ref[5], obs["Fx_prev"] - ref[6]])
        e = np.clip(e, -self.emax, self.emax)
        if obs["shift_left_ms"] > 0:
            e[6] = 0.0                                   # drive torque is interrupted: do not chase the thrust error
        if warm:
            e[2] = 0.0; e[6] = 0.0
            if c["warm_novy"]:
                e[3] = 0.0
        if c["vx_decouple"]:
            K = K.copy(); K[0, 2] = 0.0
        if c.get("kscale") is not None:                   # R-B4 dev: scale of the (steering, thrust) feedback rows
            K = K * np.array(c["kscale"]).reshape(2, 1)
        u = uref - K @ e
        if self.mpc is not None:
            self.mpc.set_speed(obs["vx"])
            if self.mpc.violated(e, i):
                u = uref + self.mpc.solve(e, i)
        d = obs["delta_prev"] + DT * u[0]
        F = obs["Fx_prev"] + DT * u[1]
        if ref[6] >= 0:      # feedback may use at most fx_more more friction than the plan, and any amount less
            F = min(max(F, ref[6] - c["fx_less"]), ref[6] + c["fx_more"])
        else:
            F = min(max(F, ref[6] - c["fx_more"]), ref[6] + c["fx_less"])
        if warm:                                         # launch lap: speed loop on the launch profile
            ev_ = obs["vx"] - vt
            drag = 0.5 * p["rho"] * p["CdA"] * obs["vx"] ** 2 + p["F_roll"]
            aff = (self.v_launch[i + 1] ** 2 - self.v_launch[i] ** 2) / (2 * self.ds)
            F = drag + p["m"] * aff - c["warm_kv"] * ev_
            F = min(F, p["Fd_max"])
            if ref[6] < 0:
                F = max(F, ref[6] - c["fx_more"])
        d, F = self.guard(obs, i, f, ref, d, F)
        if warm and self.est is not None and c["lim_on"]:
            F = self._limit(obs, F, d)
        dmax = 0.995 * p["delta_max"]
        rd = 0.995 * p["delta_dot_max"] * DT
        d = min(max(d, -dmax), dmax)
        d = min(max(d, obs["delta_prev"] - rd), obs["delta_prev"] + rd)
        rf = 0.995 * p["Fx_dot_max"] * DT
        F = min(max(F, -0.995 * p["Fb_max"]), 0.995 * p["Fd_max"])
        F = min(max(F, obs["Fx_prev"] - rf), obs["Fx_prev"] + rf)
        axr = float((self.AL0 if warm else self.AL)[i, 0])
        return float(d), float(F), int(self.gear(obs, axr))

    def guard(self, obs, i, f, ref, d, F):
        return d, F


def make_policy(track, mode="E0", cfg=None):
    if mode == "B4":                                   # R-B4 preset = E2 machinery + A0, A1, A2, A3, A5, A6 (each overridable by cfg)
        return Policy(track, cfg=dict(B4_CFG, **(cfg or {})), mode="E2")
    return Policy(track, cfg=cfg, mode=mode)


def main(argv=None, mode="E2", cfg=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    a = ap.parse_args(argv)
    pol = None
    for line in sys.stdin:
        msg = json.loads(line)
        typ = msg.get("type")
        if typ == "init":
            pol = make_policy(msg.get("track") or a.track, mode, cfg)
        elif typ == "obs":
            if pol is None:
                pol = make_policy(a.track, mode, cfg)
            d, F, g = pol.act(msg)
            sys.stdout.write(json.dumps({"delta": d, "Fx": F, "gear": int(g)}) + "\n")
            sys.stdout.flush()
        elif typ == "end":
            break


if __name__ == "__main__":
    main()
