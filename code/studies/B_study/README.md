# B_study -- 方法 B（最短時間 OCP）移植到 v2 四輪車，R-B1

**專精研究，不排名**（作者 2026-10-08 決定；規格見 `docs/SDD_v2_RB.md` §11）。不走 `train_audited`、不進任何排行榜、不寫 `eval_log.jsonl`、不用 `--official`；本階段完全沒有呼叫評分。
**以下所有圈速都是 OCP 的「預測」（推論），不是尺的實測。** 尺的實測追蹤圈速屬 R-B2。

## 內容
- `common.py` 載入尺（唯讀 import `ruler_v2`）、檔位包絡、極速；`ocp_v2.py` 求解器；`initguess.py` 初始猜測；`run.py` 單次求解；`checks.py` 合理性檢查；`replay.py` 開環回放；`finalize.py` / `summarize.py` / `report.py` 後處理。
- 結果：`results_v2/studies/B_study/r_b1/`：`results_table.md`（總表）、`<track>/stages_<track>.md`（全部求解紀錄）、`<track>/<tag>.{npz,json,traj.csv,png,summary.json,replay_*.csv}`、`top_speed.json`。
- 重現（CPU，單執行緒）：`CUDA_VISIBLE_DEVICES= .venv/bin/python -m studies.B_study.run --track suzuka --model M3 --ds 5 --margin 0.5 --project`，之後依 `stages_*.md` 的 warm start 順序；`finalize --track T --tag TAG`。

## 方法
弧長域週期多重射擊，每區間 1 步 RK4，狀態 `[n, xi, vx, vy, r, delta, Fx]`，控制 `(d delta/dt, d Fx/dt)`，`a_x`、`a_y` 為節點代數變數（等式約束），CasADi SX + IPOPT（MUMPS，單執行緒）。
- **M3（冒煙）**：單軌，只有縱向載重轉移。**M1**：四輪，逐輪 `Fz`（縱向＋側向轉移，含 `h_rf, h_rr, rho_f`）、逐輪 `mu_w(Fz)`、逐輪滑移角、摩擦橢圓、煞車分配、平滑 LSD。方程式逐式對照 `ruler_v2/vehicle.py`。
- **檔位（D-5）**：不進 NLP。`Fx <= F_env(vx)`，`F_env` 為每個車速取最佳檔、`omega_e <= 0.99 omega_max` 的包絡（用尺自己的 `f_eng`），再於每個升檔車速扣一個高斯凹陷，使速度損失等於 `a * t_shift`（近似）。
- **約束**：賽道邊距 0.2 m（尺只要求 0.05 m）、逐輪 `|Fx_w/lim_w| <= 0.99`、`Fz_w >= 150 N`（取代尺的抬輪夾限）、滑移角上限前 0.12／後 0.11 rad（略低於 MF 峰值，v1 B 同樣取 0.105–0.11）、速率上限 0.9 倍。
- **與尺的差異（皆為近似）**：LSD 的 `min()` 改 softmin，逐輪牽引上限改成約束 `q<=0.99`，比尺保守（尺會把飽和輪的力轉給另一輪），所以 LSD 版 `T_ocp` 偏高估；`a_x/a_y` 取節點值而非上一步值；一步 RK4／3 m；換檔損失為折算。
- **初始猜測（專精研究才允許）**：在**目標賽道**上用尺的 `Simulator` 跑參考控制器取第 2 圈（`initguess.py`），再投影到射擊等式（`--project`，Monza/Spa 需要）。通才方法不得如此做（`SDD_v2 §6.2` 第 3 點）。
- **求解流程**：M3 → M1（無側向轉移、LSD 關）→ 側向轉移係數 0.3…1.0 的同倫 → LSD 係數 0.25…1.0 的同倫 → 網格 3 m、邊距 0.3 → 0.2、收緊滑移角。同倫階段的中間係數是人工的，不當結果。`mu_init = 1e-3` 是暖啟動收斂的關鍵（預設 0.1 會發散）。
- 一個 bug 紀錄：初始猜測的 `theta` 插值曾跨 ±π 出錯，已改用 `unwrap`；sakhir 的 `M3_ds5_m0.5*` 是修正前產生的（僅作暖啟動）。

