# 雜訊與門檻彙整：兩個結果差多少才算真的有差

整理日：2026-11-19。這一頁只彙整既有報告的數字，沒有補跑任何實驗。每個數字後面括號是出處（檔名＋行號）。沒量過的欄位寫「沒有量」，不推算。
這是事後彙整，不是事前建尺。專案沒有 `docs/rulers.md`（已確認不存在），所以「事前宣告決策尺」這一項專案沒有做。
`reports/summary/closure_report.md` 的行號為 2026-11-19 版本；該檔可能還在被修改。

**一句話：** 本專案最像「雜訊」的量，是 V-w8 與 ctrl8 各 3 顆種子的範圍（`reports/follow-up-experiments/compute_r10a.md` L39–L45）。它是 3 顆的 min–max，不是標準差，也沒有跨機偏移或組間 sd。多數後續實驗只有 1 或 2 顆種子，所以大多數「持平」「無效」的結論，只能排除大效應。

## 1. 有哪幾把尺，各量什麼母體

| 尺 | 量什麼 | 對誰 | 是不是正式評分 | 出處 |
|---|---|---|---|---|
| A. 驗證組行程內量測 | 學生在 21 條賽道（驗證 4 + teacher8 + unseen9）上，2 圈 lap2 有效與否，以及有效格對 B 的差距 | 學生（歷次實驗） | **不是**。檔頭寫「NOT a harness score」，且拒絕測試賽道 | `studies/rg2_eval/eval_students.py` L1–L5；`reports/follow-up-experiments/compute_r10a.md` L8 |
| B. 測試組正式評分 | harness 官方模式，凍結尺 v2.1，4 條測試賽道的標準 lap2（無擾動）有效與否；K=10 擾動與耐打只作資訊 | 只有 V-w8 單獨 seed 0，只評一次 | 是（官方模式，評測次數 1/3） | `reports/final-test/test_eval_final_prereg.md` L8–L9、L11–L16；`reports/final-test/test_eval_final.md` L9–L10、L17–L26 |
| C. 對真實 GT3 圈速的校準比較 | B（專精方法）的 OCP 預測圈速對真人排位圈速的差距；是尺的擬真度，不是學生的成績 | 車輛模型參數 | 不是學生評分 | `reports/realism/phase1.md` L3、L16–L31 |
| D. 尺本身的容差（G-CAL） | 評分器自己的數值誤差與牆鐘誤差 | 評分器 | 不是成績 | `reports/ruler-v2/gcal_v2.md` L29–L71；`reports/ruler-v2/gcal_v2_1_walltime.md` L5–L11 |

**哪一把做決定：** 歷次「學生有沒有進步」的事前判準，用的都是 A（例如 `report/compute_progress.md` L29，以及 `reports/follow-up-experiments/compute_d2_tracks.md` L5 與 `reports/follow-up-experiments/compute_e_cheap_criteria.md` L17–L29 所指的判準），因為 B 只允許評一次、「不用於任何選擇或調參」（`reports/final-test/test_eval_final_prereg.md` L16）。B 只用來判定目標 (a)（4 條都有效且每條 ≤5%，`reports/final-test/test_eval_final_prereg.md` L14）。我沒有找到一份文件在事前明文寫「決策尺是 A」，這是從判準檔的用法讀出來的。

**A 與 B 沒有做過對照。** 同一個檢查點（V-w8 seed 0）兩把尺都量過，但賽道不重疊：A 拒絕測試賽道，B 只跑測試賽道（`studies/rg2_eval/eval_students.py` L1–L3；`reports/final-test/test_eval_final_prereg.md` L8）。我讀的來源中沒有同一學生、同一賽道上的行程內對 harness 並排。兩者的「有效」「B」定義也不同：A 的 B 是 v2.1 尺評的 val_B，B 的 B4 是 v2.0 尺評的專精值（`.scratch/scan_20261118/03_claims.md` L55、L98、L215–L217）。所以「驗證 2/4、unseen 0/9、測試 0/4」不能當成同一量測的三個點（`reports/summary/closure_report.md` L145 把它們並列為一條事實序列）。

