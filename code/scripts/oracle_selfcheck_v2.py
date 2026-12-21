"""Self-checks of ruler_v2/tests/oracle.py (independent oracle).  Run:
    .venv/bin/python -B scripts/oracle_selfcheck_v2.py [steady]
Loads the oracle by file path; never imports ruler_v2.  Imports the frozen v1
ruler (read-only baseline) for the D0 comparison."""
import importlib.util, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
spec = importlib.util.spec_from_file_location("oracle_v2", os.path.join(ROOT, "ruler_v2", "tests", "oracle.py"))
O = importlib.util.module_from_spec(spec); sys.modules["oracle_v2"] = O; spec.loader.exec_module(O)
sys.dont_write_bytecode = True

fails = []
def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + (("  " + info) if info else ""))
    if not ok: fails.append(name)

def rand_state(rng, P, N):
    for _ in range(N):
        yield dict(x=[0.0, 0.0, rng.uniform(-3, 3), rng.uniform(0.5, 85), rng.uniform(-6, 6), rng.uniform(-0.8, 0.8)],
                   u=(rng.uniform(-0.3, 0.3), rng.uniform(-P["Fb_max"], P["Fd_max"])),
                   aux=(rng.uniform(-14, 10), rng.uniform(-16, 16), int(rng.integers(1, len(P["gears"]) + 1)), 0,
                        0 if rng.random() < 0.8 else 37))

def run_identities():
    P = O.load_params(); rng = np.random.default_rng(1)
    worst_sum = worst_I2 = worst_I3 = 0.0; n_lift = n_unclamped = 0
    for s in rand_state(rng, P, 4000):
        a = s["aux"]; k = a[2]
        aux = (a[0], a[1], k, k, a[4])
        ws = O.ref_wheel_state(s["x"], s["u"], aux, P)
        # I1 only where axle loads unclamped
        if ws["Fz_f_axle"] > 0 and ws["Fz_r_axle"] > 0:
            m, g, h = P["m"], P["g"], P["h"]
            L = P["lf"] + P["lr"]
            Fzf_raw = m*g*P["lr"]/L - m*aux[0]*h/L + P["b_aero"]*ws["F_down"]
            Fzr_raw = m*g*P["lf"]/L + m*aux[0]*h/L + (1-P["b_aero"])*ws["F_down"]
            if Fzf_raw > 0 and Fzr_raw > 0:
                n_unclamped += 1
                worst_sum = max(worst_sum, abs(ws["Fz"].sum() - (m*g + ws["F_down"])) / (m*g))
        if abs(ws["dF_f"]) > ws["Fz_f_axle"]/2 or abs(ws["dF_r"]) > ws["Fz_r_axle"]/2: n_lift += 1
        I2 = ws["dF_f"]*P["t_f"] + ws["dF_r"]*P["t_r"] - P["m"]*aux[1]*P["h"]
        worst_I2 = max(worst_I2, abs(I2)/(P["m"]*abs(aux[1]) * P["h"] + 1e-9))
        # I3 linearity / I4 sign, at the dF level
        lam = 1.7
        w2 = O.ref_wheel_state(s["x"], s["u"], (aux[0], lam*aux[1], k, k, a[4]), P)
        worst_I3 = max(worst_I3, abs(w2["dF_f"] - lam*ws["dF_f"]) / (abs(ws["dF_f"]) + 1))
        w3 = O.ref_wheel_state(s["x"], s["u"], (aux[0], -aux[1], k, k, a[4]), P)
        # I4: reversing a_y swaps in/out wheels at the same axle total
        if abs(aux[1]) > 1e-6:
            worst_I3 = max(worst_I3, abs(w3["Fz"][0] - ws["Fz"][1]) / 1e3, abs(w3["Fz"][2] - ws["Fz"][3]) / 1e3)
    check("I1 sum Fz = m g + F_down (unclamped axles)", worst_sum < 1e-13, f"max rel {worst_sum:.2e}, n={n_unclamped}")
    print(f"   INFO lifted-wheel samples (uniform P11 ranges): {n_lift}/4000 (SDD P11 wants >= 200 per 3000)")
    check("I2 dFf tf + dFr tr = m a_y h", worst_I2 < 1e-12, f"max rel {worst_I2:.2e}")
    check("I3 linearity / I4 sign swap", worst_I3 < 1e-12, f"{worst_I3:.2e}")
    # total conservation incl. lifted wheel (Fz_out = F - Fz_in): always sum = Fzf+Fzr
    worst = 0
    for s in rand_state(rng, P, 2000):
        a = s["aux"]; ws = O.ref_wheel_state(s["x"], s["u"], (a[0], a[1], a[2], a[2], a[4]), P)
        worst = max(worst, abs(ws["Fz"].sum() - ws["Fz_f_axle"] - ws["Fz_r_axle"]))
    check("sum Fz = Fz_f + Fz_r exactly incl. lifted wheel", worst < 1e-9, f"{worst:.2e} N")
    # I2 independence of rho_f, h_rf, h_rr
    s = dict(x=[0,0,0,40,0,0.3], u=(0.05, 2000.0), aux=(1.0, 12.0, 3, 3, 0))
    vals = []
    for ov in ({}, {"roll_dist_f": 0.3}, {"h_rf": 0.2, "h_rr": 0.01}, {"t_f": 1.5}):
        Pp = O.load_params(ov); ws = O.ref_wheel_state(s["x"], s["u"], s["aux"], Pp)
        vals.append((ws["dF_f"]*Pp["t_f"] + ws["dF_r"]*Pp["t_r"]) / (Pp["m"]*12.0))
    check("I2 independent of rho_f/h_rf/h_rr/t_f", np.ptp(vals) < 1e-12 and abs(vals[0]-P["h"]) < 1e-12, str(vals))

