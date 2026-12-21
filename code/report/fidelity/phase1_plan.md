# Phase 1 執行計畫（預先註冊；在任何帶參數擾動的求解之前寫定並雜湊）

2026-10-15。依 `calibration_protocol.md`（含 §8 修訂）。本檔只補協定沒寫死的實作細節；不改協定的任何規則。

## 資料與模型
- 校準集 8：austin、brandshatch、catalunya、nuerburgring、sakhir、saopaulo、spielberg、yasmarina。驗證（只做選型）：silverstone。留存集 3（hockenheim、sepang、shanghai）：**參數凍結前不求解、不讀圈速檔**。測試組不碰。
- 預測圈速 T_i = B 的 OCP 計畫圈速（R-B2 的 W3 追蹤計畫設定：margin 0.3 m、滑移角上限 0.10/0.09、q_max 0.95、reg 1e-2、含 LSD，`dev_chain.sh` 流程從頭解，ds=3 m）。追蹤損失：校準賽道沒有實測 → 協定規定用 0，並揭露：這使預測圈速比實際追蹤後的 B 快約 0.4%–0.6%（該範圍來自 R-B2 在測試組的實測，已在協定 §6 揭露為污染來源），校準因此會偏向「略少的抓地」，驗收時 B 約多 0.5 個百分點。
- 參數覆寫：只經環境變數 `B_STUDY_PARAM_JSON`（`studies/B_study/common.py:load` 的記憶體內覆寫）；`params_v2/` 與 `ruler_v2/` 從未被寫入或修改。

## 自由度（乘數，範圍已核可，不放寬）
θ = (s_μ, s_P, s_m)：s_μ ∈ [1.00, 1.15]（mu0_f、mu0_r 同乘）；s_P ∈ [1.000, 1.075]（torque_curve 同乘）；s_m ∈ [1388.3/1430.0 = 0.970839, 1.000]（m 與 Iz 同比）。

## 設計點（每條校準賽道各解一次，暖啟動自該賽道的基準 W3 解，必要時同倫分步）
base；s_μ ∈ {1.05, 1.10, 1.15}；s_P ∈ {1.0375, 1.075}；s_m ∈ {0.985420, 0.970839}；角點 C1=(1.15,1.075,0.970839)；中點 C2=(1.075,1.0375,0.985420)。

## 擬合與目標
- 每條賽道：ln T_i(θ) = a_i + f_μ(s_μ) + f_P(s_P) + f_m(s_m)，各 f 為過設計點的二次（s_μ 用含 base 的 4 點最小平方二次；其餘三點二次）。以 C1、C2 的實解檢驗可加性，報告誤差。
- 殘差 r_i = 100·ln(T_i / T_real,i)（百分點；T_real 取 `calibration_laps.csv`）。
- 目標 J(θ) = [median_i |r_i|]² + λ·Σ_j (100(θ_j−1))²，λ = 0.1（協定 §4）；θ 限制於上述範圍（有界最佳化，格點＋局部精修）。
- 候選（在看到任何結果前寫定）：K0 = 現值 (1,1,1)；K1 = J 的最小者（三個自由度）；K2 = 只動 s_μ（s_P=s_m=1）的 J 最小者。
- 驗證與選型：對每個候選以真實 OCP 求解 8 條校準賽道與 Silverstone；**選型規則：校準集 median|r| 最小者，若兩者差 <0.3 pp 則選 Silverstone |r| 較小者**；Silverstone 不進 J。停止：只做上述一輪（不迭代第二輪）。
- 留存集：選定 θ 寫入 `report/fidelity/frozen_params_p1.json` 並雜湊後，才對 hockenheim、sepang、shanghai 各解一次（冷鏈 dev_chain 流程，以凍結 θ 的覆寫），報告對真人圈速的殘差；不得據此改 θ。
- 貼邊界：任何 θ_j 與其邊界差 <0.5% 的相對範圍寬度即標「貼邊界」；不得放寬。
- 報告 `report/fidelity/phase1.md`：參數、9＋3 殘差、Silverstone、敏感度（設計點）、殘差分析。