## 2. 切分與有效 N

| 組 | 賽道 | 條數 | 出處 |
|---|---|---|---|
| 測試 | suzuka、monza、budapest、spa | 4 | `docs/SDD_v2.md` L927–L930 |
| 驗證 | ims、norisring、silverstone、moscowraceway | 4 | `docs/SDD_v2.md` L932 |
| 訓練 | austin、brandshatch、catalunya、hockenheim、melbourne、mexicocity、montreal、nuerburgring、oschersleben、sakhir、saopaulo、sepang、shanghai、sochi、spielberg、yasmarina、zandvoort | 17 | `docs/SDD_v2.md` L933 |

- 訓練 17 條在學生評測裡再分成 teacher8（訓練過的 8 條）與 unseen9（其餘 9 條，沒進訓練回合也沒用於選檢查點，讀碼所得，未逐回合稽核）（`reports/summary/closure_report.md` L95）。所以學生評測的有效 N 是：teacher8 = 8、unseen9 = 9、val4 = 4、測試 = 4。
- **有效 N 的單位是賽道數**，不是圈數，也不是擾動次數。測試組 K=10 擾動共 1120 個 run，但它們來自同一個確定性策略、4 條賽道，不是 1120 個獨立樣本（`reports/final-test/test_eval_final.md` L25；獨立性問題見 `.scratch/scan_20261118/03_claims.md` L5 的 L5 條）。
- 有效 N 以外的量（組間 sd、逐賽道差異的分布）：**沒有量**。

## 3. seed 間的變異（最重要）

3 顆種子（seed 0、1、2）的 V-w8 與 ctrl8，同一套評測（21 賽道，單獨與加 shield）（`reports/follow-up-experiments/compute_r10a.md` L7–L8）。**這是 3 顆的範圍（max−min），不是標準差。** 單獨模式與加 shield 模式的範圍不同，分開看。

**單獨模式（目標 (a) 看的模式）**（`reports/follow-up-experiments/compute_r10a.md` L14–L21、L39–L43）

| 組 | V-w8 三顆 | 範圍 | ctrl8 三顆 | 範圍 |
|---|---|---|---|---|
| teacher8（/8） | 6, 6, 6 | 0 條 | 5, 6, 6 | 1 條 |
| unseen9（/9） | 0, 0, 0 | 0 條（沒有鑑別力） | 0, 0, 0 | 0 條 |
| val4（/4） | 2, 2, 2 | 0 條 | 1, 1, 1 | 0 條 |

- 但「有效的是哪幾條」會換：V-w8 的 val4 有效格是 ims＋norisring、ims＋silverstone、ims＋norisring；ctrl8 只有一條，依序是 norisring、ims、norisring（`reports/follow-up-experiments/compute_r10a.md` L41、L25–L32）。
- val4 有效格對 B 的差距：V-w8 的 ims 為 +4.3%、+6.1%、+6.9%，範圍 2.6 個百分點；norisring 只有兩顆有效（+5.8%、+6.8%）。ctrl8 為 +12.2% 到 +16.0%，但是三個不同賽道的點，不能當同一格比（`reports/follow-up-experiments/compute_r10a.md` L42）。
- 這些差距是行程內量測，val4 又用來選檢查點，所以是上界（`reports/follow-up-experiments/compute_r10a.md` L3）。

**加 shield 模式**（`reports/follow-up-experiments/compute_r10a.md` L39–L40、L43）

| 組 | V-w8 三顆 | 範圍 | ctrl8 三顆 | 範圍 |
|---|---|---|---|---|
| teacher8（/8） | 7 到 8 | ≤1 條 | 8 | ≤1 條 |
| unseen9（/9） | 6, 7, 8 | 2 條 | 7, 8, 9 | 2 條 |
| val4（/4） | 4, 4, 4 | 0 條（四條全有效，沒有鑑別力） | 4, 4, 4 | 0 條 |