## 結果（總表見 `results_table.md`；預測圈速，ds 3 m、邊距 0.2 m）
| 賽道 | M1＋LSD [s] | M1 無 LSD [s] | 最終階段求解／全部求解牆鐘 | 狀態 |
|---|---|---|---|---|
| suzuka | **126.841** | 125.584 | 195 s（164 iters）／約 6600 s | Solve_Succeeded |
| monza | 113.666 | 112.845 | 191 s／5678 s | Solve_Succeeded |
| spa | 147.244 | 146.016 | 165 s／5790 s | Solve_Succeeded |
| budapest | 未收斂（LSD 同倫發散） | 109.799 | 89 s／5143 s | 無 LSD 版 Solve_Succeeded |
| sakhir（開發） | 未做最終 | 121.340 | 133 s／4750 s | Solve_Succeeded |

牆鐘是在機器負載約 97 時量得，偏高。Suzuka 同倫（ds 5 m、邊距 0.5 m）：M3 122.648；側向轉移 0→1 約 +2.8 s；LSD 0→1 約 +1.1 s（推論：LSD 效應偏大是因為上述保守處理）。
比較：參考控制器 Suzuka 176.268 s（OCP 預測快 49.4 s，推論，尚無實測）；v1 B 的 121.833 s 是單軌車，**不可直接比**（v2 車含載重轉移、換檔、LSD，預測慢約 5 s）。

## 合理性檢查（Suzuka、M1＋LSD；其他賽道見各自 `summary.json`）
- 各輪載重最小 765 N（>0）；橢圓使用率最大 0.9999（<=1）；`|Fx_w|/lim` 最大 0.990。
- 以尺的 `wheel_state`／`derivs` 在每個節點重算：`vy_dot` rms 1.7e-3、`r_dot` rms 1.6e-3、`a_y` rms 1.7e-3（模型與尺同形；無 LSD 版因尺有 LSD 而差 0.3–0.5，符合預期）。
- 極速：參數算 78.450 m/s＝OCP 模型 78.450＝尺直線全油門模擬 78.450 m/s（`top_speed.json`）；Suzuka 解的最高速 71.0（0.905 倍，主直線不夠長），Monza 0.956、Spa 0.951。
- `Fx_cmd` 最多超過 `F_eng` 0.25%（包絡平滑造成）。

## 開環回放預檢（公開介面、非評分，不是成績）
把 OCP 的 `delta(t), Fx(t)`＋最佳檔位排程餵給 `Simulator`，起始只能用 `n_start`、`v0_delta`、`gear0`；指令限速 95%。`time`＝依時間索引，`arc`＝依量到的 s 索引（含位置回饋），`+align`＝前 0.3 s 加微小轉向補償初始航向（尺固定從 xi=0 出發，OCP 的 xi(0)≈-0.003 rad，標記為非純開環）。
Suzuka（M1＋LSD）：純開環只撐 71 m（1.2 s，邊距 0.2 m 被初始航向誤差吃光而出界）；加對準後撐 481 m（7.5 s，約 8% 圈）後出界。其他賽道約 0.2–0.85 km（見 `results_table.md`；Spa 因髮夾打轉 vx<5 終止）。結論（推論）：解貼著 0.2 m 邊距行駛，無回饋不可能跑完一圈，R-B2 必須有回饋。

## 限制與給 R-B2 的建議
- Budapest 的 LSD 同倫在 ds 5 m 階段發散（`stages_budapest.md`），只有無 LSD 結果；LSD 階段每步要 100–800 次迭代，建議步長 ≤0.1 並用 `mu_init=1e-3`。
- LSD 的保守處理使 LSD 版略慢；若要精確，可改為尺的三步 softmin 分配。
- R-B2：時變 LQR（沿 OCP 解線性化）＋邊界防護；用 `time`/`arc` 回放的偏差（`deviation_vs_ocp_at_s`）估計所需增益；邊距 0.2 m 可能需放寬到 0.3 m 以換取追蹤餘裕；換檔需狀態機與合法性過濾（降檔過轉速會令整圈無效）。

# R-B2 追蹤控制器（專精研究，不排名）
**尺實測**的圈速在 `results_v2/studies/B_study/r_b2/comparison.md`；評分輸出在 `results_v2/studies/B_study/r_b2/scores/`（非官方模式、不進任何排行榜、不寫 `eval_log.jsonl`）。