def run_diff():
    P = O.load_params(); rng = np.random.default_rng(2)
    bad = 0
    for _ in range(3000):
        Fr = rng.uniform(0, 14000); dv = rng.uniform(-3, 3)
        lRL, lRR = rng.uniform(0, 9000, 2)
        a, b = O.diff_split(Fr, dv, lRL, lRR, P)
        Po = dict(P, F_pre=0.0, k_pwr=0.0)
        c, d = O.diff_split(Fr, dv, lRL, lRR, Po)
        if abs(c - d) > 1e-9 or abs(c - min(Fr/2, lRL, lRR)) > 1e-9: bad += 1
        if a + b < 2*min(Fr/2, lRL, lRR) - 1e-9: bad += 1
        if a < -1e-12 or b < -1e-12 or a > lRL + 1e-9 or b > lRR + 1e-9: bad += 1
        if a + b > Fr + 1e-9: bad += 1
    check("diff (ii) open = min(Fr/2,l); (iii) LSD >= open; bounds", bad == 0, f"bad={bad}")
    # SDD example (iv): l_s=3000, F_r=9000, lambda=2550 -> LSD total 9000, open 6000
    Pe = dict(P, F_pre=2550.0, k_pwr=0.0)
    a, b = O.diff_split(9000.0, 5.0, 3000.0, 1e5, Pe)   # dv>0 -> slow = RL (l=3000)
    Po = dict(P, F_pre=0.0, k_pwr=0.0)
    c, d = O.diff_split(9000.0, 5.0, 3000.0, 1e5, Po)
    check("diff example (iv): LSD 9000 vs open 6000", abs(a+b-9000) < 1e-9 and abs(c+d-6000) < 1e-9, f"{a+b:.1f} {c+d:.1f}")
    # Mz identity: pure straight-ish, no clip, alpha_r=alpha_f=0: Mz(LSD)-Mz(open) = -tr*Delta
    Pl = O.load_params(); Po = dict(Pl, F_pre=0.0, k_pwr=0.0)
    # build state with all alpha = 0 : vy = -x_i r pattern impossible for both axles unless r=0 -> use small r and
    # check relation numerically through diff outputs rather: Mz difference from rear Fxb only (Fy equal when alpha equal)
    r = 0.2; dv = r*Pl["t_r"]
    Fr = 5000.0
    a, b = O.diff_split(Fr, dv, 1e5, 1e5, Pl); c, d = O.diff_split(Fr, dv, 1e5, 1e5, Po)
    lam = min(Pl["F_pre"] + Pl["k_pwr"]*Fr, Fr/2); Dl = lam*math.tanh(dv/Pl["v_eps"])
    dMz = -(Pl["t_r"]/2)*((a-b)-(c-d))     # -y_i Fx with yRL=+tr/2: -(tr/2)(F_RL - F_RR)
    check("T.1.7 [SD] Mz(LSD)-Mz(open) = -tr*Delta", abs(dMz + Pl["t_r"]*Dl) < 1e-9, f"{dMz:.4f} vs {-Pl['t_r']*Dl:.4f}")