- val4 加 shield 的差距，同一格跨種子範圍約 1.5 到 5.3 個百分點（norisring V-w8 +27.5% 到 +32.3% 最大）（`reports/follow-up-experiments/compute_r10a.md` L43）。
- 注意：seed 1、2 的 alone 與 shield 檢查點是同一個，兩欄相同；seed 0 兩者不同（`reports/follow-up-experiments/compute_r10a.md` L10）。

**R10a 自己的讀法**（`reports/follow-up-experiments/compute_r10a.md` L48–L50，標明為推論，未直接驗證）：單種子下差 ≤1 條在雜訊內；差 ≥2 條且三顆同向才有訊號；要宣稱改善，差距至少要 ≥3 個百分點才在雜訊之上。V-w8 對 ctrl8 的 val4 單獨 2/2/2 對 1/1/1，是這批資料裡唯一看起來穩定的差，但只差 1 條、n=3，不是檢定（L48）。

## 4. 門檻：專案實際用過哪些規則

注意「事前」指判準 commit 在該實驗結果之前（各報告自述，時間戳證據見 `.scratch/scan_20261118/03_claims.md` L162–L170 的 M4，部分只能證明間隔很短）。

| 規則 | 內容 | 訂的時間 | 出處 |
|---|---|---|---|
| R10a 判讀規則 | 以後「差 ≤ 種子範圍」一律算雜訊；V-w8 的 val4 落差 ≥2 條或 teacher8 落差 ≥3 條，視為 6/8、2/4 不可重現 | 事前（2026-10-20，R10a 開跑前） | `report/compute_progress.md` L5–L9；結果「未觸發」見 `reports/follow-up-experiments/compute_r10a.md` L53 |
| R10a 結果後的讀法 | 差 ≤1 條在雜訊內；≥2 條且三顆同向才有訊號；改善 ≥3 個百分點 | 事後（看過三顆結果） | `reports/follow-up-experiments/compute_r10a.md` L48–L50 |
| R10b／R10c「進步」「退步」 | 進步 = val4 單獨 ≥3/4，或 unseen9 單獨 ≥2/9，或 val4 有效格平均差距 <4.3%；退步 = teacher8 單獨 ≤4/8 或 val4 單獨 ≤1/4 | R10a 之後、R10b／c 開跑前（4.3% 是三顆 V-w8 的最小值，來自看過的結果） | `report/compute_progress.md` L27–L29；`reports/follow-up-experiments/compute_r10b.md` L18–L19 |
| R10c 降級 | 「進步」改標「未確認」：單一條件、單 seed、val4 兼選檢查點、有效格平均差距 8.9% 比 V-w8 差 | 事後（白方審查，2026-10-24） | `reports/follow-up-experiments/compute_r10c.md` L30–L31 |
| D2 賽道數 | S(n) = val4 單獨 + unseen9 單獨的兩 seed 平均；要求 S(60) ≤ S(120) ≤ S(234) 且 S(234) − S(60) ≥ 2 | 事前 | `report/compute_progress.md` L105–L107；`reports/follow-up-experiments/compute_d2_tracks.md` L5 |
| E0 動作飽和 | 出軌位置至少一半的出軌前 150 m 飽和比例 ≥ 3 倍全圈平均且 ≥20% | 事前（`f0615517`） | `reports/follow-up-experiments/compute_e_cheap_criteria.md` L13；`reports/follow-up-experiments/compute_e1_overfit.md` L2 |
| E1 | 兩 seed 的 teacher8 單獨平均 ≥7.5/8，否則判「訓練賽道都學不好」 | 事前 | `reports/follow-up-experiments/compute_e_cheap_criteria.md` L19 |
| E2 | (val4 + teacher8) 單獨兩 seed 平均要比 V-w8 高 ≥2；且 shield 欄各項不低於 V-w8 超過 1 | 事前 | `reports/follow-up-experiments/compute_e_cheap_criteria.md` L28–L29 |
| 目標 (a) | 4 條都有效且每條 gap ≤5% | 事前 | `reports/final-test/test_eval_final_prereg.md` L14 |
| 結案報告的完成條件 | 「差超出種子雜訊（>2 條）」；「差 ≤2 條的比較不算效果」 | R10a 之後、早於結案（2026-10-24，commit `9a807538`；結案 2026-10-30 沿用） | `report/compute_progress.md` L63；結案沿用於 `reports/summary/closure_report.md` L99、L126、L160 |
| 擬真度 Phase 1 | 校準集中位數 ≤5% 且每條 ≤6% | 協定寫定，但校準集由 8 縮為 6、留存由 3 縮為 2，縮減事前未規定 | `reports/realism/phase1.md` L33、L54；`reports/summary/closure_report.md` L38 |