## 內容
- `rb2_plan.py`：OCP 解 -> 沿解線性化（RK4 單步映射，`a_x,a_y` 以殘差式隱式消去）-> 週期 Riccati 得 `K(s)`；另存連續時間 ARE 增益 `Kc`（對照，未採用）。`--warm-npz` 另存暖身圈用的慢速計畫。
- `policy.py`：尺的子程序策略（`python -s -B policy.py --track T`，讀 `plans/<track>.npz`）。時變 LQR（輸入為 d delta/dt、d Fx/dt）、推力回饋非對稱（只准比計畫多用 400 N 摩擦、可減 8000 N）、換檔狀態機（`gear_target` 重複、一次換一檔、降檔前檢查轉速 `<=0.96 omega_max`、換檔後保持 0.35 s、升檔依 OCP 的檔位包絡）、暖身圈速度迴路。
- `mpc.py`：邊界防護線性 MPC（v1 B 的做法）；實作完成並測過，**最終設定關閉**（`guard_on=0`；開關不改變結果，因為失敗模式是打滑而非預測越界）。
- `resolve.sh`、`lsd_chain.sh`、`run.py`（新增 `--qmax --reg-w --out`）：以較大邊距／較小滑移角上限重解 OCP（先無 LSD，再 LSD 係數 0.2…1.0）。`tune.py`、`dev.py`：開發用（行程內 Simulator，不是評分）。
- 計畫產物：`plans/<track>.npz`（Suzuka、Monza、Spa、Budapest、Sakhir）。OCP 解與同倫紀錄：`results_v2/studies/B_study/r_b2/ocp/<track>/`（`W3_*` 快速計畫、`S0_*` 暖身計畫）。

## 關鍵設計與教訓
1. **尺的第 1 圈從 v0=20 m/s 起步**（第 2 圈才計時），而 OCP 是飛行圈。第 1 圈若直接追飛行圈計畫，車速落後計畫 8-16 m/s，在首個髮夾彎打轉。解法（照 v1 B）：第 1 圈追一份**慢速、滑移角上限很小**的 OCP（`S0`：前 0.06／後 0.055 rad、q_max 0.8、邊距 0.5 m；與尺同形，只是更保守，Suzuka 預測 136.3 s），最後 25% 圈用線性混合切到快速計畫；推力用速度迴路（引擎包絡的前饋）。
2. **mu 縮放的計畫不能用**：把摩擦縮到 0.94-0.97 當「抓地力餘裕」，計畫與尺不同形，LQR 追的是尺上不存在的軌跡（車的側滑角比計畫小），反而更差。有效的餘裕是**約束**：邊距 0.3 m、滑移角上限 0.10/0.09（MF 峰值約 0.136/0.126）、q_max 0.95。
3. **正則要加大**：R-B1 的 `reg_w=1e-5` 在煞車區產生約 40 m 週期的轉向擺動（OCP 的人工產物，ay 淨值近 0），無法追蹤；`reg_w=1e-2` 只多 0.04-0.15 s。
4. 煞車時推力回饋不可比計畫多煞（橢圓已貼 0.95，多煞會令後軸打滑）；`fx_more=400 N`。
5. 暖身圈降速（pace 0.9/0.95）反而讓 Monza 失敗，因此暖身圈速度目標取計畫速度本身（加引擎包絡限制加速）。
6. LQR 權重沿用 v1 B 的 `q_sigma/r_sigma`（未調）；對 Sakhir 做了約 200 組隨機權重搜索，沒有一組讓失敗點前移，故不調（誠實揭露：此搜索只用 Sakhir 與該賽道 OCP）。

## 開發過程對測試賽道的使用（揭露）
開發賽道是 Sakhir。但「暖身圈問題」與「滑移角上限 0.10/0.09」是看 Sakhir 與 **Suzuka（首個髮夾彎 686 m 出界）、Monza** 的 in-process 模擬後定的；Spa、Budapest 只在最終設定下跑一次標準評分與擾動。耐打評分（測試組 4 條）是最終設定下各跑一次，沒有據此調整。

## 限制
- **固定計畫，沒有抓地力估計**（D-6 主線 E2 與對照 E1 未實作，也未建立 κ 計畫庫）。耐打弱點在 O1、O4（mu 縮小），預期 E1/E2 能改善（推論）。
- 合法換檔過濾器沒有獨立單元測試（每個 reject 碼一例屬 R-B3）；目前只有「所有評分與 280x4 耐打 run 沒有一次因換檔被 reject」的間接證據（耐打與擾動的無效原因只有 off_track 235 次、vx_below_5 36 次）。
- Spa 標準評分 `min_margin` 只有 0.02 m（OCP 在第一個 LSD 步 `Maximum_Iterations_Exceeded`，inf_pr 2.6e-6，最終 LSD=1.0 步收斂）。

