# Phase 1 報告：車輛參數校準（暫停點後完成；未發 v2.2，未改尺）

2026-10-16。branch `fidelity`。依 `calibration_protocol.md`（含 §8 修訂）與預先註冊的 `phase1_plan.md`。凍結的尺、`params_v2/`、`ruler_v2/` 未被修改（覆寫只在記憶體內，經 `B_STUDY_PARAM_JSON`／`apply_theta`）。**測試組（suzuka、monza、spa、budapest）未碰。** 預測圈速 = B 的 OCP 計畫圈速（W3 設定），**不含追蹤損失**（協定規定校準賽道用 0；預測因此比實際 B 快約 0.4–0.6 個百分點，驗收時差距會多這麼多）。

## 1. 校準後的參數（凍結：`frozen_params_p1.json`，雜湊在 `PHASE1_FROZEN.sha256`）
| 自由度 | 現值 | 校準值（乘數） | 核可範圍 | 位置 |
|---|---|---|---|---|
| s_μ（mu0_f、mu0_r） | 1.50／1.50 | **1.105**（μ0 = 1.6575） | [1.00, 1.15] | 範圍內（70%） |
| s_P（torque_curve） | BoP 倍率 0.93 | **1.045**（有效倍率約 0.972） | [1.000, 1.075] | 範圍內（60%） |
| s_m（m 與 Iz） | 1430.0 kg | **0.970839**（1388.3 kg） | [0.970839, 1.000] | **貼下邊界**（燃油視為 0 kg） |

**貼邊界：質量貼下邊界（1388.3 kg）。** 沒有放寬範圍。解釋（2026-10-16 審查後更正）：代理模型的最佳解要求比下限更輕，而質量槓桿很弱（m×0.97 僅約 −0.5%）且與抓地、動力近乎共線，因此較可能是**模型設定不完整**：質量被迫吸收了缺漏的空力、輪胎與高程效應，而不是「先驗範圍裡有利的一端」。這個 s_m 值不應解讀為真實質量。

候選與選型（`phase1_select.json`；規則：校準集 median|r| 最小，差 <0.3 pp 才看 Silverstone；**此規則偏離協定 §4，見文末「審查更正」第 5 點**）：K0（現值）7.87 pp；**K1 4.20 pp（選定）**；K2（只動 s_μ=1.12）5.32 pp。K1 的 Silverstone 殘差 +4.14%（K2 +4.72%，K0 +8.26%）。

## 2. 各賽道與真人圈速的差距（(預測 − 真人)/真人）
有效校準集 **6 條**（austin、brandshatch、catalunya、sakhir、saopaulo、spielberg；nuerburgring 與 yasmarina 的基準 B 計畫在 M3p／S1 階段多種變體下無法求解，見協定 §8；原計畫為 8）。

| 賽道 | 組 | 真人 (s) | 現值 OCP (s) | 現值差距 | 校準後 OCP (s) | 校準後差距 |
|---|---|---|---|---|---|---|
| austin | 校準 | 122.246 | 133.429 | +9.15% | 128.250 | +4.91% |
| brandshatch | 校準 | 81.716 | 90.082 | +10.24% | 86.443 | +5.78% |
| catalunya | 校準 | 103.296 | 113.724 | +10.10% | 109.130 | +5.65% |
| sakhir | 校準 | 121.661 | 124.221 | +2.10% | 119.691 | −1.62% |
| saopaulo | 校準 | 93.350 | 98.928 | +5.98% | 95.087 | +1.86% |
| spielberg | 校準 | 87.671 | 94.021 | +7.24% | 90.880 | +3.66% |
| **校準集中位數 |差距|** | | | | 7.87 pp（現值 K0 以對數殘差計） | **4.29%**（直接百分比；對數殘差 4.20 pp） |
| silverstone | 只做選型 | 116.569 | 126.606 | +8.61% | 121.495 | +4.23% |
| hockenheim | **留存**（評一次） | 96.259 | 未求 | — | 101.572 | **+5.52%** |
| sepang | **留存**（評一次） | 123.893 | 未求 | — | 124.661 | **+0.62%** |
| shanghai | 留存 | 120.285 | — | — | **無法評**：基準與校準參數下的 M3p 皆不收斂（Restoration_Failed，現值鏈也失敗，是賽道本身的問題） | — |