**不同報告的說法不一致，並列如下，我不自己挑：**

1. 種子雜訊的量級。R10a 原文：單獨模式範圍 0 到 1 條，2 條只出現在加 shield 的 unseen9（`reports/follow-up-experiments/compute_r10a.md` L39–L40）。`compute_progress.md`、結案、D2、E2 寫成「有效數範圍 0–2 條」（`report/compute_progress.md` L24、L63；`reports/summary/closure_report.md` L99、L126；`reports/follow-up-experiments/compute_d2_tracks.md` L29；`reports/follow-up-experiments/compute_e_cheap_criteria.md` L31）。這把單獨與加 shield 混在一起（`.scratch/scan_20261118/03_claims.md` M3，L138–L146）。
2. 多大的差才算有訊號。R10a 是「≥2 條且三顆同向」（`reports/follow-up-experiments/compute_r10a.md` L48）；結案是「>2 條」（`reports/summary/closure_report.md` L160）；`compute_progress.md` 說 2 seed 的最小可偵測差約 3（L119）；E2 說 2 seed 解析度約 ±2（`reports/follow-up-experiments/compute_e2_slowweight.md` L21）。
3. 驗證組「最好」到底幾條。結案 L16 寫「最好只有 2/4」，但同一份 L131 寫 R10c 3/4（已降級為未確認），D2 的 120 條 seed 1 也是 3/4（`reports/follow-up-experiments/compute_d2_tracks.md` L16）。
4. 結案把 ims 當「最好格」，但這不是事前指定的格；V-w8 三顆的有效格組成會換（`reports/follow-up-experiments/compute_r10a.md` L41；`.scratch/scan_20261118/03_claims.md` L128–L136）。

## 5. 解析度

有效賽道數的最小刻度是 1 條。下表是由各組條數直接除出來的，不是報告給的量：

| 組 | N | 1 條 = |
|---|---|---|
| 測試 | 4 | 25 個百分點 |
| 驗證 val4 | 4 | 25 個百分點 |
| teacher8 | 8 | 12.5 個百分點 |
| unseen9 | 9 | 約 11.1 個百分點 |

白話：val4 與測試組的有效數只能是 0、1、2、3、4 五個值，差 1 條就是 25 個百分點，粗到幾乎不能分辨「小改進」。而專案實測的種子範圍（單獨模式 0 到 1 條）已經是這個刻度的 1 倍以內，所以在單獨模式下，val4 只能看出「差 2 條以上」。對 B 的差距（百分比）是連續量，但只對有效格存在，每顆種子只有 1 到 2 格，且有效的賽道會換（`reports/follow-up-experiments/compute_r10a.md` L25–L32、L41）。D2 報告也寫：unseen9 單獨幾乎恆為 0/9，沒有鑑別力，S 實際由 val4 的 0 到 4 決定，每格只有 2 顆種子（`reports/follow-up-experiments/compute_d2_tracks.md` L34）。

## 6. 跨機偏移

**量過的：v3（3D 尺）的兩機比對**，本機 Ryzen 7 7800X3D 對遠端機器 Xeon Gold 6242（`reports/ruler-v3/v3_p8_report.md` L34–L40）：
- C 級平路：v2、v3 flat、v3 default 的完整 log 雜湊相同（各機內部成立）（L36）。
- A 級參考圈 lap2（zandvoort、silverstone、austin）兩機逐位元相同（L37）。
- 完整 log 的位元組在兩機不同：ims 的 7466×29 個 float64 只有 3 個元素差 1 ULP（2.2e-16），原因是 CPU 不同。結論：位元相同的宣告只對記錄環境成立，學校只做同機比較（L38）。
- 學校的 `V2-T/D/P` 誤差 E 在 `NUMBA_NUM_THREADS` 1 與 4 之下逐值相同（L40）；本機的 G-CAL 同樣量到執行緒 1 與 4 逐行相同（`reports/ruler-v2/gcal_v2.md` L31）。這是執行緒數，不是跨機。