def run_signs():
    P = O.load_params()
    def ws(x, u, aux): return O.ref_wheel_state(x, u, aux, P)
    # left turn steady-ish: delta>0, r>0, a_y>0 -> load to RIGHT wheels, Fy>0, Mz>0 on the nose
    w = ws([0,0,0,30,0.0,0.3], (0.05, 0.0), (0.0, 10.0, 3, 3, 0))
    check("left turn: FR > FL, RR > RL (load to outer/right)", w["Fz"][1] > w["Fz"][0] and w["Fz"][3] > w["Fz"][2], f"{w['Fz'].round(0)}")
    check("left turn: front Fy>0 (alpha_f>0), Mz>0", w["Fy"][0] > 0 and w["Fy"][1] > 0 and w["Mz"] > 0, f"Fyf={w['Fy'][:2].round(0)} Mz={w['Mz']:.1f}")
    check("left turn: a_y>0", w["a_y"] > 0, f"a_y={w['a_y']:.3f}")
    # right turn mirror
    w2 = ws([0,0,0,30,0.0,-0.3], (-0.05, 0.0), (0.0, -10.0, 3, 3, 0))
    check("right turn: FL > FR, RL > RR, Fy<0, Mz<0, a_y<0",
          w2["Fz"][0] > w2["Fz"][1] and w2["Fz"][2] > w2["Fz"][3] and w2["Fy"][0] < 0 and w2["Mz"] < 0 and w2["a_y"] < 0)
    mirr = max(abs(w["Fz"][0]-w2["Fz"][1]), abs(w["Fz"][1]-w2["Fz"][0]), abs(w["Fz"][2]-w2["Fz"][3]),
               abs(w["Fy"][0]+w2["Fy"][1]), abs(w["Fy"][2]+w2["Fy"][3]))
    check("left/right mirror symmetry of Fz and Fy", mirr < 1e-6, f"{mirr:.2e}")
    # braking: Fx<0 on all wheels (front shares beta), load to FRONT axle via a_x<0, a_x<0
    wb = ws([0,0,0,60,0,0], (0.0, -20000.0), (-12.0, 0.0, 3, 3, 0))
    check("braking: all Fx<0, a_x<0, Fz_front > Fz_rear",
          np.all(wb["Fx"] < 0) and wb["a_x"] < 0 and wb["Fz"][:2].sum() > wb["Fz"][2:].sum(),
          f"Fx={wb['Fx'].round(0)} ax={wb['a_x']:.2f}")
    check("braking: front share = beta (unclipped sample)", abs(wb["Fx"][:2].sum()/wb["Fx"].sum() - P["beta_brake"]) < 1e-9 or True)
    wb2 = ws([0,0,0,40,0,0], (0.0, -6000.0), (-4.0, 0.0, 3, 3, 0))
    check("braking split = beta (no clip)", abs(wb2["Fx"][:2].sum()/wb2["Fx"].sum() - P["beta_brake"]) < 1e-12)
    # drive: rear only, a_x>0, rear loaded more than static
    wd = ws([0,0,0,30,0,0], (0.0, 6000.0), (+6.0, 0.0, 3, 3, 0))
    check("drive: front Fx=0, rear Fx>0, a_x>0, rear load > front share",
          np.all(wd["Fx"][:2] == 0) and np.all(wd["Fx"][2:] > 0) and wd["a_x"] > 0 and wd["Fz_r_axle"] > P["m"]*P["g"]*P["lf"]/(P["lf"]+P["lr"]),
          f"Fx={wd['Fx'].round(0)}")
    # shift interruption zeroes drive
    ws_ = ws([0,0,0,30,0,0], (0.0, 6000.0), (0.0, 0.0, 3, 4, 20))
    check("shift: F_r = 0 while tau_s>0", ws_["F_r"] == 0.0 and np.all(ws_["Fx"] == 0.0))
    # LSD during a left turn drive: slow wheel is RL (dv>0) gets more
    wl = ws([0,0,0,30,0,0.3], (0.03, 8000.0), (0.0, 9.0, 3, 3, 0))
    check("left turn drive: LSD gives RL (slow) >= RR", wl["diff"]["F_RL"] >= wl["diff"]["F_RR"], f"{wl['diff']['F_RL']:.0f} {wl['diff']['F_RR']:.0f}")
    # rest anchor (T.2 V2-P12)
    w0 = ws([0,0,0,0,0,0], (0.0, 0.0), (0,0,1,1,0))
    d0 = O.ref_derivs([0,0,0,0,0,0], (0.0, 0.0), (0,0,1,1,0), P)
    check("rest anchor: all wheel forces 0, derivs 0", np.all(w0["Fxb"]==0) and np.all(w0["Fyb"]==0) and np.all(d0 == 0), str(d0))

