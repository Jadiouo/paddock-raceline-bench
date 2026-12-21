"""P0 pure-arithmetic parameter checks (SDD_v2 s5.4A).

Usage:  PY scripts/check_params_arith_v2.py [--params params_v2/gt3.yaml] [--write-sources params_v2/SOURCES.md]

Scalar formulas + brentq only.  Does NOT import ruler_v2 and uses no oracle / simulator.
Reads v1 params/gt3.yaml read-only (only for the A-class inheritance check).
Every line: `[PASS|FAIL|INFO] id  description: value  (threshold)`.
Last line `PARAMS-ARITH OK` iff no FAIL, else `PARAMS-ARITH FAIL n=<k>` (exit 1).
--write-sources replaces the body of the section '## P0 算術檢查' of SOURCES.md with this output
(off by default: params_v2/ is not modified unless explicitly asked).
"""
import argparse
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import yaml
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parent.parent
DT = 0.02          # control step (s), SDD 5.1 fixed constants
UP_FRAC = 0.97     # THR-UPFRAC
KMH = 3.6

RES = []


def rec(ok, cid, desc, val, thr, info=False):
    tag = "INFO" if info else ("PASS" if ok else "FAIL")
    RES.append(tag)
    print(f"[{tag}] {cid:<7} {desc}: {val}  ({thr})")