**沒有量的：**
- v2 尺的跨機：我讀的來源中沒有。v2.1 的牆鐘類容差在凍結檔中註明「未於專用主機量測」（`report/freeze_record_v2.txt` L4）。
- 學生成績（A 或 B）的跨機偏移：沒有量。R10a 只記了各次的牆鐘與記憶體，沒有記機器（`reports/follow-up-experiments/compute_r10a.md` L9）。
- 跨機偏移相對於學生成績雜訊的大小：沒有量。

## 7. 尺本身的容差（只列最重要幾項，完整見原檔）

評分器的物理誤差是確定性的，不受負載影響；牆鐘類才受負載影響（`reports/ruler-v2/gcal_v2.md` L16）。規則：新值 = min(暫定值, max(ceil125(k·E), FLOOR))，E 取所有測點最大值（`reports/ruler-v2/gcal_v2.md` L31）。

| 項目 | 實測 | 對暫定值 | 出處 |
|---|---|---|---|
| TOL-T1（單點速度） | E = 6.58e-13 | 暫定 1e-6，餘裕極大 | `reports/ruler-v2/gcal_v2.md` L35 |
| TOL-T3C | E = 1.20e-03；4E 只比 5e-3 低 3.7% | 通過，餘裕薄 | `reports/ruler-v2/gcal_v2.md` L41 |
| V2-T3e／TOL-T3C | E = 2.55e-03；ceil125(4E)=2e-2 > 5e-3 | 紅燈，餘裕 1.96 倍 | `reports/ruler-v2/gcal_v2.md` L42 |
| TOL-P6 | 10E 只比 2e-4 低 0.5% | 通過，餘裕最薄之一 | `reports/ruler-v2/gcal_v2.md` L55 |
| THR-SIG（簽章誤報） | 8232 個產物零誤報，最高 NCC 0.739，距 0.75 只有 0.011 | 餘裕薄，且隨種子增加逼近 | `reports/ruler-v2/gcal_v2.md` L26、L82、L84 |
| TOL-R-EPS | E = 0.02444 s（suzuka） | 0.05，餘裕 2.05 倍 | `reports/ruler-v2/gcal_v2.md` L68 |

**牆鐘容差**：量測在非空閒主機上（load 約 4 到 6，數值偏保守）（`reports/ruler-v2/gcal_v2_1_walltime.md` L3）。實測：單圈 t_v2 0.2205 s、比值 1.83、閉迴路 W_v2 1.927 s、冷啟動 1.55 s；公式值 0.4 s／3.0／5 s／10 s（未套用）（`reports/ruler-v2/gcal_v2_1_walltime.md` L7–L10）。凍結值為 0.5／4.0／10／20（`report/freeze_record_v2.txt` L4；`reports/summary/closure_report.md` L27），比公式值鬆。我讀的檔案沒有寫為何不採公式值。v3 的 TOL-S-ABS 在主機 load 10 到 12 下 M = 0.337 s，規則值 0.6 大於現值 0.5，記為紅燈；修正輪依事前登錄條件（M ≤ 0.3333）重量後過關，值不動（`reports/ruler-v3/v3_p8_tol_s_abs_prereg.md` L3、L9；`reports/summary/closure_report.md` L71）。重量的 M 值本頁沒有引用。

## 8. 使用限制

