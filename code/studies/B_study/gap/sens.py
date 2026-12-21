"""R-B gap study: parameter / constraint sensitivity of the B OCP, memory-only overrides.

Nothing in params_v2/ is touched: `ocp_v2.load` is monkey-patched to return a modified COPY of the parameter dict.
Baseline = the R-B2 tracking plan W3 (margin 0.3 m, slip-angle caps 0.10/0.09, q_max 0.95, reg_w 1e-2, LSD on),
re-solved warm from W3_lsd1.0.npz; every case is warm-started from the baseline solution (with a homotopy in the
perturbation size if the direct step fails).  CPU only, one thread.

usage: python -B -m studies.B_study.gap.sens --track monza [--cases a,b,c]
"""
import argparse
import copy
import json
import time
from ..common import *  # noqa: F401,F403
from .. import ocp_v2

OUT = ROOT / "results_v2" / "studies" / "B_study" / "gap" / "sens"
R2 = ROOT / "results_v2" / "studies" / "B_study" / "r_b2" / "ocp"

BASE_KW = dict(model="M1", ds_target=3.0, margin=0.3, mu_scale=1.0, q_max=0.95, alpha_max=0.10, alpha_max_r=0.09,
               reg_w=1e-2, mu_init=1e-6, mu_strategy="monotone", lsd=1.0, lat=1.0, verbose=0, max_iter=300)


def S(key, f):          # scale a scalar parameter
    return ("scale", key, f)


