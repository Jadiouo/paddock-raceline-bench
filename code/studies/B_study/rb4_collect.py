"""R-B4: collect ruler scoring records (score tracks) -> r_b4/summary.json, comparison.md.  專精研究，不排名.
python -m studies.B_study.rb4_collect"""
import glob
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R4 = ROOT / "results_v2" / "studies" / "B_study" / "r_b4"
R3S = json.loads((ROOT / "results_v2" / "studies" / "B_study" / "r_b3" / "summary.json").read_text())
TR = ["suzuka", "monza", "spa", "budapest"]
SC = ["O1", "O2", "O3", "O4", "O5", "O6", "O7"]
IDS = ["M%02d" % i for i in range(1, 30)]


def recs(method, track):
    out = []
    for f in sorted(glob.glob(str(R4 / "scores" / "runs" / method / track / "*.json"))):
        if f.endswith((".runs.json", ".standard.json", ".policy.json")):
            continue
        out.append(json.loads(Path(f).read_text()))
    return out


def mmstat(method, track):
    r = [d for d in recs(method, track) if d.get("offmodel")]
    if not r:
        return None
    d = r[-1]
    st, of = d["standard"], d["offmodel"]
    return dict(V=of["valid"] / of["n"], n=of["n"], lap=st["lap2"] if st["valid"] else None)


def agg(method, track):
    per = {c: mmstat(f"{method}_{c}", track) for c in ["M00"] + IDS}
    if any(v is None for v in per.values()):
        return dict(complete=False, done=sum(v is not None for v in per.values()), per=per)
    V0, l0 = per["M00"]["V"], per["M00"]["lap"]
    ok = [c for c in IDS if per[c]["lap"] is not None]
    return dict(complete=True, V0=V0, l0=l0, dV=float(np.mean([V0 - per[c]["V"] for c in IDS])), Vmin=min(per[c]["V"] for c in IDS),
                dl=float(np.mean([(per[c]["lap"] - l0) / l0 * 100 for c in ok])) if ok and l0 else None,
                lbar=float(np.mean([per[c]["lap"] for c in ok])) if ok else None, n_inv=len(IDS) - len(ok), per=per)


def main():
    S, L = {}, []
    for t in TR:
        e = {}
        r = recs("B4", t)
        dist = [d for d in r if d.get("disturbance")]
        off = [d for d in r if d.get("offmodel")]
        if dist:
            d = dist[-1]; e["lap2"] = d["standard"]["lap2"]; e["valid"] = d["standard"]["valid"]; e["min_margin"] = d["standard"]["min_margin"]
            e["dist"] = {k: d["disturbance"].get(k) for k in ("ok", "K", "mean", "worst")}
        if off:
            of = off[-1]["offmodel"]; e["off_valid"] = of["valid"]; e["off_n"] = of["n"]; e["R_lo"] = of["R_lo"]
            e["per"] = {k.split("_")[0]: v["valid"] for k, v in of["per_scenario"].items()}
        e["mm_B4"], e["mm_E2"] = agg("B4", t), agg("E2", t)
        e["R-B3"] = {k: R3S[t]["E2"][k] for k in ("lap2", "off_valid", "min_margin", "R_lo")}
        S[t] = e
    (R4 / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    f3 = lambda x: "--" if x is None else f"{x:.3f}"
    L.append("# R-B4 成績賽道對照 -- 專精研究，不排名\n")
    L.append("| 賽道 | R-B4 lap2 [s] | R-B3 E2 lap2 [s] | 比值 | 耐打 R-B4 /280 | R-B3 /280 | 擾動 K=10 | 最小餘裕 [m] |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in TR:
        e = S[t]
        if "lap2" not in e: continue
        d = e["dist"]; b3 = e["R-B3"]
        L.append(f"| {t} | {f3(e['lap2'])} | {f3(b3['lap2'])} | {e['lap2']/b3['lap2']:.4f} | {e.get('off_valid','--')} | {b3['off_valid']} | {d['ok']}/{d['K']} | {f3(e['min_margin'])} |")
    L.append("\n| 賽道 | 耐打情境 | " + " | ".join(SC) + " |\n|---|---|" + "---|" * 7)
    for t in TR:
        if "per" in S[t]: L.append(f"| {t} | R-B4 | " + " | ".join(str(S[t]['per'].get(s, '')) for s in SC) + " |")
    L.append("\n## 失配集（每案 nom + O1–O7 各 10 run，種子 7100–7109）\n")
    L.append("| 賽道 | 方法 | V0 | ℓ_0 [s] | Δ_V | V_min | Δ_ℓ [%] | ℓ̄ [s] | n_inv |\n|---|---|---|---|---|---|---|---|---|")
    for t in TR:
        for k, nm in (("mm_E2", "R-B3 (E2)"), ("mm_B4", "R-B4")):
            a = S[t][k]
            if a["complete"]:
                L.append(f"| {t} | {nm} | {a['V0']:.3f} | {a['l0']:.3f} | {a['dV']:.3f} | {a['Vmin']:.2f} | {a['dl'] if a['dl'] is None else round(a['dl'],3)} | {f3(a['lbar'])} | {a['n_inv']} |")
            else:
                L.append(f"| {t} | {nm} | 未完成（{a['done']}/30 案） | | | | | | |")
    (R4 / "comparison.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