- **驗證組兼作選檢查點**：`--select alone` 在 val4 四條上選檢查點，所以 val4 的數字只能當上界（`reports/follow-up-experiments/compute_r10a.md` L3）。
- **驗證組被用過幾次：沒有報告給累計數。** 每次訓練的 val_used 是 9 次評估、108 次跑（`reports/follow-up-experiments/compute_r10a.md` L3；`reports/follow-up-experiments/compute_r10b.md` L6；`reports/follow-up-experiments/compute_r10c.md` L6）。R-G 的 val_used 是 116（`reports/student/rg_v2.md` L12），結案把「R-G 的 116 次怎麼算」列為作者尚未裁示（`reports/summary/closure_report.md` L167）。2026-11-18 掃描自己的估算是至少 24 次訓練、至少 216 次選型評估（`.scratch/scan_20261118/03_claims.md` L128–L131、L229；這是掃描的推算，不是報告的量測）。SDD 的上限是「訓練迭代上限（例如 200 次選型評估）」自我約束（`docs/SDD_v2_RG.md` L96）。
- **測試組的使用次數有硬上限**：`THR-EVAL-CAP = 3`，按方法名稱累計（`docs/SDD_v2.md` L1317）；Gw8_alone 用了 1/3（`reports/final-test/test_eval_final.md` L10）。驗證組沒有同類的硬上限，只記錄 `val_used`（`docs/SDD_v2.md` L1083）。
- **測試組不是全新留存**：更早已被舊方法 R-G 評過（`reports/summary/closure_report.md` L120）。
- **種子數**：V-w8 驗證 3 顆；測試 1 顆（seed 0）（`reports/summary/closure_report.md` L90、L150）；R10b、R10c 1 顆（`reports/follow-up-experiments/compute_r10c.md` L3）；D2、E1、E2 各 2 顆（`reports/follow-up-experiments/compute_d2_tracks.md` L8；`reports/follow-up-experiments/compute_e1_overfit.md` L5；`reports/follow-up-experiments/compute_e2_slowweight.md` L5）；D1、E0 用 V-w8 seed 0（`reports/follow-up-experiments/compute_e_cheap_criteria.md` L6；`reports/summary/closure_report.md` L133）。結案自己的通用限制句是「單 seed 或 2 seed，val4 兼作選檢查點，種子雜訊 0–2 條。『排除』只指排除大效應」（`reports/summary/closure_report.md` L126）。
- **R10a 之後訂的門檻看過結果**：R10b／c 的 4.3% 取自三顆 V-w8 的最小值（`report/compute_progress.md` L29）。

## 9. 沒有量的

照 ml-rulers 的完成條件逐項核對：

1. 每把尺的「事前宣告決策尺」：沒有做（沒有 `docs/rulers.md`；只能從判準檔的用法推讀）。
2. seed 的標準差：沒有算。只有 3 顆的範圍，且只有 V-w8 與 ctrl8 兩個設定有 3 顆（`reports/follow-up-experiments/compute_r10a.md` L39–L45）。
3. 組間（賽道間）sd：沒有量。
4. 跨機偏移：v3 有量（第 6 節）；v2 沒有量；學生成績沒有量。
5. 門檻 = 2 × sd：沒有按這條算。專案用的是 3 顆範圍與各自訂的規則（第 4 節），且彼此不一致。
6. 最笨 baseline 的數字：本專案沒有一份來源把它集中列在尺的欄位裡。ctrl8 是對照組，但它的角色與定義我沒有讀到，不在此當 baseline 引用。
7. 行程內量測（A）對 harness（B）的並排或校準：沒有做（第 1 節）。
8. 測試組的種子雜訊：沒有量（只有 1 顆、1 次）（`reports/summary/closure_report.md` L150）。
9. 驗證組累計使用次數：沒有報告給數字（第 8 節）。
10. 每個新條件「先 1 seed 初篩、超門檻再補 seed」的規則與 seed 下限：沒有寫成規則；實際上 R10c 被降級後作者決定不補 seed（`reports/follow-up-experiments/compute_r10c.md` L31）。
11. 擬真度（尺 C）的雜訊：真人單圈不確定度約 ±1%（`reports/realism/phase1.md` L50）有寫，但校準的重複量測、跨機偏移：沒有量；留存集只有 2 條（`reports/realism/phase1.md` L33）。
12. 實驗之間逐樣本（逐賽道）變化分布：只有 R10a 列了逐格差距，其他報告多只報有效數。