留存集因此只有 **2 條有結果**（原定 3 條）；統計力很弱，無法對「中位數 ≤5% 且每條 ≤6%」下結論（也沒有測試組）。hockenheim 的 M3p 以「Maximum_Iterations_Exceeded 且 inf_pr 2.0e-6（原始 success=false）」接受為暖啟動（紀錄在其 `M3p.json`），後續階段與最終求解都已收斂。hockenheim、shanghai 的重試改的是**求解器設定**（非車輛參數），見文末「審查更正」第 6 點。若再加上追蹤損失（約 +0.4–0.6 pp），hockenheim 約 +6%。

## 3. 敏感度（相對現值基準的圈速變化 %，各賽道 OCP；負 = 變快）
| 賽道 | μ×1.05 | μ×1.10 | μ×1.15 | P×1.0375 | P×1.075 | m×0.9854 | m×0.9708 | 中點組合 C2 | K1 |
|---|---|---|---|---|---|---|---|---|---|
| austin | −1.48 | −2.84 | −4.07 | −0.33 | −0.64 | −0.24 | −0.49 | −2.77 | −3.88 |
| brandshatch | −1.53 | −2.93 | −4.22 | −0.35 | −0.68 | −0.27 | −0.54 | −2.87 | −4.04 |
| catalunya | −1.62 | −3.10 | −4.46 | −0.27 | −0.53 | −0.22 | −0.44 | −2.89 | −4.04 |
| sakhir | −1.32 | −2.51 | −3.60 | −0.43 | −0.83 | −0.24 | −0.48 | −2.61 | −3.65 |
| saopaulo | −1.49 | −2.83 | −4.05 | −0.34 | −0.65 | −0.23 | −0.46 | −2.78 | −3.88 |
| spielberg | −1.25 | −2.12 | −3.49 | −0.51 | −0.99 | −0.27 | −0.54 | −1.32 | −3.34 |

可加性：除 spielberg 外，C1／C2 的實解與「各因子對數相加」的差在 0.2 pp 以內（`phase1_fit.json`）。Spielberg 基準本身難收斂（需放寬迭代數與暖啟動鏈），其 C2 偏離 1.15 pp，C1 無法求解；選型用的是真實求解，不依賴代理模型。

## 4. 殘差分析
- 校準後殘差仍呈明顯的賽道依賴：最低 −1.6%（sakhir），最高 +5.8%（brandshatch），標準差約 2.9 pp。**一個全域抓地／動力尺度不能同時壓平所有賽道**：sakhir 已偏快，brandshatch、catalunya、austin 仍偏慢約 5–6%。
- 【推論，無獨立證據】系統性偏慢的三條（brandshatch、catalunya、austin）與 2D 模型缺口相容：高程與垂直載重（Brands Hatch、Austin 起伏明顯）、賽道寬度（backlog 第 14 項，rb_gap 估每側 +1 m 約 −2 s）、尾流、BoP／年份差。Sakhir（LMGT3，Bronze 車手規定、賽道平坦）偏快，可能是真人圈速本身偏慢（車手分級）而非模型問題。
- 真人單圈不確定度約 ±1%（rb_gap §8），且 6 條中 3 條「配置未載」；中位數 4.3% 與 5% 目標的距離，在雜訊範圍之內。
- 校準把整體尺度拉過來，但**這並不證明參數更接近真實**：μ0 1.50 → 1.66 無外部來源（先驗範圍由作者核可）。

## 5. 限制與揭露
- 校準集由 8 縮為 6，留存集由 3 縮為 2（技術性求解失敗，非圈速取捨；長／複雜賽道被排除，可能帶偏差）。此縮減事前未規定、也未經作者核可（見文末第 7 點）。
- 預測圈速不含追蹤損失；基準計畫由 `dev_chain` 副本從頭解，部分階段以 `--max-iter 2000`、monotone mu 變體收斂；yasmarina、hockenheim 的 M3p 以近收斂接受作暖啟動（標記在 json）。
- spielberg 基準需 1500 次迭代放寬才收斂。
- 沒有發 v2.2、沒有動尺；`params_v2/` 未被寫入。

## 6. 記憶體與資源
我方程序 RSS 合計峰值約 2.7 GiB。（更正：原稿此處及下文稱「重工作皆有記憶體上限」並不成立，見文末第 1 點。）系統 available 的最低值為 1.08 GiB，只出現一次（09:52:40，重開機後；當時我方 RSS 僅 0.9 GiB，推測為其他程序），其餘時間 available ≥ 4 GiB；swap 使用最高 8.2 GiB（同時間點，開機後他處造成）。工作程序最多 4–6 個。**（原稿「重工作皆用 systemd-run MemoryMax」已刪除：不屬實。）**全程 CPU，GPU 0。

