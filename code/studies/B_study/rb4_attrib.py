"""R-B4 revision: per-case ablation attribution and matched-subset / penalised lap deltas (reads result JSON only).  專精研究，不排名."""
import glob
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R4 = ROOT / "results_v2" / "studies" / "B_study" / "r_b4"
D = R4 / "dev"
PEN = 5.0   # percent lap-time penalty charged to a case whose nominal lap is invalid (diagnostic only)


def abl(t, n):
    return json.loads((D / f"mm_{t}_abl_{n}_s7200n4.json").read_text())["summary"]["per"]


def main():
    L = ["## 消融拆到每案（種子 7200–7203；每格 = O1–O7 有效率，7 情境×4 run＝28 run）\n"]
    cols = [("B3", "R-B3"), ("pA5", "+A5"), ("pA6", "+A6"), ("B4", "R-B4"), ("mA5", "−A5"), ("mA6", "−A6")]
    for t in ("sakhir", "silverstone"):
        P = {n: abl(t, n) for n, _ in cols}
        L.append(f"**{t}**\n\n| 案 | " + " | ".join(c for _, c in cols) + " |\n|---|" + "---|" * len(cols))
        for c in P["B3"]:
            if c == "M00": continue
            L.append(f"| {c} | " + " | ".join(f"{P[n][c]['V']:.2f}" for n, _ in cols) + " |")
        grp = {"延遲 M24、M25": ["M24", "M25"], "雜訊 M26": ["M26"], "偏置 M23": ["M23"], "組合 M27–M29": ["M27", "M28", "M29"],
               "輪胎形狀 M01、M03、M04、M06": ["M01", "M03", "M04", "M06"], "其餘參數案": ["M09", "M13", "M17", "M19", "M21"]}
        L.append("\n群組平均有效率：\n\n| 群組 | " + " | ".join(c for _, c in cols) + " |\n|---|" + "---|" * len(cols))
        for g, cs in grp.items():
            L.append(f"| {g} | " + " | ".join(f"{np.mean([P[n][c]['V'] for c in cs]):.2f}" for n, _ in cols) + " |")
        L.append("")
    # matched subset + penalised
    def lapstats(per, l0):
        ms = [c for c in per if c != "M00"]
        ok = [c for c in ms if per[c]["lap"] is not None]
        pen = np.mean([((per[c]["lap"] - l0) / l0 * 100) if per[c]["lap"] is not None else PEN for c in ms])
        return ok, pen
    L.append("## 輔助指標（不取代 S2）：配對子集 Δ_ℓ 與「無效以 +5% 計」平均 Δ_ℓ\n")
    L.append("| 賽道 | 組 | 兩邊都有效的案數 | 配對 Δ_ℓ R-B3 (%) | 配對 Δ_ℓ R-B4 (%) | 懲罰平均 R-B3 (%) | 懲罰平均 R-B4 (%) |\n|---|---|---|---|---|---|---|")
    def row(name, grp, a, b):
        both = [c for c in a["per"] if c != "M00" and a["per"][c]["lap"] and b["per"][c]["lap"]]
        d = lambda x: float(np.mean([(x["per"][c]["lap"] - x["l0"]) / x["l0"] * 100 for c in both]))
        _, pa = lapstats(a["per"], a["l0"]); _, pb = lapstats(b["per"], b["l0"])
        L.append(f"| {name} | {grp} | {len(both)} | {d(a):+.3f} | {d(b):+.3f} | {pa:+.3f} | {pb:+.3f} |")
    for t in ("sakhir", "silverstone"):
        a = json.loads((D / f"final_mm_{t}_E2.json").read_text())["summary"]; b = json.loads((D / f"final_mm_{t}_B4.json").read_text())["summary"]
        row(t, "開發", a, b)
    S = json.loads((R4 / "summary.json").read_text())
    for t in ("suzuka", "monza", "spa", "budapest"):
        row(t, "成績", S[t]["mm_E2"], S[t]["mm_B4"])
    txt = "\n".join(L)
    (R4 / "attribution.md").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
