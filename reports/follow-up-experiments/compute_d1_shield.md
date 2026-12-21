> 紅方審查與重分析（2026-10-24）：見 `compute_progress.md`「D1/D2 紅方審查（10-24）」與 `compute_d1_reanalysis.md`。「0 DRIFT」取決於分類門檻，下文結論請連同該重分析閱讀。

# D1 shield 介入診斷（運算線，branch compute）

測試組（suzuka、monza、spa、budapest）不讀、不評、不上傳。判準在開跑前 commit（`071a963a`，見 `compute_progress.md`「D1 開跑前判準」），結果出來後沒有改。val4 的 checkpoint 是用 val4 選的（偏樂觀），val4 賽道沒有老師計畫，參考線改用 B 組 OCP 計畫（名義計畫，比老師的保守計畫快），所以 val4 的 vx 偏差只看趨勢。尺 integrity：`RULER OK 8e99db80…`。

## 做法
V-w8 seed0 的兩個檢查點（`policy_alone`、`policy_shield`）× teacher8（8 條）與 val4（4 條）× 單獨／加 shield，共 48 個 run（約 2 分鐘 CPU 即跑完，遠低於預估的 2 CPU-h）。自寫逐步記錄的 run（`studies/rg2_diag/d1_shield.py`），**48/48 的有效性與圈時與既有 `eval_w8.json` 完全一致**（先核對才分析）。逐步記錄 s、n、ξ、vx、shield 狀態（student／backup／env 煞車）。分析輸出 `studies/rg2_diag/run/d1_analysis.json`，逐步軌跡在 `.scratch/rg2diag/d1/`（未入 git）。

## 結果 1：單獨出軌（共 10 次；alone 檢查點 4 次，shield 檢查點 6 次）
| 檢查點 | 賽道 | 組 | 出軌 s (m) | 位置 | n 判定 | 出軌前 200 m 的 n 偏差（早→晚） |
|---|---|---|---|---|---|---|
| alone | melbourne | teacher8 | 4189（第 0 圈） | 慢彎前 | MIXED | 0.51→0.12 m（遞減） |
| alone | sakhir | teacher8 | 7399（第 1 圈） | 慢彎 | SUDDEN | 0.32→0.70 |
| alone | silverstone | val4 | 941（第 0 圈） | 慢彎前 | SUDDEN | 0.65→0.65 |
| alone | moscowraceway | val4 | 388（第 0 圈） | 慢彎 | SUDDEN | 0.99→1.49 |
| shield 檢查點 | melbourne、sakhir、sepang、spielberg（teacher8）；silverstone、moscowraceway（val4） | | | 慢彎或慢彎前 | 6 次全 SUDDEN | 早 0.2～1.3 m，晚 0.35～0.92 m |

- **DRIFT 0 次**。10 次中 SUDDEN 9、MIXED 1，沒有任何一次 n 偏差在 200 m 內單調放大 2 倍（Spearman 多半 <0.5）。出軌前 120 m 內 |n−n_ref| 多在 0.3～1.5 m，速度也貼著計畫速度，直到最後 ~20 m 才離線（最後 10 m 的 n 偏差 1.3～2.6 m，moscowraceway alone 8.4 m）。
- **全部 10 次都發生在慢彎（R<50 m）或慢彎前 80 m**（≥60% 且 ≥3 次，符合「一進某類彎就失敗」）。
- **teacher8 是訓練過的賽道**：teacher8 單獨出軌 6 次（alone 檢查點 2 次，4 條不同賽道，melbourne、sakhir、sepang、spielberg），都在慢彎。
- 失敗時機：silverstone、moscowraceway 都在發車圈（第 0 圈）的第一個慢彎；ξ（頭向誤差）的判定與 n 大致相同（SUDDEN 5、MIXED 5，無 DRIFT）。