## Review corrections (2026-10-16)
審查發現本報告有數處過度陳述，更正如下（正文相關句已就地修改）。

1. **記憶體（§6）。** `scripts/fidelity_*.sh` 與 `studies/B_study/fidelity_p1.py` 的求解**沒有**包 `systemd-run`／`MemoryMax`；`fidelity_p1.py` 預設 `--workers 6`，`fidelity_run.sh` 以 `xargs -P 4` 跑鏈、設計點另有 worker，超過 4 個工作程序的上限。核心日誌有兩次 **global（非 memcg）** OOM 擊殺 python3：2026-10-15 23:28:43（anon-rss 4.9 GB）與 2026-10-16 09:52:44（anon-rss 3.5 GB）。本工作**很可能有貢獻**，但歸因未證實（當時其他程序也在用記憶體）。「重工作皆有上限」一句已移除。腳本已修正（見下）。
2. **質量貼下界。** 見 §1：較可能是模型設定不完整（弱且近共線的槓桿吸收了缺漏的空力、輪胎、高程效應），不是先驗範圍的有利端。
3. **校準中位數是樣本內。** 4.29%（含 0.4–0.6 pp 追蹤損失後約 4.7–4.9%）是在**同樣這 6 條**上擬合並評估的，不是外推。austin（+4.91%）、brandshatch（+5.78%）、catalunya（+5.65%）加上追蹤損失後**很可能超過 6%**。
4. **Leave-one-out 殘差（協定 §4 要求，原稿漏列）。** 只用 `phase1_fit.json` 對應的現有設計點結果（每條賽道的 μ、P、m 單因子二次代理），每次留一條，其餘 5 條以同一目標 J（median|r|² + 0.1·Σ(100Δθ)²）與同一格點重擬合，再預測被留下的那一條；無新求解。腳本 `scripts/fidelity_loo.py`，結果 `reports/realism/phase1_loo.json`。殘差為代理預測、對數百分點、**不含追蹤損失**（再加約 +0.4–0.6 pp）：

| 留出賽道 | K1 LOO 殘差 | K2 LOO 殘差 | （K1 樣本內，代理） |
|---|---|---|---|
| austin | +5.28 | +5.68 | +4.86 |
| brandshatch | +6.11 | +6.57 | +5.67 |
| catalunya | +6.03 | +6.24 | +5.55 |
| sakhir | −1.80 | −1.15 | −1.58 |
| saopaulo | +1.67 | +2.16 | +1.94 |
| spielberg | +3.22 | +3.99 | +3.44 |
| **median｜r｜／max｜r｜** | **4.25／6.11** | **4.83／6.57** | |

   LOO 與樣本內相差不大（K1 中位數 4.25 對 4.2），但每個留出的 θ 取兩種值之一（留 austin/brandshatch/catalunya 時 s_μ=1.0875，其餘 1.1175），表示 θ 由那三條偏慢賽道主導；加上追蹤損失，brandshatch（約 6.5–6.7%）與 catalunya（約 6.4–6.6%）的 LOO 殘差都超過 6%。僅 6 條，LOO 不能取代獨立留存集。
5. **選型規則偏離協定。** `phase1_plan.md`（先校準集中位數，差 <0.3 pp 才看 Silverstone）與協定 §4（「用 Silverstone 殘差在候選解之間挑」）不同：協定由 Silverstone 選。結果不變：Silverstone 上 K1 +4.14% 對 K2 +4.72%，K1 仍勝。偏離屬實，應視為計畫對協定的未核可修改。
6. **留存集重試。** hockenheim、shanghai 的重試改的是求解器設定（迭代數、mu 策略等），不是車輛參數。hockenheim 的 M3p 近收斂（inf_pr 2.0e-6，原始 success=false）被接受為暖啟動；最終求解收斂。shanghai 在所有設定下仍失敗。
7. **8→6／3→2 縮減。** 事前未規定，也未經作者核可。決定於校準殘差出現之前（commit 1ff26771 早於 f66f7598），因此不是看了圈速才挑；但失敗的賽道只在名目（現值）參數下嘗試過，未用校準後參數再試，因此「在校準參數下是否可解」未知。

