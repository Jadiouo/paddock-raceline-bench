"""R-B3: collect ruler scoring records -> results_v2/studies/B_study/r_b3/{summary.json, comparison.md}.  專精研究，不排名.
python -m studies.B_study.rb3_collect [--scores DIR] [--tracks suzuka,monza,spa,budapest] [--out DIR]
Reads only the run JSONs written by ruler_v2.score (non-official) and the EST lines the policy wrote to stderr."""
import argparse
import glob
import json
import re
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R3 = ROOT / "results_v2" / "studies" / "B_study" / "r_b3"
R2 = ROOT / "results_v2" / "studies" / "B_study" / "r_b2" / "scores" / "runs" / "B_study"
GT3 = {"suzuka": 120.455, "monza": 105.000, "spa": 135.113, "budapest": 102.359}
SCEN = ["O1", "O2", "O3", "O4", "O5", "O6", "O7"]


def runs_of(base, method, track):
    out = {}
    for f in sorted(glob.glob(str(base / method / track / "*[0-9a-f].json"))):
        if f.endswith(".runs.json") or f.endswith(".standard.json"):
            continue
        d = json.loads(Path(f).read_text())
        out["off" if d.get("offmodel") else "dist"] = (d, f)
    return out


def per_scen(d):
    ps = d["offmodel"]["per_scenario"]
    res = {}
    for k, v in ps.items():
        res[k.split("_")[0]] = v["valid"]
    return res


