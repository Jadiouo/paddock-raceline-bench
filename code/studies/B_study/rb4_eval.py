"""R-B4: evaluate the frozen success criteria S1-S5 (SDD_v2_RB 12.4) on the development tracks from results_v2/studies/B_study/r_b4/dev/final_*.json.
python -m studies.B_study.rb4_eval   -> prints a table and writes r_b4/dev_criteria.md / dev_criteria.json.  專精研究，不排名."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "dev"
TR = ("sakhir", "silverstone")
KG = [0.80 + 0.04 * i for i in range(11)]


def mm(track, mode):
    f = D / f"final_mm_{track}_{mode}.json"
    return json.loads(f.read_text())["summary"] if f.exists() else None


def pub(track, mode):
    f = D / (f"final_pub_{track}_B4.json" if mode == "B4" else f"pub_{track}_B3.json")
    return json.loads(f.read_text()) if f.exists() else None


def oor(track, mode):
    f = D / (f"final_oor_{track}_B4.json" if mode == "B4" else f"oor_{track}_B3.json")
    return json.loads(f.read_text())["curves"] if f.exists() else None


def cliff(curve):
    """From kappa=1 (index 5) outward: any adjacent drop > 0.25, or any point < 0.5."""
    bad = []
    for lo, hi, step in ((5, -1, -1), (5, 11, 1)):
        i = 5
        while 0 <= i + step < 11:
            if curve[i] - curve[i + step] > 0.25 + 1e-9:
                bad.append(f"{KG[i]:.2f}->{KG[i+step]:.2f} ({curve[i]:.2f}->{curve[i+step]:.2f})")
            i += step
            if step == 1 and i == 10: break
            if step == -1 and i == 0: break
    low = [f"{KG[i]:.2f}={curve[i]:.2f}" for i in range(11) if curve[i] < 0.5]
    return bad, low


def main():
    out, L = {}, []
    for t in TR:
        a, b = mm(t, "E2"), mm(t, "B4")
        o = {}
        if a and b:
            o["S1"] = dict(dV_B3=a["dV"], dV_B4=b["dV"], Vmin_B3=a["Vmin"], Vmin_B4=b["Vmin"],
                           ok=bool(b["dV"] <= max(0.5 * a["dV"], 0.01) and b["Vmin"] >= a["Vmin"]))
            o["S2"] = dict(dl_B3=a["dl"], dl_B4=b["dl"], lbar_B3=a["lbar"], lbar_B4=b["lbar"], ninv_B3=a["n_inv"], ninv_B4=b["n_inv"],
                           l0_B3=a["l0"], l0_B4=b["l0"],
                           ok=bool(b["dl"] <= a["dl"] and b["lbar"] <= 1.005 * a["lbar"] and b["n_inv"] <= a["n_inv"]))
            o["S5"] = dict(l0_ratio=b["l0"] / a["l0"], ok=bool(b["l0"] <= 1.01 * a["l0"]))
            # matched-subset diagnostic (not a criterion): cases where both are valid
            both = [c for c in a["per"] if c != "M00" and a["per"][c]["lap"] and b["per"][c]["lap"]]
            if both:
                o["matched"] = dict(n=len(both), dl_B3=float(np.mean([(a["per"][c]["lap"] - a["l0"]) / a["l0"] * 100 for c in both])),
                                    dl_B4=float(np.mean([(b["per"][c]["lap"] - b["l0"]) / b["l0"] * 100 for c in both])))
        pa, pb = pub(t, "E2"), pub(t, "B4")
        if pa and pb:
            o["S3"] = dict(B3=pa["total"], B4=pb["total"], ok=bool(pb["total"] >= pa["total"] - 6))
        ca, cb = oor(t, "E2"), oor(t, "B4")
        if cb:
            s4 = {}
            ok = True
            for k in ("diag", "front", "rear"):
                bad, low = cliff(cb[k])
                s4[k] = dict(B4=cb[k], B3=ca[k] if ca else None, cliffs=bad, below_half=low)
                ok &= not bad and not low
            o["S4"] = dict(curves=s4, ok=bool(ok))
        out[t] = o
    (ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "dev_criteria.json").write_text(json.dumps(out, indent=1, default=float))
    f = lambda x: "--" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))
    L.append("| 賽道 | 標準 | R-B3 | R-B4 | 判定 |")
    L.append("|---|---|---|---|---|")
    for t in TR:
        o = out[t]
        if "S1" in o:
            s = o["S1"]; L.append(f"| {t} | S1 Δ_V（29 案平均有效率損失） | {s['dV_B3']:.3f} | {s['dV_B4']:.3f} | {'達成' if s['ok'] else '未達成'}（V_min {s['Vmin_B3']:.2f} → {s['Vmin_B4']:.2f}） |")
            s = o["S2"]; L.append(f"| {t} | S2 Δ_ℓ / ℓ̄ / n_inv | {s['dl_B3']:+.3f}% / {s['lbar_B3']:.3f} / {s['ninv_B3']} | {s['dl_B4']:+.3f}% / {s['lbar_B4']:.3f} / {s['ninv_B4']} | {'達成' if s['ok'] else '未達成'} |")
            s = o["S5"]; L.append(f"| {t} | S5 ℓ_0 比 | 1 | {s['l0_ratio']:.4f} | {'達成' if s['ok'] else '未達成'} |")
        if "S3" in o:
            s = o["S3"]; L.append(f"| {t} | S3 公開耐打 /280（種子 8000–8039） | {s['B3']} | {s['B4']} | {'達成' if s['ok'] else '未達成'}（門檻 ≥ B3 − 6） |")
        if "S4" in o:
            s = o["S4"]
            for k, v in s["curves"].items():
                L.append(f"| {t} | S4 範圍外 {k} | {' '.join(f'{x:.2f}' for x in v['B3']) if v['B3'] else '--'} | {' '.join(f'{x:.2f}' for x in v['B4'])} | {'無懸崖' if not v['cliffs'] and not v['below_half'] else '未達成：' + '；'.join(v['cliffs'][:3] + v['below_half'][:6])} |")
    txt = "\n".join(L)
    (ROOT / "results_v2" / "studies" / "B_study" / "r_b4" / "dev_criteria.md").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