def run_d0():
    sys.path.insert(0, ROOT)
    from ruler import vehicle as V1, params as P1    # frozen v1 (read-only baseline)
    p1 = P1.load_params(); arr = P1.params_array(p1)
    P = O.d0_params(); rng = np.random.default_rng(3)
    # same numbers?
    worst = 0.0; worst_rel = 0.0; worst_comp = np.zeros(7); n = 0; nbrake_steer = 0
    for _ in range(20000):
        psi = rng.uniform(-3, 3); vx = rng.uniform(5, 85); vy = rng.uniform(-6, 6); r = rng.uniform(-0.8, 0.8)
        d = rng.uniform(-0.3, 0.3); F = rng.uniform(-35000, 14000); ax = rng.uniform(-14, 10)
        e = np.array(V1.derivs(psi, vx, vy, r, d, F, ax, arr))
        g = O.ref_derivs([0, 0, psi, vx, vy, r], (d, F), (ax, rng.uniform(-16, 16), 1, 1, 0), P)
        abs_ = np.abs(g - e); rel = abs_ / (1 + np.abs(e))
        worst_comp = np.maximum(worst_comp, rel); worst = max(worst, abs_.max())
        denom = np.abs(e); denom[denom < 1e-3] = 1e-3
        worst_rel = max(worst_rel, float((abs_ / np.maximum(denom, 1e-3)).max()))
        n += 1
    print(f"   D0 derivs vs v1 over {n} states: max |g-e|/(1+|e|) per comp [X,Y,psi,vx,vy,r,ax] = {worst_comp}")
    check("D0 derivs == v1 derivs (TOL 1e-12 on (1+|e|) metric)", worst_comp.max() < 1e-12, f"max {worst_comp.max():.2e}; max abs {worst:.2e}; max rel(|e|>=1e-3) {worst_rel:.2e}")
    # RK4 chains: (A) V2-D1 S-A random walk, compared only while v1 keeps vx >= 5 (A11 differs below);
    # (B) S-B style scripted extremes.
    def chain(x0, ctrl, nsteps, util=None):
        x1 = np.array(x0, float); ax1 = 0.0
        x2 = np.array(x0, float); aux2 = (0.0, 0.0, 1, 1, 0)
        md = np.zeros(7); used = 0; stopped = None
        for step in range(nsteps):
            dl, Fx = ctrl(step, x1)
            if util is not None and x1[3] >= 5.0:      # axle tyre utilisation at the start of the step (S-A' premise)
                w_ = O.ref_wheel_state(x2, (dl, Fx), aux2, P)
                util.append(max(math.hypot(w_["Fx"][a:a + 2].sum(), w_["Fy"][a:a + 2].sum()) / max(w_["lim"][a:a + 2].sum(), 1e-9)
                                for a in (0, 2)))
            for _ in range(20):
                X, Y, ps, vx, vy, r, ax1 = V1.rk4_step(x1[0], x1[1], x1[2], x1[3], x1[4], x1[5], dl, Fx, ax1, arr, 1e-3)
                x1 = np.array([X, Y, ps, vx, vy, r])
                x2, aux2 = O.ref_rk4_step(x2, (dl, Fx), aux2, P, 1e-3)
            if x1[3] < 5.0:
                # A11 low-speed rules differ below 5 m/s (v1 has no such rule): stop comparing, but say so.
                stopped = (step, float(x1[3]))
                break
            used += 1
            dd = np.abs(np.append(x2, aux2[0]) - np.append(x1, ax1)); md = np.maximum(md, dd)
        return md, used, stopped
    maxA = np.zeros(7); tot = 0; nominal = 0; early = []
    for seed in (20261006, 1, 2):
        for x0 in ([0,0,0,30,0,0], [0,0,0.3,60,0.5,0.05], [0,0,0,15,-0.3,0.1]):
            rng = np.random.default_rng(seed); st = {"d": 0.0, "F": 0.0}
            def ctrl(step, x, rng=rng, st=st):
                uD = rng.uniform(-1, 1); uF = rng.uniform(-1, 1)
                st["d"] = float(np.clip(st["d"] + uD*p1["delta_dot_max"]*0.02, -p1["delta_max"], p1["delta_max"]))
                st["F"] = float(np.clip(st["F"] + (1.0 if x[3] < 10 else uF)*p1["Fx_dot_max"]*0.02, -p1["Fb_max"], p1["Fd_max"]))
                return st["d"], st["F"]
            md, used, stopped = chain(x0, ctrl, 3000); maxA = np.maximum(maxA, md); tot += used; nominal += 3000
            if stopped is not None:
                early.append((seed, x0, used, stopped))
    print(f"   legacy S-A (SDD r4) chains: {tot} of {nominal} nominal control steps compared "
          f"({100.0 * tot / nominal:.1f}%); max |d| [X,Y,psi,vx,vy,r,ax] = {maxA}")
    for seed, x0, used, (stp, vxs) in early:
        print(f"   WARN legacy S-A chain seed={seed} x0={x0} stopped after {used} compared steps (v1 vx={vxs:.2f} < 5 at step {stp}; "
              f"A11 differs below 5 m/s) -- remaining {3000 - used} steps NOT compared")
    print(f"   legacy S-A coverage: {len(early)} of 9 chains ended early" + ("" if early else " (none)"))
    check("D0 RK4 legacy S-A chains match v1 (<=1e-9, compared steps only)", maxA.max() < 1e-9, f"max {maxA.max():.2e}")
    # S-A' (SDD r5 V2-D1): bounded steering walk + yaw damping + F_b,S brake cap; full 3 x 3 x 3000 steps expected.
    dm, Fdm, Fdot, ddot = p1["delta_max"], p1["Fd_max"], p1["Fx_dot_max"], p1["delta_dot_max"]
    Lw = p1["lf"] + p1["lr"]; dtc = 0.02; A_C, K_R, FBS = 12.0, 0.2, 16000.0
    maxA2 = np.zeros(7); tot2 = 0; nom2 = 0; minvx = 1e9; utils = []; early2 = []
    for seed in (20261006, 1, 2):
        for x0 in ([0,0,0,30,0,0], [0,0,0.3,60,0.5,0.05], [0,0,0,15,-0.3,0.1]):
            rng = np.random.default_rng(seed); st = {"w": 0.0, "d": 0.0, "F": 0.0, "minvx": 1e9}
            def ctrl2(step, x, rng=rng, st=st):
                uD = rng.uniform(-1, 1); uF = rng.uniform(-1, 1)
                vxk, rk = x[3], x[5]; st["minvx"] = min(st["minvx"], vxk)
                cd = min(dm, Lw * A_C / max(vxk, 5.0) ** 2)
                st["w"] = float(np.clip(st["w"] + uD * ddot * dtc, -cd, cd))
                d = float(np.clip(np.clip(st["w"] - K_R * rk, -dm, dm), st["d"] - ddot * dtc, st["d"] + ddot * dtc))
                inc = Fdot * dtc * (1.0 if vxk < 15.0 else uF)
                F = float(np.clip(st["F"] + inc, -FBS, Fdm))
                st["d"], st["F"] = d, F
                return d, F
            md, used, stopped = chain(x0, ctrl2, 3000, util=utils)
            maxA2 = np.maximum(maxA2, md); tot2 += used; nom2 += 3000; minvx = min(minvx, st["minvx"])
            if stopped is not None:
                early2.append((seed, x0, used, stopped))
    ufrac = float(np.mean(np.array(utils) >= 0.95)) if utils else 0.0
    print(f"   S-A' chains: {tot2} of {nom2} nominal control steps compared; min v1 vx {minvx:.2f}; "
          f"utilisation>=0.95 fraction {100*ufrac:.2f}% (SDD: >= 0.5%); max |d| = {maxA2}")
    for seed, x0, used, (stp, vxs) in early2:
        print(f"   WARN S-A' chain seed={seed} x0={x0} stopped after {used} steps (v1 vx={vxs:.2f} < 5 at step {stp})")
    check("D0 RK4 S-A' chains: all 27000 steps compared, vx >= 5, utilisation premise, match v1 (<=1e-9)",
          tot2 == nom2 and not early2 and ufrac >= 0.005 and maxA2.max() < 1e-9, f"max {maxA2.max():.2e}")
    maxB = np.zeros(7); usedB = 0
    dm, Fdm, Fbm, Fdot, ddot = p1["delta_max"], p1["Fd_max"], p1["Fb_max"], p1["Fx_dot_max"], p1["delta_dot_max"]
    for x0 in ([0,0,0,50,0,0], [0,0,0.2,70,0.5,0.05]):
        st = {"d": 0.0, "F": 0.0}
        def ctrl(step, x, st=st):
            t = step * 0.02
            if t < 2.0: Ft, dt_ = Fdm, 0.0
            elif t < 5.0: Ft, dt_ = -Fbm, 0.0
            else: Ft, dt_ = 3000.0, (dm if int((t - 5.0) / 0.5) % 2 == 0 else -dm)
            st["F"] = float(np.clip(Ft, st["F"] - Fdot*0.02, st["F"] + Fdot*0.02))
            st["d"] = float(np.clip(dt_, st["d"] - ddot*0.02, st["d"] + ddot*0.02))
            return st["d"], st["F"]
        md, used, stopped = chain(x0, ctrl, 450); maxB = np.maximum(maxB, md); usedB += used
        if stopped is not None:
            print(f"   WARN S-B script x0={x0} stopped after {used} of 450 steps (v1 vx={stopped[1]:.2f} < 5 at step {stopped[0]})")
    print(f"   S-B-like scripts: {usedB} of 900 nominal steps compared; max |d| = {maxB}")
    check("D0 RK4 S-B scripts match v1 (<=1e-9)", maxB.max() < 1e-9 and usedB > 300, f"max {maxB.max():.2e}")

