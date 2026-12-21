"""Merge sensitivity jsons -> results_v2/studies/B_study/gap/sens_table.md/json; width statistics; Raidillon estimate."""
import json
from ..common import *  # noqa: F401,F403
from .sens import CASES, OUT
from .profile import GAPDIR, TRACKS

HUMAN = dict(suzuka=120.455, monza=105.000, spa=135.113, budapest=102.359)
MEAS = dict(suzuka=128.840, monza=115.309, spa=149.432, budapest=113.311)
# step of the perturbation in the units quoted (for per-1% slopes)
PCT = {"mu_p5": 5, "mu_m5": -5, "mu_p10": 10, "cla_p10": 10, "cla_m10": -10, "cla_p25": 25, "cda_m10": -10, "cda_p10": 10,
       "trq_p5": 5, "trq_m5": -5, "trq_p10": 10, "m_m5": -5, "m_p5": 5, "fd_p20": 20, "fb_m20": -20}
LABEL = {"mu_p5": "mu +5%", "mu_m5": "mu -5%", "mu_p10": "mu +10%", "cla_p10": "ClA +10%", "cla_m10": "ClA -10%", "cla_p25": "ClA +25%",
         "cda_m10": "CdA -10%", "cda_p10": "CdA +10%", "trq_p5": "torque +5%", "trq_m5": "torque -5%", "trq_p10": "torque +10%",
         "rpm8500": "cut 8000->8500 rpm", "m_m5": "mass -5%", "m_p5": "mass +5%", "fb_m20": "Fb_max -20%", "fd_p20": "Fd_max +20%",
         "eta_95": "eta 0.90->0.95", "kmu_010": "k_mu -0.15->-0.10", "h_m10": "h -10%", "if_m3": "final drive i_f -3%",
         "wide_p05": "track +0.5 m per side", "wide_p10": "track +1.0 m per side", "margin_02": "margin 0.3->0.2 m", "margin_00": "margin 0.3->0.0 m",
         "alpha_12_11": "slip caps .10/.09->.12/.11", "q_099": "q_max .95->.99", "rb1_cons": "R-B1 limits (m.2,a.12/.11,q.99)",
         "nolsd": "LSD off (open diff)", "tshift0": "t_shift 50->40 ms", "froll_m50": "F_roll -50%", "combo_mid": "COMBO mid", "combo_big": "COMBO big (width +1.0 m/side)",
         "cla_p60": "ClA +60%", "cla_p50": "ClA +50%", "m_m6": "mass -6%", "mu_p20": "mu +20%", "mu_p30": "mu +30%", "trq_p20": "torque +20%",
         "combo_big_nowidth": "COMBO big, no widening (margin 0.2)", "combo_mid_nowidth": "COMBO mid, no widening (margin 0.2)"}


def load_all():
    d = {}
    for tr in TRACKS:
        d[tr] = {}
        for f in (OUT / tr).glob("*.json"):
            j = json.loads(f.read_text())
            if "case" in j:
                d[tr][j["case"]] = j
    return d


def table(d):
    rows = []
    cases = [c for c in CASES if c != "base"]
    for c in cases:
        r = [LABEL.get(c, c)]
        for tr in TRACKS:
            b = d[tr].get("base")
            x = d[tr].get(c)
            if not b or not x:
                r.append("--")
            else:
                if not x.get("converged", True):
                    r.append("not converged")
                else:
                    r.append(f"{x['T'] - b['T']:+.3f}")
        rows.append(r)
    return rows


def widths():
    out = {}
    for tr in TRACKS:
        T, p = load(tr)
        w = T.wL + T.wR
        out[tr] = dict(mean=float(w.mean()), p10=float(np.percentile(w, 10)), p90=float(np.percentile(w, 90)), min=float(w.min()), max=float(w.max()))
    return out


if __name__ == "__main__":
    d = load_all()
    rows = table(d)
    hdr = "| case | " + " | ".join(TRACKS) + " |\n|---|" + "---|" * len(TRACKS)
    md = ["base T [s]: " + ", ".join(f"{tr} {d[tr]['base']['T']:.3f}" for tr in TRACKS if 'base' in d[tr]), "", hdr]
    md += ["| " + " | ".join(r) + " |" for r in rows]
    (GAPDIR / "sens_table.md").write_text("\n".join(md))
    (GAPDIR / "widths.json").write_text(json.dumps(widths(), indent=1))
    print("\n".join(md))
    print(json.dumps(widths(), indent=1))


def summary():
    """Per-1% slopes and linear 'needed change' to close the OCP gap (T_base - T_human)."""
    d = load_all()
    out = {}
    for tr in TRACKS:
        b = d[tr]["base"]["T"]
        g = b - HUMAN[tr]
        o = dict(T_base=b, T_meas=MEAS[tr], T_human=HUMAN[tr], gap_meas=MEAS[tr] - HUMAN[tr], gap_ocp=g,
                 tracking=MEAS[tr] - b, slopes={}, needed_pct={})
        for c, pc in (("mu_p5", 5), ("cla_p10", 10), ("cda_m10", -10), ("trq_p5", 5), ("m_m5", -5)):
            if c in d[tr]:
                s = (d[tr][c]["T"] - b) / pc    # s per +1 % of the parameter
                o["slopes"][c] = s
                o["needed_pct"][c] = -g / s     # signed % change of parameter (linear extrapolation)
        for c in ("wide_p05", "wide_p10", "margin_02", "rb1_cons", "nolsd", "combo_mid", "combo_big", "mu_p20", "mu_p30", "trq_p20", "cla_p50",
                  "eta_95", "kmu_010", "h_m10", "alpha_12_11", "q_099", "margin_00", "cla_p60", "m_m6", "combo_big_nowidth", "combo_mid_nowidth"):
            if c in d[tr]:
                v = d[tr][c]["T"] - b
                if d[tr][c].get("converged", True):
                    o[c] = v
                else:   # not converged: do not expose the number (downstream misuse); keep raw under another key
                    o[c] = None
                    o[c + "_converged"] = False
                    o[c + "_unconverged_raw_dT"] = v
        for c in ("combo_big_nowidth", "combo_mid_nowidth", "cla_p60", "cla_p50", "m_m6"):
            pass
        out[tr] = o
    (GAPDIR / "summary.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    summary()