**腳本修正。** `fidelity_p1.py` 預設 `--workers` 4；`fidelity_run.sh`、`fidelity_chain.sh` 的求解以單一 `systemd-run --user --scope -q -p MemoryMax=12G -p MemorySwapMax=0` 包住（`fidelity_run.sh` 為整條鏈一個 scope），鏈（`xargs -P 4`）與設計點（`--workers 4`）依序執行、不同時，任何時刻並行求解程序 ≤4；`RESUME.md` 改為 ≤4 個工作程序。這些腳本未重跑。

## User decisions (2026-10-16)

- 縮小為 6 條校準 + 2 條留存：「接受 6+2」.
- 下一步：「B：拿掉質量旋鈕」 — fix mass at a sourced value, calibrate only s_mu and s_P.
- 2026-10-16 「照你的建議，0 kg 燃油，先做學生」 → mass fixed at 1388.3 kg (K3@1388.3 = K1, s_mu 1.105, s_P 1.045); v2.2 NOT issued; test tracks not run; vehicle-structure work (elevation/width) deferred to v3.

## K3 candidate: mass fixed, (s_mu, s_P) free (2026-10-16; nothing frozen)

Script `scripts/fidelity_k3.py`, output `phase1_k3.json`. Same surrogate, objective (median^2 + 0.1 * sum of squared % deviations), grids (s_mu step 0.0025 on [1,1.15], s_P step 0.00125 on [1,1.075]) and LOO procedure as K1/K2; no new solves. The mass-penalty term is a constant for fixed mass, so it does not change the argmin. 1408.3 kg is evaluated at mass scale 0.98483 on the quadratic mass fit (its measured point m985 is 1409.2 kg, so this is a 1 kg interpolation).

**Silverstone and holdout numbers are surrogate transfers, not solves.** Those tracks have no design-point sweeps, only one solve at K1 (silverstone also K0/K2). The prediction is that K1 solve plus the calibration-pooled mean sensitivity change from K1 to the candidate. Check on silverstone's real K0->K1 and K0->K2 solves: pooled error +0.27 and +0.24 pp. **Hockenheim and sepang were already viewed (phase1.md section 2); their K3 numbers are descriptive and are NOT a blind test.**

| candidate | mass kg | s_mu | s_P | in-sample median / max (pp) | LOO median / max (pp) | silverstone (pp) | hockenheim / sepang (pp, surrogate) |
|---|---|---|---|---|---|---|---|
| K1 | 1388.3 (scale 0.9708, at mass lower bound) | 1.105 | 1.045 | 4.15 / 5.67 | 4.25 / 6.11 | +4.14 | +5.37 / +0.62 |
| K2 | 1430.0 | 1.12 | 1.000 (at lower bound) | 4.79 / 6.23 | 4.83 / 6.57 | +4.69 | +5.93 / +1.17 |
| K3@1388.3 | 1388.3 | 1.105 | 1.045 | 4.15 / 5.67 | 4.25 / 6.11 | +4.14 | +5.37 / +0.62 |
| K3@1408.3 | 1408.3 | 1.107 | 1.046 | 4.32 / 5.85 | 4.39 / 6.22 | +4.30 | +5.53 / +0.78 |
| K3@1430.0 | 1430.0 | 1.112 | 1.047 | 4.45 / 5.99 | 4.51 / 6.35 | +4.42 | +5.65 / +0.89 |

In-sample per-track residuals (pp; austin, brandshatch, catalunya, sakhir, saopaulo, spielberg):
K3@1388.3: +4.86, +5.67, +5.55, -1.58, +1.94, +3.44. K3@1408.3: +5.01, +5.85, +5.68, -1.41, +2.08, +3.62. K3@1430.0: +5.13, +5.99, +5.76, -1.29, +2.18, +3.77.

No fitted s_mu or s_P sits at a grid bound in any K3 fit (s_mu 1.105-1.112 of [1, 1.15]; s_P 1.045-1.047 of [1, 1.075]).

**K3@1388.3 equals K1 exactly** (same s_mu, s_P, residuals, LOO): K1's free mass had already landed on its lower bound 1388.3 kg, so fixing mass there reproduces K1. The mass knob was never doing independent work; "B" at 1388.3 is a relabeling of K1, now with the mass justified as a source value (zero fuel) rather than fitted. Heavier (more sourced-plausible) masses cost about 0.17 pp (1408.3) and 0.30 pp (1430.0) of in-sample median, and the shortfall is absorbed by slightly higher s_mu and s_P. All variants leave a positive bias of about +4 to +6 pp on 5 of 6 tracks (sakhir negative), i.e. the structural gap is not closed by parameters in this range. No variant was frozen.