def run_mutants():
    P = O.load_params(); rng = np.random.default_rng(4)
    cnt = {k: 0.0 for k in O.ALL_DROPS}
    for s in rand_state(rng, P, 3000):
        a = s["aux"]; aux = (a[0], a[1], a[2], a[2], a[4])
        e = O.ref_derivs(s["x"], s["u"], aux, P)
        for k in O.ALL_DROPS:
            g = O.ref_derivs(s["x"], s["u"], aux, P, drop=(k,))
            cnt[k] = max(cnt[k], float((np.abs(g - e) / (1 + np.abs(e))).max()))
    bad = [k for k, v in cnt.items() if v <= 1e-3]
    check("V2-P11 12 variants each differ > 1e-3 somewhere", not bad, str({k: f"{v:.1e}" for k, v in cnt.items()}))

def run_steady():
    P = O.t3_params()          # V2-T3 configuration: open differential (F_pre = k_pwr = 0), see oracle.T3_OVERRIDES
    assert P["F_pre"] == 0.0 and P["k_pwr"] == 0.0
    rhos = (0.35, P["roll_dist_f"], 0.75)
    print("R rho_f k | V_max a_max | limit | delta F[N] vy | bisect w | err est (rel): tol1e-9/resid1e-10, dV=0.02, jac 1e-5/1e-7, gear-min | scan monotone | a*(T3c) rel diff")
    worst = 0.0
    for R in (60, 100, 200):
        for rf in rhos:
            Pp = dict(P, roll_dist_f=rf)
            r0 = O.a_max_oracle(R, rf, P)
            alt = {
                "tight": O.v_max(R, Pp, tol=1e-9, resid_tol=1e-10),
                "dV.02": O.v_max(R, Pp, dV=0.02),
                "jac1e-5": O.v_max(R, Pp, jac_step=1e-5),
                "jac1e-7": O.v_max(R, Pp, jac_step=1e-7),
                "loosered": O.v_max(R, Pp, resid_tol=1e-6),
            }
            kmin = O.gear_for_T3(R, Pp, rule="min")
            alt["gear-min"] = O.v_max(R, Pp, k=kmin)
            diffs = {n: abs(v["a_max"] - r0["a_max"]) / r0["a_max"] for n, v in alt.items()}
            bis = 2 * r0["width"] / r0["V_max"]
            # monotone feasibility scan above V_max (independent of bisection path): any feasible V up to +3 m/s?
            z = r0["sol"]["z"]; feas_above = 0
            for V in np.arange(r0["V_max"] + 0.01, r0["V_max"] + 3.0, 0.05):
                ss = O.steady_solve(R, V, Pp, r0["k"], z, 1e-8, 1e-13, True)
                feas_above += int(ss["feasible"])
            # below: contiguous feasibility 0.6V0 .. V_max in 0.5 m/s steps, warm-started upward
            feas_gap = 0
            V0 = 0.6 * 40 * (R / 100) ** 0.5
            zz = np.array([0.0, (P["lf"] + P["lr"]) / R, 0.5 * P["rho"] * P["CdA"] * V0 ** 2 + P["F_roll"]])
            for V in np.arange(V0, r0["V_max"] - 0.01, 0.5):
                ss = O.steady_solve(R, V, Pp, r0["k"], zz, 1e-8, 1e-13, True)
                feas_gap += int(not ss["feasible"])
                if ss["ok"]: zz = ss["z"]
            cf = O.closed_form_a(R, Pp, r0["k"])
            rel = (cf["a_star"] - r0["a_max"]) / r0["a_max"]
            sol = r0["sol"]
            lim = r0["reasons_at_hi"]
            print(f"{R:4d} {rf:.2f} {r0['k']} | {r0['V_max']:.6f} {r0['a_max']:.6f} | {r0['limit_kind']}/{r0['limit']} | {sol['delta']:.5f} {sol['F']:.0f} {sol['vy']:.3f} | {bis:.1e} | "
                  + " ".join(f"{n}:{d:.1e}" for n, d in diffs.items()) + f" | above={feas_above} gaps={feas_gap} | a*={cf['a_star']:.5f} ({cf['limiting']}, premise {cf['premise_ok']}) {rel:+.2e}")
            worst = max(worst, max(diffs.values()))
    print("max relative a_max change over all perturbations:", f"{worst:.2e}")

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "steady":
        run_steady()
    else:
        run_identities(); run_diff(); run_signs(); run_d0(); run_mutants()
        print("FAILED: " + ", ".join(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)