def est_records(base, method, track, off_json):
    rid = Path(off_json).stem
    rr = json.loads(Path(off_json.replace(".json", ".runs.json")).read_text())["offmodel"]
    rows = []
    for gi, r in enumerate(rr):
        lf = base.parent / "logs" / method / track / f"{rid}.o{gi:03d}.stderr.log"
        est = None
        if lf.exists():
            for line in lf.read_text().splitlines():
                if line.startswith("EST "):
                    est = json.loads(line[4:])
        fac = r["factors"]
        sc = r["scenario"].split("_")[0]
        tf = fac.get("mu0_f_scale", fac.get("mu0_common_scale", 1.0))
        tr = fac.get("mu0_r_scale", fac.get("mu0_common_scale", 1.0))
        rows.append(dict(scen=sc, valid=r["valid"], reason=r["reason"], tf=tf, tr=tr, est=est))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scores", default=str(R3 / "scores"))
    ap.add_argument("--tracks", default="suzuka,monza,spa,budapest")
    ap.add_argument("--out", default=str(R3))
    a = ap.parse_args()
    base = Path(a.scores) / "runs"
    out = Path(a.out)
    tracks = a.tracks.split(",")
    S = {}
    for t in tracks:
        S[t] = {}
        for m in ("E1", "E2", "E3"):
            r = runs_of(base, f"B_{m}", t)
            if "off" not in r:
                continue
            d, f = r["off"]
            dd = r.get("dist", (d, f))[0]
            st = d["standard"]
            ds_ = dd["disturbance"]
            of = d["offmodel"]
            e = dict(lap2=st["lap2"], valid=st["valid"], min_margin=st["min_margin"], reason=st["reason"],
                     dist_ok=ds_["ok"], dist_K=ds_["K"], dist_mean=ds_["mean"], dist_worst=ds_["worst"],
                     off_valid=of["valid"], off_n=of["n"], R_lo=of["R_lo"], R_slow=of["R_slow"], per=per_scen(d),
                     run_off=Path(f).name, cpu_h=of.get("offmodel_cpu_h"))
            if m in ("E1", "E2"):
                rec = est_records(base, f"B_{m}", t, f)
                e["est_rows"] = rec
            S[t][m] = e
        # R-B2 reference numbers
        r2 = runs_of(R2.parent, "B_study", t)
        if "off" in r2:
            d, _ = r2["off"]; dd = r2.get("dist", (d, None))[0]
            S[t]["R-B2"] = dict(lap2=d["standard"]["lap2"], min_margin=d["standard"]["min_margin"], dist_ok=dd["disturbance"]["ok"],
                                 off_valid=d["offmodel"]["valid"], R_lo=d["offmodel"]["R_lo"], per=per_scen(d))
    # reference controller lap2
    p2 = json.loads((ROOT / "results_v2" / "p2" / "p2_data.json").read_text())["tracks"]
    for t in tracks:
        S[t]["ref"] = p2[t]["lap2"] if t in p2 else None
        S[t]["gt3"] = GT3.get(t)
        for m in ("E1", "E2"):
            pass
        # OCP predictions of the plans used (inference)
        lib = ROOT / "studies" / "B_study" / "plans_lib" / t
        tocp = {}
        for nm in ("K1.000_1.000", "CONS"):
            fp = lib / f"{nm}.npz"
            if fp.exists():
                tocp[nm] = float(np.load(fp)["T_ocp"])
        S[t]["T_ocp"] = tocp
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    L = []
    L.append("# R-B3 對照表 -- 專精研究，不排名 (specialist study, not ranked, not on any leaderboard)\n")
    L.append("尺實測（`ruler_v2.score`，非官方模式，不進榜、不寫 `eval_log.jsonl`）。E1／E2／E3／R-B2 並列呈現，**不合成單一分數**。"
             "E1 = 單一 κ 估計（對照）；E2 = 雙參數 (κ_f, κ_r) 估計（主線）；E3 = 無估計＋保守單一計畫（耐打上限對照）；R-B2 = 固定計畫、無估計（上一階段）。\n")
    L.append("## 標準圈速 lap2\n")
    L.append("| 賽道 | E2 [s] | E1 [s] | E3 [s] | R-B2 [s] | 參考控制器 [s] | 真人 GT3 [s] | E2 對 GT3 | E3 對 E2 | E2 對 R-B2 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in tracks:
        g = lambda m: S[t].get(m, {}).get("lap2")
        f = lambda x: "--" if x is None else f"{x:.3f}"
        e2, e1, e3, r2_ = g("E2"), g("E1"), g("E3"), g("R-B2")
        L.append(f"| {t} | {f(e2)} | {f(e1)} | {f(e3)} | {f(r2_)} | {f(S[t]['ref'])} | {f(S[t]['gt3'])} | "
                 f"{'--' if e2 is None or S[t]['gt3'] is None else f'{(e2/S[t]["gt3"]-1)*100:+.1f}%'} | {'--' if e3 is None or e2 is None else f'{(e3/e2-1)*100:+.1f}%'} | "
                 f"{'--' if e2 is None or r2_ is None else f'{(e2/r2_-1)*100:+.2f}%'} |")
    L.append("\n## 標準評分最小邊界餘裕與模型內擾動（K=10）\n")
    L.append("| 賽道 | 控制器 | valid | min_margin [m] | 擾動通過 | 擾動平均 [s] | 擾動最差 [s] |")
    L.append("|---|---|---|---|---|---|---|")
    for t in tracks:
        for m in ("E2", "E1", "E3"):
            e = S[t].get(m)
            if e:
                L.append(f"| {t} | {m} | {e['valid']} | {e['min_margin']:.3f} | {e['dist_ok']}/{e['dist_K']} | {e['dist_mean']:.3f} | {e['dist_worst']:.3f} |")
        e = S[t].get("R-B2")
        if e:
            L.append(f"| {t} | R-B2 | True | {e['min_margin']:.3f} | {e['dist_ok']}/10 | -- | -- |")
    L.append("\n## 耐打評分（7 情境 x 40 = 280 run；滿分 280）\n")
    L.append("| 賽道 | 控制器 | 通過/280 | R_lo (Wilson 95% 下界) | R_slow | " + " | ".join(SCEN) + " |")
    L.append("|---|---|---|---|---|" + "---|" * len(SCEN))
    for t in tracks:
        for m in ("E2", "E1", "E3", "R-B2"):
            e = S[t].get(m)
            if e:
                rs = e.get("R_slow")
                L.append(f"| {t} | {m} | {e['off_valid']} ({e['off_valid']/2.8:.1f}%) | {e['R_lo']:.3f} | {'--' if rs is None else f'{rs*100:+.2f}%'} | " + " | ".join(str(e['per'].get(s, '')) for s in SCEN) + " |")
    L.append("\nO1 前軸 mu、O2 後軸 mu、O3 前後各自獨立 mu、O4 共同 mu（皆 ±10% 或 ±6%）、O5 空力、O6 空力平衡、O7 側傾分配。\n")
    # estimator record
    L.append("## 抓地力估計值對真值（耐打 run 的暖身圈結束時估計；真值 = 該 run 的 mu0 縮放）\n")
    L.append("| 賽道 | 估計器 | 情境 | n | κ_f 誤差 mean ± sd | κ_f 最大絕對誤差 | κ_r 誤差 mean ± sd | κ_r 最大絕對誤差 | 估計器崩潰（誤差>5%）run 數 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in tracks:
        for m in ("E2", "E1"):
            rows = S[t].get(m, {}).get("est_rows")
            if not rows:
                continue
            for sc in SCEN:
                rr = [r for r in rows if r["scen"] == sc and r["est"]]
                if not rr:
                    continue
                if m == "E2":
                    ef = np.array([r["est"]["kf"] - r["tf"] for r in rr]); er = np.array([r["est"]["kr"] - r["tr"] for r in rr])
                else:
                    ef = np.array([r["est"]["k1"] - r["tf"] for r in rr]); er = np.array([r["est"]["k1"] - r["tr"] for r in rr])
                bad = int(np.sum((np.abs(ef) > 0.05) | (np.abs(er) > 0.05)))
                L.append(f"| {t} | {m} | {sc} | {len(rr)} | {ef.mean():+.4f} ± {ef.std():.4f} | {np.abs(ef).max():.4f} | {er.mean():+.4f} ± {er.std():.4f} | {np.abs(er).max():.4f} | {bad} |")
    L.append("\nE1 的誤差欄是把單一 κ 當成前軸／後軸估計的誤差；O1、O2、O3 中 E1 的假設（前後同比例）本來就不成立，誤差大是預期的。O5–O7 的真值 κ 為 1（只動空力／平衡，沒動 mu）。\n")
    L.append("## G3：OCP 預測與尺實測（SDD_v2_RB D-7，報告項、非失敗條件；預測為推論）\n")
    L.append("| 賽道 | E2 標稱計畫 T_ocp [s]（邊距 0.4） | E2 lap2 [s] | 誤差 | E3 計畫 T_ocp [s]（κ=0.9、邊距 0.5） | E3 lap2 [s] | 誤差 |")
    L.append("|---|---|---|---|---|---|---|")
    for t in tracks:
        tn, tc = S[t]["T_ocp"].get("K1.000_1.000"), S[t]["T_ocp"].get("CONS")
        e2, e3 = S[t].get("E2", {}).get("lap2"), S[t].get("E3", {}).get("lap2")
        fe = lambda p, l: "--" if p is None or l is None else f"{abs(l-p)/p*100:.2f}%"
        f = lambda x: "--" if x is None else f"{x:.3f}"
        L.append(f"| {t} | {f(tn)} | {f(e2)} | {fe(tn, e2)} | {f(tc)} | {f(e3)} | {fe(tc, e3)} |")
    L.append("\nE3 的 κ=0.9 計畫是為「抓地力比標稱低 10%」設計的，而 E3 的 lap2 是在標稱抓地力下跑的，所以 E3 的 G3 誤差混入了「計畫假設不同」的效應（不是追蹤損失）。")
    (out / "comparison.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