# R-B3 抓地力估計與計畫庫（專精研究，不排名）
結果：`results_v2/studies/B_study/r_b3/comparison.md`（E1／E2／E3／R-B2 並列）、`summary.json`、`scores/`（尺的評分紀錄，非官方模式）、`scores_dev/`（Sakhir、Silverstone 開發／驗證評分）、`test_track_log.txt`（每一次動用成績賽道）。報告：`report/rb3_v2.md`。

## 內容
- `gripest.py`：估計器。每 20 ms 用觀測運動的有限差分算橫向力與橫擺力矩平衡，與標稱四輪模型（`ruler_v2/vehicle.py` 的純 Python 副本，逐輪 Fz、mu(Fz)、MF、摩擦橢圓、引擎＋LSD、煞車分配）比；軸別側向力對該軸 mu 縮放是線性的，所以 `Y_obs-Y_known = kf*Yf + kr*Yr`、`M_obs-M_known = kf*Mf + kr*Mr`，累積成 2x2 正規方程。E1：kf=kr（v1 假設）；E2：(kf, kr) 兩個未知數，加嶺先驗（σ=0.08，朝 (1,1)）處理可辨識性。第 1 圈（不計時）估計。
- `policy.py`（E2，預設）、`policy_e1.py`、`policy_e3.py`、`policy_e0.py`（= R-B2）：模式 E0 固定標稱計畫；E1 單一 κ → 7 條對角計畫（0.90…1.10）線性混合；E2 (kf, kr) → 3x3 計畫（0.90/1.00/1.10）雙線性混合；E3 無估計、單一保守計畫（κ=0.9、邊距 0.5 m、滑移角 0.085/0.075、q_max 0.9）。估計值在第 1 圈 75% 處先選一條暫定計畫做慢速計畫到快速計畫的混合，第 1 圈結束時用整圈估計值重選。
- 第 1 圈縱向限制器（E1／E2／E3）：把指令 Fx 限制在「估計抓地力 × 0.9 × sqrt(1-橫向使用率²)」內（驅動看後軸，煞車看前後軸的小者）。E3 用固定 κ=0.9。
- `rb3_lib.py`、`lib_all.sh`：以每軸 mu 縮放（`ocp_v2.make_dynamics` 的 `mu_scale` 現可為 (前, 後)）重解 OCP（從標稱解暖啟動，失敗則分三步），再算 LQR 增益，存成 `plans_lib/<賽道>/K<kf>_<kr>.npz`（邊距 0.4 m）。`dev_chain.sh`：開發賽道（Silverstone）從頭解 W3／S0 計畫。
- `rb3_dev.py`：行程內開發評估（只允許非成績賽道，程式內檢查）；`rb3_score.sh`：成績賽道評分；`rb3_collect.py`：彙整；`test_gear_filter.py`：換檔合法性單元測試（每個 reject 碼一例＋3 萬筆隨機）。
- 開發賽道：Sakhir（訓練組）與 Silverstone（驗證組）；開發種子 1000–1019、2000–2019、3000–3019（成績評分的種子由尺用 `secrets` 抽，不重疊）。

## 重現（CPU）
`studies/B_study/lib_all.sh <track>`（庫＋E3 計畫）；`CUDA_VISIBLE_DEVICES= .venv/bin/python -B -m studies.B_study.rb3_dev --track sakhir --mode E2`；`studies/B_study/rb3_score.sh E2 suzuka 4`；`python -m studies.B_study.rb3_collect`。

## 已用種子範圍
`uses_offmodel_ranges = true`（耐打範圍公開，計畫庫與限制器依其設計；見 `report/rb3_v2.md` §7 (iii)）。以下是 `ruler_v2.disturb` 取樣器在 Sakhir、Silverstone 行程內評估實際用過的種子（整數閉區間）；成績賽道評分的種子由尺的 `secrets` 抽，不在這些區間。
tuning_seeds: [1000, 1039]
tuning_seeds: [2000, 2019]
tuning_seeds: [3000, 3019]
tuning_seeds: [4000, 4039]
tuning_seeds: [5000, 5019]
tuning_seeds: [6000, 6039]
holdout_seeds: [1000000, 9223372036854775807]
