# R10c：V-w8 設定、模型 3×512（運算線，branch compute）

測試組（suzuka、monza、spa、budapest）不讀、不評、不上傳。**val4 同時用來選檢查點（`--select alone`），val4 數字偏樂觀，只能當上界。只有一個 seed（seed 0）。** 尺 integrity：`RULER OK 8e99db80…`。

## 設定
V-w8 同設定（`run_r10bc.sh c`）：BC 3000、DAgger 2000 episodes（與 V-w8 相同，預算不變），`--hidden 512 --n-layers 3`，seed 0，其餘不變。2026-10-24 00:13 開跑，訓練牆鐘 20581 s（約 5.7 小時；V-w8 為 4196 s，R10b 為 14657 s），評估 05:58 完成，無 OOM（parent_hwm 2.6 GB；R10b 為 5.7 GB）。**val_used：9 次評估／108 次跑**（與 R10a、R10b 相同）。評估：`eval_students.py`，21 賽道，單獨與加 shield 各一次；表 `tables_compute.py`。檔案：`studies/rg2_eval/run/{eval_r10c.json,tables_r10c.json}`。

## 結果（有效數，單獨 · 加 shield）
| ckpt | teacher8 | unseen9 | val4 | val4 單獨有效格對 B 差距 |
|---|---|---|---|---|
| r10c alone 檢查點 | 5/8 · 6/8 | 0/9 · 3/9 | **3/4** · 3/4 | ims +8.0%、norisring +12.5%、silverstone +6.2%（平均 8.9%；moscowraceway off_track） |
| r10c shield 檢查點 | 5/8 · 5/8 | 0/9 · 7/9 | 2/4 · 4/4 | ims +21.6%、silverstone +6.9%（平均 14.3%） |
| r10b alone／shield 檢查點 | 5/8 · 8/8／5/8 · 5/8 | 0/9 · 4/9／1/9 · 4/9 | 2/4 · 4/4／2/4 · 4/4 | ims +6.0、moscowraceway +7.6%／ims +4.2、norisring +8.5% |
| V-w8 s0／s1／s2（alone） | 6 · 6 · 6／8 | 0 · 0 · 0／9（+sh 7·6·8） | 2 · 2 · 2／4 | ims +6.9／+6.1／+4.3% |

val4 加 shield 差距（alone 檢查點）：ims +30.2%、norisring +29.6%、silverstone +34.8%（moscowraceway 加 shield 也無效）；（shield 檢查點）+31.1／+36.3／+34.6／+30.0%。V-w8 三顆範圍為 ims +27.2～+27.9%、norisring +27.5～+32.3%、silverstone +34.5～+35.5%、moscowraceway +27.0～+30.1%：加 shield 的差距落在 V-w8 範圍內或略高。檢查點分數：best_alone 320.4、best_shield 417.3（R10b：218.6、417.4）。

## 判定（事前判準，`compute_progress.md`）
- 「進步」：val4 單獨 ≥3/4，或 unseen9 單獨 ≥2/9，或 val4 有效格平均差距 <4.3%。**alone 檢查點 val4 單獨 3/4，成立。** unseen9 單獨 0/9、平均差距 8.9%，不成立。shield 檢查點：2/4、0/9、14.3%，都不成立。
- 「退步」：teacher8 單獨 ≤4/8，或 val4 單獨 ≤1/4。teacher8 5/8、val4 3/4（alone）／2/4（shield），**不成立**。
- **判定：進步（僅靠 alone 檢查點的 val4 3/4 單一條件觸發）。** 目標 (a)（4 條都有效且各 ≤5%）未達成。

## 讀法與限制
- 「進步」只代表事前判準被觸發：val4 單獨比 V-w8 三顆（皆 2/4）多 1 格（silverstone 有效）。這是一格、一顆種子，**且 val4 同時用於選這個檢查點，偏樂觀**，所以這 1 格不能當作模型變大帶來泛化的證據。
- 同一個檢查點的 val4 有效格差距（6.2～12.5%）比 V-w8 的最好格（4.3～6.9%）大；有效格平均差距、unseen9（0/9）、teacher8（5/8，V-w8 為 6/6/6）都沒有進步，teacher8 差 1 條落在 R10a 的雜訊範圍內。shield 檢查點不觸發任何進步條件。
- 加 shield 的 unseen9：alone 檢查點 3/9、shield 檢查點 7/9，後者落在 V-w8 的 6～8／9 內；這與 R10b 的 4/9 相比較高，但單顆種子。
- 成本：牆鐘約為 V-w8 的 4.9 倍，預算沒變。與 R10b 一起看，兩種放大（資料量、模型容量）都沒有把 val4 有效格差距壓到 5% 以下。
- 單顆種子：「進步」只說方向，不說因果。要確認需補 seed 1、2（尚未排）。

## 更正（2026-10-24 白方審查）
本報告的「進步」判定改標為**未確認**：只有單一條件被觸發、單 seed、val4 同時用於選檢查點，且有效格平均差距 8.9% 比 V-w8 差。作者決定不補 seed。細節見 `compute_progress.md`「白方審查（2026-10-24）」。