def load(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


def main(P):
    m, g, h, lf, lr = P["m"], P["g"], P["h"], P["lf"], P["lr"]
    L = lf + lr
    gears = np.array(P["gears"], float)
    fl = lambda a: [float(x) for x in a]
    N = len(gears)
    i_f, R_w, eta = P["i_f"], P["R_w"], P["eta"]
    wi, wm = P["omega_idle"], P["omega_max"]
    tab = np.array(P["torque_curve"], float)
    tw, tT = tab[:, 0], tab[:, 1]
    rho_f = P["roll_dist_f"]
    Te = lambda w: np.interp(w, tw, tT)          # piecewise linear, clamps at table ends (T.1.6)
    h_ra = (lr * P["h_rf"] + lf * P["h_rr"]) / L
    h_phi = h - h_ra
    qd = 0.5 * P["rho"]

    def F_eng(v, k):                              # k is 1-based
        gk = gears[k - 1]
        we = max(wi, gk * i_f * max(v, 0.0) / R_w)
        return 0.0 if we > wm else eta * Te(we) * gk * i_f / R_w

    print("== 1. V2-G4 preconditions (T.1.12, default params) ==")
    rec(P["k_mu"] < 0, "G4.1a", "k_mu < 0", P["k_mu"], "< 0")
    rec(P["t_f"] != P["t_r"], "G4.1b", "t_f != t_r", f"{P['t_f']} vs {P['t_r']}", "differ")
    rec(P["t_f"] > 0 and P["t_r"] > 0 or P["lat_transfer"] != "on", "G4.1b2", "t_f,t_r > 0 (lat_transfer on)",
        f"lat_transfer={P['lat_transfer']}", "> 0")
    rec(0.2 < rho_f < 0.8, "G4.1c", "0.2 < rho_f < 0.8", rho_f, "(0.2, 0.8)")
    rec(h_phi > 0, "G4.1d", "h_phi = h - h_ra > 0", f"h_ra={h_ra:.5f} h_phi={h_phi:.5f}", "> 0")
    rec(P["h_rf"] >= 0 and P["h_rr"] >= 0 and P["h_rf"] != P["h_rr"], "G4.1e", "h_rf,h_rr >= 0 and h_rf != h_rr",
        f"{P['h_rf']}, {P['h_rr']}", ">= 0, differ")
    rec(N >= 5, "G4.2a", "N >= 5", N, ">= 5")
    rec(bool(np.all(np.diff(gears) < 0)) and gears[-1] > 0, "G4.2b", "gears strictly decreasing, > 0", fl(gears), "g1>...>gN>0")
    ts = P["t_shift"] * 1000
    rec(abs(ts - round(ts)) < 1e-9 and round(ts) >= 40, "G4.2c", "t_shift*1000 integer and >= 40", f"{ts:.12g}", "int, >= 40")
    rec(wi < wm <= tw[-1], "G4.2d", "omega_idle < omega_max <= table end", f"{wi} < {wm} <= {tw[-1]}", "strict, <=")
    rec(bool(np.all(np.diff(tw) > 0)) and tw[0] <= wi, "G4.2d2", "torque nodes strictly increasing, cover [omega_idle, omega_max]",
        f"[{tw[0]}, {tw[-1]}]", "tab0 <= idle")
    rec(P["F_pre"] > 0 and P["k_pwr"] > 0 and P["v_eps"] > 0, "G4.2e", "F_pre>0, k_pwr>0, v_eps>0",
        f"{P['F_pre']}, {P['k_pwr']}, {P['v_eps']}", "> 0")
    need = P["mu0_f"] * m * g
    rec(P["Fb_max"] >= need, "G4.2f", "Fb_max >= mu0_f*m*g", f"{P['Fb_max']:.1f} vs {need:.1f}", ">=")

    # top-gear power-limited top speed: F_eng(v) = F_drag(v) + F_roll
    v_cut = wm * R_w / (gears[-1] * i_f)
    f = lambda v: F_eng(v, N) - qd * P["CdA"] * v * v - P["F_roll"]
    vs = np.linspace(5.0, v_cut * (1 - 1e-12), 20001)
    fv = np.array([f(v) for v in vs])
    idx = np.where((fv[:-1] > 0) & (fv[1:] <= 0))[0]
    if len(idx):
        v_top = brentq(f, vs[idx[-1]], vs[idx[-1] + 1], xtol=1e-12)
        w_top = gears[-1] * i_f * v_top / R_w
        rec(v_top * KMH >= 200 * 1.05, "G4.3", "top-gear power-limited top speed >= 210 km/h",
            f"{v_top*KMH:.2f} km/h at {w_top*60/(2*np.pi):.0f} rpm", ">= 210.00 km/h")
        rec(v_top < v_cut, "G4.6", "top speed root < fuel-cut speed of top gear",
            f"{v_top*KMH:.2f} < {v_cut*KMH:.2f} km/h", "<")
    else:
        v_top = None
        rec(False, "G4.3", "top-gear power-limited root exists below fuel cut", "no root", "root >= 210 km/h")
        rec(False, "G4.6", "root < fuel-cut speed", "no root", "<")
    d_om = (P["Fd_max"] / m) * DT * gears[0] * i_f / R_w
    lim = (1 - UP_FRAC) * wm
    rec(d_om < lim, "G4.4", "UP_FRAC: max d(omega) per 20 ms step (gear 1) < (1-0.97)*omega_max",
        f"{d_om:.4f} rad/s", f"< {lim:.4f}")
    # axle loads at a_y = +-3 g, a_x in [-14, +10]; downforce at vx=0 (worst) and 80 m/s
    ay_s = np.linspace(-3 * g, 3 * g, 121)
    ax_s = np.linspace(-14, 10, 49)
    worst = 1e18
    for vx in (0.0, 80.0):
        Fd = qd * P["ClA"] * vx * vx
        for ax in ax_s:
            Fzf = m * g * lr / L - m * ax * h / L + P["b_aero"] * Fd
            Fzr = m * g * lf / L + m * ax * h / L + (1 - P["b_aero"]) * Fd
            worst = min(worst, Fzf, Fzr)
    rec(worst > 0, "G4.5a", "min axle load over a_x in [-14,+10], vx in {0,80} (a_y does not change axle load)",
        f"{worst:.1f} N", "> 0")
    rho_r = 1 - rho_f
    dFf = lambda ay: m * ay * (rho_f * h_phi + (lr / L) * P["h_rf"]) / P["t_f"]
    dFr = lambda ay: m * ay * (rho_r * h_phi + (lf / L) * P["h_rr"]) / P["t_r"]
    Fzf0 = m * g * lr / L
    Fzr0 = m * g * lf / L
    ayf = (Fzf0 / 2) / (m * (rho_f * h_phi + (lr / L) * P["h_rf"]) / P["t_f"])
    ayr = (Fzr0 / 2) / (m * (rho_r * h_phi + (lf / L) * P["h_rr"]) / P["t_r"])
    lifted = [abs(dFf(a)) > Fzf0 / 2 or abs(dFr(a)) > Fzr0 / 2 for a in ay_s]
    rec(any(lifted) and not all(lifted), "G4.5b", "inner-wheel lift exists within |a_y|<=3g AND non-lift samples exist",
        f"lift onset front a_y={ayf/g:.3f} g, rear a_y={ayr/g:.3f} g (a_x=0, vx=0)", "onset < 3 g, a_y=0 not lifted")

    print("== 2. Perturbation ranges stay physical (4.6.3) ==")
    rec(0 < rho_f - 0.08 and rho_f + 0.08 < 1, "P2.a", "0 < rho_f +- 0.08 < 1", f"[{rho_f-0.08:.3f}, {rho_f+0.08:.3f}]", "(0, 1)")
    rec(0.2 < rho_f - 0.08 and rho_f + 0.08 < 0.8, "P2.a2", "rho_f +- 0.08 stays in (0.2, 0.8) (5.3 table, O7)", f"[{rho_f-0.08:.3f}, {rho_f+0.08:.3f}]", "(0.2, 0.8)")
    rec(0 <= P["b_aero"] - 0.05 and P["b_aero"] + 0.05 <= 1, "P2.b", "0 <= b_aero +- 0.05 <= 1", f"[{P['b_aero']-0.05:.3f}, {P['b_aero']+0.05:.3f}]", "[0, 1]")

    print("== 3. Gear ratios and drivetrain ==")
    tot = gears * i_f
    rec(bool(np.allclose(tot / gears, i_f)) and 1.0 < gears[0] < 6.0 and 1.5 < i_f < 6.0, "G.1",
        "total ratio = g_k*i_f computed once; gears are gearbox-only (g1<6) and i_f is a final drive (1.5..6)",
        f"g1={gears[0]}, i_f={i_f}, total={[round(float(x),3) for x in tot]}", "no double / missing count (heuristic)")
    vcut = wm * R_w / tot
    rec(bool(np.all(np.diff(vcut) > 0)), "G.2", "fuel-cut speed omega_max*R_w/(g_k*i_f) increasing in k",
        [round(float(x) * KMH, 1) for x in vcut], "increasing (km/h)")
    if v_top is not None:
        rec(250 <= v_top * KMH <= 320, "G.3", "top speed vs v1 SOURCES plausibility (280-290 km/h typical; human check)",
            f"{v_top*KMH:.1f} km/h", "informational", info=True)

    print("== 4. Reference loads and power ==")
    fz0_exact = m * g / 2
    rec(abs(P["Fz0"] - fz0_exact) <= 0.5, "A.4a", "Fz0 = m*g/2 (v1 rounding to integer allowed, |diff| <= 0.5 N)",
        f"Fz0={P['Fz0']} m*g/2={fz0_exact:.4f} diff={P['Fz0']-fz0_exact:+.4f}", "<= 0.5 N")
    w = np.linspace(wi, wm, 400001)
    Pw = eta * Te(w) * w
    ipk = int(np.argmax(Pw))
    ratio = Pw[ipk] / P["P_max"]
    rec(abs(ratio - 1) <= 0.03, "A.4b", "max_w eta*T_e(w)*w / P_max within +-3% (advisory target, 5.2)",
        f"{Pw[ipk]/1e3:.2f} kW at {w[ipk]*60/(2*np.pi):.0f} rpm, ratio={ratio:.4f}", "|ratio-1| <= 0.03")
    Fe1 = F_eng(0.0, 1)
    rec(Fe1 > P["Fd_max"], "A.4c", "gear-1 F_eng at launch (omega_idle) > Fd_max",
        f"{Fe1:.1f} N vs {P['Fd_max']:.1f} N", ">")
    rec(True, "A.4d", "gear-1 F_eng at omega_max (rev limit), for reference", f"{eta*Te(wm)*gears[0]*i_f/R_w:.1f} N", "-", info=True)

    print("== 5. Start state ==")
    k0 = P["gear0"]
    ok_g = isinstance(k0, int) and 1 <= k0 <= N
    rec(ok_g, "S.5a", "gear0 integer in [1, N]", k0, f"[1, {N}]")
    if ok_g:
        we0 = max(wi, gears[k0 - 1] * i_f * P["v0"] / R_w)
        rec(wi <= we0 < wm, "S.5b", "omega_e(v0, gear0) in [omega_idle, omega_max)",
            f"{we0:.2f} rad/s ({we0*60/(2*np.pi):.0f} rpm)", f"[{wi}, {wm})")
        Fe0 = F_eng(P["v0"], k0)
        step = P["Fx_dot_max"] * DT
        rec(Fe0 > 0 and 0 < step <= P["Fd_max"] and P["v0"] >= 5, "S.5c",
            "launch: first control step can raise Fx from 0 by Fx_dot_max*dt (<= Fd_max) and F_eng(v0,gear0) > 0, v0 >= 5",
            f"d(Fx)/step={step:.0f} N, ramp to Fd_max in {int(np.ceil(P['Fd_max']/step))} steps, F_eng={Fe0:.0f} N, v0={P['v0']}", "legal start")

    print("== X. Extra (not listed in 5.4A): A-class inheritance, 5.2 ==")
    v1 = load(ROOT / "params" / "gt3.yaml")
    bad = []
    for k, v in v1.items():
        k2 = k
        if k == "mu0":
            for kk in ("mu0_f", "mu0_r"):
                if P.get(kk) != v:
                    bad.append((kk, P.get(kk), v))
            continue
        if P.get(k2) != v:
            bad.append((k, P.get(k2), v))
    rec(not bad, "X.1", "A/B-class values bit-identical to v1 params/gt3.yaml (mu0 -> mu0_f, mu0_r)",
        "all equal" if not bad else bad, "equal")

    nf = RES.count("FAIL")
    print("PARAMS-ARITH OK" if nf == 0 else f"PARAMS-ARITH FAIL n={nf}")
    return nf


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--params", default=str(ROOT / "params_v2" / "gt3.yaml"))
    ap.add_argument("--write-sources", default=None)
    a = ap.parse_args()
    buf = io.StringIO()
    with redirect_stdout(buf):
        nf = main(load(a.params))
    out = buf.getvalue()
    sys.stdout.write(out)
    if a.write_sources:
        p = Path(a.write_sources)
        txt = p.read_text(encoding="utf-8")
        head = "## P0 算術檢查"
        i = txt.index(head)
        j = txt.find("\n## ", i + 1)
        j = len(txt) if j < 0 else j
        txt = txt[:i] + head + "\n\n```\n" + out + "```\n" + txt[j:]
        p.write_text(txt, encoding="utf-8")
    sys.exit(1 if nf else 0)