**Q1 判定（事前規則）**：以 alone 檢查點計，可分類 4 次，DRIFT 0、SUDDEN 3（75%）、慢彎類別 3/3 → **不是閉環漂移為主；形式上落在「突發於某類彎」**（兩個檢查點合併 10 次，結果相同）。
**但是**：「突發於某類彎」不等於「沒見過的賽道」。失敗同樣出現在**訓練過的賽道**（teacher8 的 4 條）。所以事實是「慢彎的局部能力不足」，賽道新舊不是變因（推論：資料中的 teacher8 在訓練時每條賽道被採樣的次數遠多於任何單條輔助賽道，仍然失敗，所以光靠增加賽道條數難以直接修補；這需要 D2 檢驗）。

## 結果 2：shield 的介入（描述）
- 兩個檢查點加起來 492 次介入（alone 檢查點 253：teacher8 159、val4 94；shield 檢查點 239）。**中位數持續 1.8 s、備援走 62～64 m**；備援編號 0（全速備援）佔 94%，其餘為 1、2；沒有任何一次介入是被 run 結束截斷的。
- env 速度包線煞車另有 10200 段，合計約 12.7 km（描述用，這是對 Fx 的部分壓制，不計為介入）。
- **彎型**（事件佔比 ÷ 長度佔比；alone 檢查點）：
  | 類別 | teacher8 事件數（enrichment） | val4 事件數（enrichment） |
  |---|---|---|
  | straight | 27（0.43） | 11（0.26） |
  | approach_slow | 35（1.82） | 16（1.86） |
  | approach_medium | 7（1.32） | 11（3.98） |
  | slow | 65（1.38） | 36（1.72） |
  | medium | 23（1.90） | 9（1.36） |
  | fast / approach_fast | 1／1（0.17／0.16） | 7／4（0.74／1.05） |
  慢彎（含 approach）合計 teacher8 100/159＝63%、val4 52/94＝55%；直線只有 17%／12%。shield 檢查點類似。**介入集中在慢與中速彎及其煞車區，高速彎幾乎不介入。**
- **介入前 200 m 的偏差型態**（介入前 200 m 內沒有備援段、s≥300 m 的 233 次可分類；兩個檢查點合計）：SUDDEN 175（75%）、MIXED 49、DRIFT 9（4%）。介入不是慢慢漂出去才觸發，絕大多數是「沿線走著走著進到一個彎就需要介入」。
- **與單獨首次出軌的位置**：10 次出軌中 5 次，同賽道加 shield 的介入起點在 50 m 內（sakhir 2、silverstone 2、moscowraceway-shield 1）；其他 5 次的最近介入在 77～114 m 外。

## 結論（事實與推論分開）
事實：
1. 閉環漂移（n 逐漸放大）不是主因：10 次單獨出軌 0 次 DRIFT，介入前偏差 4% DRIFT。
2. 出軌／介入都集中在慢彎與其煞車區，且是突發的（出軌前 120 m 還在線上、速度貼計畫）。
3. teacher8（訓練過）也在慢彎出軌（4 條賽道），所以不是「沒見過的賽道」才會失敗。

推論（未直接驗證）：
- 學生在慢彎的入彎／頂點／出彎的決策誤差，是局部能力不足（模型或模仿目標的限制，例如老師在慢彎的指令對狀態很敏感），而不是狀態分布累積偏移。此推論對 R11（shield 內 PPO，在 shield 兜底下直接對慢彎的結果給回饋）有利；對 R15（增加賽道多樣性）不利，除非 D2 顯示條數有效。
- 這裡的「漂移」只用 n 與 ξ 度量，不含速度；若漂移表現為「入彎太快」（vx 超出計畫），本診斷看得到的 vx 偏差只與保守計畫相比，且大多貼合，故不支持。

## 限制
單一 seed（V-w8 seed0）；val4 無老師計畫，用名義 OCP；出軌只 10 次，6 次來自 shield 檢查點的單獨 run（與 alone 檢查點非獨立）；判準的「彎型」門檻（R=50/120/400 m）是事前訂的，沒有調。
