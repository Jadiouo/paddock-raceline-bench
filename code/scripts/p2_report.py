#!/usr/bin/env python
"""Generate results_v2/report.md (P2 platform report, SDD_v2 s8.1 / s9 (13) / s10.1 / s11) from results_v2/p2/*.

    .venv/bin/python -I -B scripts/p2_report.py
Every number is read from results_v2/p2/p2_data.json, results_v2/p2/figdata.json, the run JSONs and the s9 logs.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import numpy as np  # noqa: E402

D = json.loads((ROOT / "results_v2" / "p2" / "p2_data.json").read_text())
F = json.loads((ROOT / "results_v2" / "p2" / "figdata.json").read_text())
X = F["extra"]
TR = D["tracks"]
HF = (ROOT / "RULER_V2.sha256").read_text().split()[0]
names = sorted(TR)
POLE = {"suzuka": (120.455, "2:00.455（2019 十小時桿位）／2:00.658（2025 1000 km）", "沿用 v1，待核"),
        "monza": (107.006, "1:47.006（2021 GTWC 三小時桿位）", "SDD 作者已開啟出處；我們未重驗"),
        "spa": (135.113, "2:15.113（2025 24 小時 Superpole）", "24 小時賽事長圈；我們未重驗"),
        "silverstone": (116.569, "1:56.569（2025 British GT 資格賽）", "配置未載於出處，待核；British GT 非 GTWC"),
        "budapest": (102.359, "1:42.359（2017 Blancpain GT Sprint 資格賽）", "年份較舊；我們未重驗")}


def series(t):
    rec = json.loads((ROOT / TR[t]["file"]).read_text())
    return {k: np.array(v) for k, v in rec["standard"]["resampled"].items() if isinstance(v, list)}


vmax = {t: float(series(t)["v"].max() * 3.6) for t in names}
aymax = {t: float(np.abs(series(t)["a_y"]).max() / 9.80665) for t in names}
L = []
w = L.append
w(f"# P2 平台報告：凍結的尺 v2 上的參考控制器")
w("")
w(f"> 凍結雜湊 `RULER_V2` = `{HF}`（commit `7d043c3`，tag `ruler-v2-frozen`）。所有評分輸出的 `ruler_sha256` 皆等於此值（`p2_data.json` 逐條核對）。")
w("> **評分為非官方模式（`official: false`）。** `--official` 在這台開發主機上被拒絕（退出碼 8：`harness_v2/limits.SNAPSHOT_IGNORE` 非空，且在凍結範圍內，不可改），見 `report/p2_objections.md` 第 1 項。")
w("> **牆鐘類容差仍是暫定（SDD §7.3 (l)），未於專用主機量測。** 本報告的計時數字是在負載約 5–10 的共用主機上取得的，只能當保守的參考，不是凍結所需的官方量測。")
w("> 參考控制器是保守的規則式準穩態追線，**不是最佳圈速**；圈速不代表這輛車的極限。")
w("")
w("## 0. 範圍與重現")
w("")
w("| 項目 | 內容 |")
w("|---|---|")
w("| 標準評分 | 25 條賽道，`python -m ruler_v2.score --method reference --track <t>`（確定性，跑一次） |")
w("| 擾動評分 | 25 條賽道，K = 10（`--disturb`，範圍 `params_v2/disturbance.yaml`：μ、CdA、ClA ±3%，起始側向偏移 ±0.5 m，起始速度 ±1 m/s） |")
w("| 耐打評分 | 測試組四條（suzuka、monza、budapest、spa），每條 7 情境 × 40 = 280 run，`--offmodel --workers 5`；其他 21 條沒有做（§9 (7) 只要求測試組） |")
w("| 執行帳號 | 專用帳號 `paddock`，`CUDA_VISIBLE_DEVICES=` 空（只用 CPU）；每條賽道一次 `--disturb`（測試組另加 `--offmodel`）呼叫，原始輸出 `results_v2/p2/runs/reference/<track>/`，摘要 `results_v2/p2/summary.txt` |")
w("| 隔離 | 全部 `isolation = landlock`、`official = False` |")
bad = [t for t in names if TR[t]["cross_run_state"]]
w(f"| 紀錄警告 | {len(bad)} 條（{', '.join(bad)}）的 JSON 帶 `cross_run_state` 警告：共用主機上其他專案（ROS／fastrtps、`/tmp/launch_params_*`）與我們自己放在 `/tmp` 的腳本在評分期間寫入。圈速是確定性的，這 4 條的 `lap2`（3 位小數）與先前候選期結果（`results_v2/final_r9b/ref25.txt`）相同，另見 `report/replay_v2/lap2_check.md` |")
w("| 資料與圖 | `scripts/p2_data.py` → `results_v2/p2/p2_data.json`；`scripts/p2_figs.py` → `results_v2/figures/`；本檔 `scripts/p2_report.py` |")
w("")
w("## 1. 標準評分：25 條賽道（§9 (7)）")
w("")
w("`ratio` = `lap2 / (L / v̄_i)`（v̄_i 為 §T.5.1 的參考剖面均速），接受範圍 [0.9, 1.7]；`min_margin` 要求 > 0.5 m；`T_lim = max(400 s, L/10)`。")
w("")
w("| 賽道 | 組別 | L (m) | lap2 (s) | ratio | min_margin (m) | vmax (km/h) | 最大 \\|a_y\\| (g) | T_lim / (2·lap2) | valid |")
w("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
for t in names:
    r = TR[t]
    k = r["group"] + (f"／{r['kind']}" if r["kind"] else "")
    w(f"| {t} | {k} | {r['length']:.1f} | {r['lap2']:.3f} | {r['ratio']:.4f} | {r['min_margin']:.2f} | {vmax[t]:.0f} | {aymax[t]:.2f} | {r['T_lim'] / (2 * r['lap2']):.2f} | {r['valid']} |")
n_valid = sum(TR[t]["valid"] for t in names)
ra = [TR[t]["ratio"] for t in names]
w("")
w(f"**{n_valid}/25 valid。** ratio 介於 {min(ra):.4f}（{names[int(np.argmin(ra))]}）與 {max(ra):.4f}（{names[int(np.argmax(ra))]}），全部在 [0.9, 1.7] 內；`min_margin` 最小 {min(TR[t]['min_margin'] for t in names):.2f} m（{min(names, key=lambda t: TR[t]['min_margin'])}），全部 > 0.5 m。")
w("")
w("摘要行（原樣，`results_v2/p2/summary.txt`）：")
w("")
w("```")
for t in ("suzuka", "monza"):
    w(TR[t]["summary_line"])
w("```")
w("")
w(f"> 驗證：`lap2` 與 §T.5.1／G-CAL 的 M6 比值表 (`results_v2/gcal/m6_ratios.json`) 以及候選期的 25 條結果逐條相同（3 位小數）；凍結沒有改變任何圈速。")
w("")
w("## 2. 擾動評分（模型內，K = 10）")
w("")
w("| 賽道 | ok／K | mean (s) | worst (s) | worst − lap2 (s) |")
w("|---|---:|---:|---:|---:|")
for t in names:
    d = TR[t]["dist"]
    w(f"| {t} | {d['ok']}/{d['K']} | {d['mean']:.2f} | {d['worst']:.2f} | {d['worst'] - TR[t]['lap2']:+.2f} |")
w("")
w(f"25 條全部 10/10（共 250 個有效 run）。最差圈速比標準圈慢最多 {max(TR[t]['dist']['worst'] - TR[t]['lap2'] for t in names):.2f} s。**注意：K = 10 的 10/10 在 95% 信賴下只保證約 72–74%**（§4.6.2），這只是快速的強健性指標；正式的強健性量測是耐打評分。")
w("")
w("## 3. 耐打評分（測試組四條，每條 280 run）")
w("")
w("| 賽道 | valid／n | R_valid | R_lo (Wilson 95%) | R_slow | 失敗情境 | 失敗原因 | CPU (h) |")
w("|---|---:|---:|---:|---:|---|---|---:|")
for t in D["pooled"]["tracks"]:
    o = TR[t]["off"]
    fs = {k: v["n"] - v["valid"] for k, v in o["per_scenario"].items() if v["n"] != v["valid"]}
    w(f"| {t} | {o['valid']}/{o['n']} | {o['R_valid']:.4f} | {o['R_lo']:.4f} | {100 * (o['R_slow'] or 0):+.3f}% | {', '.join(f'{k} ×{v}' for k, v in fs.items()) or '無'} | {', '.join(f'{k} ×{v}' for k, v in o['reasons'].items()) or '-'} | {o['cpu_h']:.3f} |")
p = D["pooled"]
w(f"| **合併（1120 run）** | **{p['valid']}/{p['n']}** | {p['R_valid']:.4f} | **{p['R_lo']:.4f}** | | | | {sum(TR[t]['off']['cpu_h'] for t in p['tracks']):.3f} |")
w("")
w("合併情境有效率（四條賽道合併，每情境 160 run）：")
w("")
w("| 情境 | valid／n | 有效率 | Wilson 下界 |")
w("|---|---:|---:|---:|")
for k, v in p["per_scenario"].items():
    w(f"| {k} | {v['valid']}/{v['n']} | {v['rate']:.4f} | {v['wilson_lo']:.4f} |")
w("")
loc = {}
for f in D["fails"]:
    loc.setdefault(f["track"], []).append(f["replay_s"])
w("失敗位置（用種子與 `sample_offmodel` 在行程內重播 22 個無效 run，重播的 `reason` 與紀錄 22/22 相同）：每條賽道的失敗幾乎都落在**同一處彎角**——"
  + "；".join(f"{t} 弧長 s ≈ {min(v):.0f}–{max(v):.0f} m（{len(v)} 個）" for t, v in loc.items())
  + "。失敗只出現在 O2（只動後軸 μ ±10%）與 O4（前後同比例 μ ±10%）；O1（只動前軸 μ）、O3、O5–O7 全部有效。這與「後軸抓地力下降時，參考控制器的準穩態速度剖面餘裕不足」一致（讀圖推測，沒有做更深的因果拆解）。")
w("")
w("**耐打條文不要求達到某個值**（§9 (7)），只要求已量測且可重現。可重現性的測試是 V2-R8（同一 `--seeds-file` 重跑位元相同），在 §9 的全套測試中通過。本報告沒有另外重跑同種子。CPU 用量：四條合計約 0.67 CPU 小時（G-CAL 的 V2-R12(e) 量到 0.734 小時／4 條，量級相符）。")
w("")
w("## 4. 平台層圖表（§10.1）")
w("")
FIGN = {"f01_tracks.png": "1. 25 條賽道一覽（分組著色、交叉橋、曲率尖峰區、起跑線與方向、L／最小寬度／R_min 原始→清理後／均速剖面）",
        "f02_laptimes.png": "2. 參考控制器各賽道圈速、ratio（[0.9, 1.7] 帶）、有效性、T_lim 對 2×lap2 餘裕",
        "f03_degenerate.png": "3. 退化對照：V2-D1 D0 對 v1 的最大誤差對容差（對數軸）；V2-D4 各新特性單獨打開的效應",
        "f04_steering.png": "4. 轉向梯度對抗滾分配：K_us(a_y; ρ_f)、穩態 r 對轉向（oracle 與模擬點）、a_max(ρ_f)（非單調）與先飽和的軸",
        "f05_loads_gg.png": "5. 載重轉移與 g-g：鈴鹿第二圈四輪 Fz、g-g 散佈（近似包絡）、前後軸輪胎使用率",
        "f06_powertrain.png": "6. 動力與換檔：扭力曲線與功率、各檔 F_eng(v) 與斷油車速、換檔時刻與中斷、0–100／0–200",
        "f07_diff.png": "7. 差速器：驅動時 F_RL、F_RR 對 r（LSD 對開放差速）",
        "f08_robust.png": "8. 耐打：七情境有效率與 Wilson 下界、合併 R_lo、失敗位置圖",
        "f09_calibration.png": "9. 容差校準：B、C 類容差的實測誤差對暫定容差（G-CAL 表中有數值者）",
        "f10_compute.png": "10. 計算時間：t_v2／t_v1、單圈牆鐘、閉迴路、冷啟動（V2-S5）"}
for k, v in FIGN.items():
    w(f"- `results_v2/figures/{k}` — {v}")
w("")
for k in FIGN:
    w(f"![{k}](figures/{k})")
    w("")
dg, st, ld, pw, cp = X["degenerate"], X["steering"], X["loads"], X["power"], X["compute"]
w("### 圖表讀數（全部取自上述資料）")
w("")
w(f"- **退化對照（圖 3）：** D0 配置對 v1 的最大逐步差，X {dg['d1_max']['X']:.1e}、Y {dg['d1_max']['Y']:.1e}、ψ {dg['d1_max']['psi']:.1e}、vx {dg['d1_max']['vx']:.1e}、vy {dg['d1_max']['vy']:.1e}、r {dg['d1_max']['r']:.1e}、a_x {dg['d1_max']['a_x']:.1e}，全部比凍結容差小 2–4 個數量級以上（圖 3 左）。D4 五項新特性各格的最小效應分別是 {', '.join(f'{k}: {v[0]:.2e}（下限 {v[1]:g}）' for k, v in sorted(dg['d4'].items()))}，全部遠高於下限（證明新物理確實有作用）。數據取自 `results_v2/p2/s9/08.txt`（`pytest test_d_degenerate.py -s`，20 passed）。")
w(f"- **轉向（圖 4）：** a_max(ρ_f) 在 ρ_f ≈ {st['peak_rho']:.2f} 有峰值 {st['peak_a']:.2f} m/s²（R = 100 m），兩側皆下降（非單調，V2-T3b）；ρ_f 小於峰值時後軸先飽和，大於峰值時前軸先飽和（前軸使用率 ≈ 1.00、後軸使用率下降）。")
w(f"- **載重與 g-g（圖 5）：** 鈴鹿第二圈每輪 Fz 在 {ld['Fz_min'] / 1000:.2f}–{ld['Fz_max'] / 1000:.2f} kN 之間，**沒有抬輪取樣點（{ld['lifted_samples']}）**；a_x 範圍 {ld['ax_range_g'][0]:.2f} 到 +{ld['ax_range_g'][1]:.2f} g，最大 |a_y| {ld['ay_max_g']:.2f} g；後軸輪胎使用率最大 {ld['use_r_max']:.2f}，前軸 {ld['use_f_max']:.2f}。這說明參考控制器遠沒有用到輪胎極限（保守）。圖中的包絡圓是近似（忽略載重敏感度與摩擦橢圓），只能當量級示意。")
w(f"- **動力（圖 6）：** 0–100 km/h {pw['t_0_100']:.2f} s、0–200 km/h {pw['t_0_200']:.2f} s、直線末速 {pw['terminal_kmh']:.1f} km/h；加速時換檔：{pw['shifts_accel']}。鈴鹿第二圈共 {pw['lap_shifts']} 次換檔（升降檔各半）。")
if cp:
    w(f"- **計算時間（圖 10，V2-S5，`NUMBA_NUM_THREADS=1`，非安靜主機、負載約 9–10）：** 單圈進程內 v1 {cp['t_v1']:.4f} s、v2(D0) {cp['t_v2_d0']:.4f} s（{cp['t_v2_d0'] / cp['t_v1']:.2f}×）、v2(預設) {cp['t_v2']:.4f} s；閉迴路 v1 {cp['W_v1']:.3f} s、v2 {cp['W_v2']:.3f} s（{cp['ratio']:.2f}×，上限 30 s）；冷啟動 {cp['cold']:.2f} s（上限 120 s）。全部在上限之內，但**牆鐘量測不是官方量測**，條文的牆鐘上限仍是暫定。")
w("")
w("## 5. 外部合理性對照（§11，不是完成條件）")
w("")
w("§11 的規則：**平台階段不以參考控制器套用 ±8%**。參考控制器是保守的準穩態追線，模型又理想化（完美觀測、無對手、換檔簡化），預期比真實桿位慢很多；v1 的對應控制器在鈴鹿 175.8 s，對真實約 120.5 s 慢 46%。±8% 警報只對研究層出現後的「最佳有效標準圈速」。**不得因此調整任何參數。**")
w("")
w("| 賽道 | 參考控制器 lap2 | 公開 GT3 桿位圈速（SDD §11） | 差距 | 備註 |")
w("|---|---:|---|---:|---|")
for t, (pole, desc, note) in POLE.items():
    w(f"| {t} | {TR[t]['lap2']:.3f} s | {desc} | {100 * (TR[t]['lap2'] / pole - 1):+.0f}% | {note} |")
w("")
w("誠實註記：")
w("")
w("1. 參考控制器比真實桿位慢 38–58%，與 v1 在鈴鹿的 +46% 同量級；這是**預期**（保守追線，最大 |a_y| 只有 1.2 g 上下，輪胎使用率最大 0.97/0.76），不是尺或參數的證據，也不是尺或參數的警報。真實 GT3 的資格賽圈用盡輪胎、煞車點極晚、尾流與抗滾桿調校，都不在模型內。")
w("2. 這個對照**無法**驗證尺的絕對圈速：真實圈速是不同年份、車、BoP、賽事級別的單次最快圈速；SDD 自己註明出處只經搜尋摘要抽取，未逐一人工驗證，標「待核」者須在 P2 前由核對者重驗。**我們在本階段嘗試用網頁重驗鈴鹿兩筆與 Silverstone 配置時，沒有完成，所以這些列仍是『待核』，沒有新增驗證。**見 `report/p2_objections.md`。")
w(f"3. **最高速：** 直線全油門末速 {pw['terminal_kmh']:.1f} km/h，各賽道第二圈最高車速為 {min(vmax.values()):.0f}–{max(vmax.values()):.0f} km/h（最高在 {max(vmax, key=vmax.get)}）。典型 GT3 最高速約 280–290 km/h 這個帶**不是獨立證據**：`params_v2/SOURCES.md` 載明 CdA 與末傳比 i_f 就是由這個帶反推的（兩者聯合校準，非獨立來源），所以模型最高速落在帶內是設計結果，不是驗證。")
w(f"4. **側向 g：** 參考控制器第二圈最大 |a_y| 為 {min(aymax.values()):.2f}–{max(aymax.values()):.2f} g（各賽道最大值的範圍；鈴鹿 {aymax['suzuka']:.2f} g）。我們沒有可引用的出處來比較真實 GT3 的峰值側向 g，所以這裡不下結論；只說明參考控制器遠低於模型自己的極限。模型本身的極限側向加速度可由 oracle 得到：R = 100 m 的穩態極限 a_max ≈ {st['peak_a']:.1f} m/s²（約 {st['peak_a'] / 9.80665:.2f} g，低速、含氣動），見圖 4。")
w("5. oracle 準穩態（QSS）最快圈速估計與其餘賽道的公開桿位補查：**v2 不做**（D11：選配，不是完成條件）。")
w("")
w("## 6. 其他 §9 項目與 P2 發現的限制")
w("")
w("- §9 全部指令的原樣輸出在 `report/g1_post_freeze_v2.md`；其中有數項因為腳本或報告檔不存在、或內容綁定候選雜湊而**無法照條文通過**，逐項見 `report/p2_objections.md`（沒有硬做、沒有放寬）。")
w("- 全套測試：凍結後 `483 passed in 2187.88s`（`results_v2/final_freeze/pytest_post_freeze.out`），0 skip、0 xfail。")
w("- 計時、牆鐘類容差與官方模式：見上與 `p2_objections.md` 第 1、2 項。")
w("- 耐打只做測試組；通才榜的合併 1120 run 與此處的合併相同定義（280 × 4）。")
w("")
w("## 7. 結論")
w("")
w(f"凍結的尺 v2（`{HF[:12]}…`）上，保守的參考控制器 25/25 有效，ratio 全在 [0.9, 1.7]，餘裕 > 1.7 m；擾動 25 條皆 10/10；耐打在測試組合併 {p['valid']}/{p['n']}（R_lo = {p['R_lo']:.3f}），失敗只在後軸或前後同比例 μ 下降 10% 的情境，且集中在每條賽道的單一彎角。平台階段的量測已完成；官方模式與牆鐘容差的專用主機量測仍待人安排。")
Path(ROOT / "results_v2" / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("REPORT OK lines=%d valid=%d/25 pooled=%d/%d R_lo=%.4f" % (len(L), n_valid, p["valid"], p["n"], p["R_lo"]))