# case -> list of knobs (each knob moves linearly from base to target with homotopy parameter lam in (0,1])
CASES = {
    "base": [],
    "mu_p5": [S("mu0_f", 1.05), S("mu0_r", 1.05)],
    "mu_m5": [S("mu0_f", 0.95), S("mu0_r", 0.95)],
    "mu_p10": [S("mu0_f", 1.10), S("mu0_r", 1.10)],
    "cla_p10": [S("ClA", 1.10)],
    "cla_m10": [S("ClA", 0.90)],
    "cla_p25": [S("ClA", 1.25)],
    "cda_m10": [S("CdA", 0.90)],
    "cda_p10": [S("CdA", 1.10)],
    "trq_p5": [("torque", 1.05)],
    "trq_m5": [("torque", 0.95)],
    "trq_p10": [("torque", 1.10)],
    "rpm8500": [("set", "omega_max", 890.12)],
    "m_m5": [S("m", 0.95), S("Iz", 0.95)],
    "m_p5": [S("m", 1.05), S("Iz", 1.05)],
    "fb_m20": [S("Fb_max", 0.80)],
    "fd_p20": [S("Fd_max", 1.20)],
    "eta_95": [("set", "eta", 0.95)],
    "kmu_010": [("set", "k_mu", -0.10)],
    "h_m10": [S("h", 0.90)],
    "if_m3": [S("i_f", 0.97)],
    "wide_p05": [("kw", "margin", -0.2)],
    "wide_p10": [("kw", "margin", -0.7)],
    "margin_02": [("kw", "margin", 0.2)],
    "margin_00": [("kw", "margin", 0.0)],
    "alpha_12_11": [("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11)],
    "q_099": [("kw", "q_max", 0.99)],
    "rb1_cons": [("kw", "margin", 0.2), ("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11), ("kw", "q_max", 0.99)],
    "nolsd": [("kw", "lsd", 0.0)],
    "tshift0": [("set", "t_shift", 0.040)],
    "froll_m50": [S("F_roll", 0.5)],
    # large moves, only to check linear extrapolation of the "needed change to close the gap"
    "mu_p20": [S("mu0_f", 1.20), S("mu0_r", 1.20)],
    "mu_p30": [S("mu0_f", 1.30), S("mu0_r", 1.30)],
    "trq_p20": [("torque", 1.20)],
    "cla_p50": [S("ClA", 1.50)],
    "cla_p60": [S("ClA", 1.60)],
    "m_m6": [S("m", 0.94), S("Iz", 0.94)],
    # combos without the (hypothetical) track-widening term: margin 0.2 m = R-B1 limit, slip caps .12/.11, q .99
    "combo_big_nowidth": [S("mu0_f", 1.10), S("mu0_r", 1.10), S("ClA", 1.20), S("CdA", 0.90), ("torque", 1.05), S("m", 0.97), S("Iz", 0.97),
                  ("kw", "margin", 0.2), ("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11), ("kw", "q_max", 0.99)],
    "combo_mid_nowidth": [S("mu0_f", 1.05), S("mu0_r", 1.05), S("ClA", 1.10), ("torque", 1.03), S("m", 0.98), S("Iz", 0.98),
                  ("kw", "margin", 0.2), ("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11), ("kw", "q_max", 0.99)],
    # combinations (all moves together): "mid" = modest, still inside the plausible real range;
    # "big" = upper end of the plausible range.  Both also drop the tracking conservatism (RB1 limits).
    "combo_mid": [S("mu0_f", 1.05), S("mu0_r", 1.05), S("ClA", 1.10), ("torque", 1.03), S("m", 0.98), S("Iz", 0.98),
                  ("kw", "margin", -0.2), ("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11), ("kw", "q_max", 0.99)],
    "combo_big": [S("mu0_f", 1.10), S("mu0_r", 1.10), S("ClA", 1.20), S("CdA", 0.90), ("torque", 1.05), S("m", 0.97), S("Iz", 0.97),
                  ("kw", "margin", -0.7), ("kw", "alpha_max", 0.12), ("kw", "alpha_max_r", 0.11), ("kw", "q_max", 0.99)],
}
ORDER = ["base", "mu_p5", "cla_p10", "cda_m10", "trq_p5", "rpm8500", "m_m5", "fb_m20", "fd_p20", "wide_p05", "margin_02",
         "mu_m5", "cla_m10", "cda_p10", "trq_m5", "m_p5", "mu_p10", "cla_p25", "trq_p10", "eta_95", "kmu_010", "h_m10",
         "if_m3", "wide_p10", "margin_00", "alpha_12_11", "q_099", "rb1_cons", "nolsd", "tshift0", "froll_m50"]


def make_p(p0, knobs, lam):
    p = copy.deepcopy(p0)
    kw = {}
    for k in knobs:
        if k[0] == "scale":
            p[k[1]] = p0[k[1]] * (1 + lam * (k[2] - 1))
        elif k[0] == "set":
            p[k[1]] = p0[k[1]] + lam * (k[2] - p0[k[1]])
        elif k[0] == "torque":
            f = 1 + lam * (k[1] - 1)
            p["torque_curve"] = [[w, t * f] for w, t in p0["torque_curve"]]
        elif k[0] == "kw":
            base = BASE_KW[k[1]]
            kw[k[1]] = base + lam * (k[2] - base)
    return p, kw


def solve_case(track, name, guess0, T0, p0):
    knobs = CASES[name]
    t0 = time.time()
    for steps in ([1.0], [0.5, 1.0], [0.25, 0.5, 0.75, 1.0], [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]):
        guess = guess0
        ok = True
        res = None
        for lam in steps:
            p, kw = make_p(p0, knobs, lam)
            ocp_v2.load = lambda tr, _p=p: (T0, _p)
            kws = dict(BASE_KW)
            kws.update(kw)
            if kws["lsd"] == 0.0 and "lsd" in kw:
                pass
            res = ocp_v2.solve(track, None, guess=guess, **kws)
            if not (res["success"] or str(res["status"]) in ("Solved_To_Acceptable_Level",)):
                ok = False
                break
            guess = dict(s=res["s"], X=res["X"], U=res["U"], AL=res["AL"])
        if ok:
            return res, len(steps), time.time() - t0
    return res, -1, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True)
    ap.add_argument("--cases", default=None)
    ap.add_argument("--skip-done", action="store_true")
    a = ap.parse_args()
    cases = a.cases.split(",") if a.cases else ORDER
    out = OUT / a.track
    out.mkdir(parents=True, exist_ok=True)
    T0, p0 = load(a.track)
    z = np.load(R2 / a.track / "W3_lsd1.0.npz")
    g0 = dict(s=z["s"], X=z["X"], U=z["U"], AL=z["AL"])
    ocp_v2.load = lambda tr: (T0, p0)
    # baseline first (also the warm start for everything else)
    base_f = out / "base.json"
    if base_f.exists():
        bj = json.loads(base_f.read_text())
        bz = np.load(out / "base.npz")
        gb = dict(s=bz["s"], X=bz["X"], U=bz["U"], AL=bz["AL"])
    else:
        res, nst, wall = solve_case(a.track, "base", g0, T0, p0)
        np.savez_compressed(out / "base.npz", s=res["s"], X=res["X"], U=res["U"], AL=res["AL"], dT=res["dT"])
        (out / "base.json").write_text(json.dumps(dict(case="base", track=a.track, T=res["T"], status=str(res["status"]), iters=res["iters"],
                                                       steps=nst, wall=wall, inf_pr=res["inf_pr"]), indent=1))
        gb = dict(s=res["s"], X=res["X"], U=res["U"], AL=res["AL"])
        print(a.track, "base", round(res["T"], 3), res["status"], flush=True)
    for c in cases:
        if c == "base":
            continue
        f = out / f"{c}.json"
        if a.skip_done and f.exists():
            continue
        res, nst, wall = solve_case(a.track, c, gb, T0, p0)
        ok = nst > 0
        np.savez_compressed(out / f"{c}.npz", s=res["s"], X=res["X"], U=res["U"], AL=res["AL"], dT=res["dT"])
        f.write_text(json.dumps(dict(case=c, track=a.track, T=res["T"], status=str(res["status"]), iters=res["iters"], steps=nst,
                                     converged=ok, wall=wall, inf_pr=res["inf_pr"], knobs=[list(k) for k in CASES[c]]), indent=1))
        print(a.track, c, round(res["T"], 3), res["status"], "steps", nst, f"{wall:.0f}s", flush=True)


if __name__ == "__main__":
    main()
