# R10b：V-w8 設定、訓練預算 ×3（運算線，branch compute）

測試組（suzuka、monza、spa、budapest）不讀、不評、不上傳。**val4 同時用來選檢查點（`--select alone`），val4 數字偏樂觀，只能當上界。** 尺 integrity：`RULER OK 8e99db80…`。

## 設定
V-w8 同設定（`run_r10bc.sh b`）：BC 9000、DAgger 6000 episodes（V-w8 的 3 倍），seed 0，其餘不變。2026-10-23 20:05 開跑，訓練牆鐘 14657 s（V-w8 為 4196 s），評估 00:13 完成，無 OOM（parent_hwm 5.7 GB）。**val_used：9 次評估／108 次跑**（與 R10a 各版相同）。評估：`eval_students.py`，21 賽道，單獨與加 shield 各一次；表 `tables_compute.py`。檔案：`studies/rg2_eval/run/{eval_r10b.json,tables_r10b.json,v_r10b/}`。

## 結果（有效數，單獨 · 加 shield）
| ckpt | teacher8 | unseen9 | val4 | val4 單獨有效格對 B 差距 |
|---|---|---|---|---|
| r10b alone 檢查點 | 5/8 · 8/8 | 0/9 · 4/9 | 2/4 · 4/4 | ims +6.0%、moscowraceway +7.6%（B 為 OCP 預測值） |
| r10b shield 檢查點 | 5/8 · 5/8 | 1/9 · 4/9 | 2/4 · 4/4 | ims +4.2%、norisring +8.5% |
| V-w8 s0／s1／s2（alone） | 6 · 6 · 6／8 | 0 · 0 · 0／9（+sh 7·6·8） | 2 · 2 · 2／4 | ims +6.9／+6.1／+4.3% |

val4 加 shield 差距（alone 檢查點）：ims +29.5%、norisring +36.4%、silverstone +35.1%、moscowraceway +29.2%；（shield 檢查點）+28.9／+32.0／+32.3／+26.3%。V-w8 三顆為 ims +27.2～+27.9%、norisring +27.5～+32.3%、silverstone +34.5～+35.5%、moscowraceway +27.0～+30.1%：alone 檢查點四格都略高於 V-w8 範圍（norisring 高 4 個百分點以上），shield 檢查點大致落在範圍邊緣或略高。「alone」與「shield」兩個檢查點是 `--select alone`／`--select shield` 各自挑的（這次兩者不同，best_alone 218.6、best_shield 417.4）。

## 判定（事前判準，`compute_progress.md`）
- 「進步」要求：val4 單獨 ≥3/4，或 unseen9 單獨 ≥2/9，或 val4 有效格平均差距 <4.3%。alone 檢查點：2/4、0/9、平均 6.8%，**都不成立**。shield 檢查點：2/4、1/9、平均 6.35%（單格 ims 4.2% 低於 4.3，但判準看平均），**都不成立**。
- 「退步」要求：teacher8 單獨 ≤4/8，或 val4 單獨 ≤1/4。teacher8 5/8（落在 V-w8 的 6/6/6 與 ctrl8 的 5/6/6 之間）、val4 2/4，**不成立**。
- **判定：持平。** 目標 (a)（4 條都有效且各 ≤5%）未達成。

## 讀法與限制
- 預算 ×3 沒有帶來可見改善；單獨有效數與 V-w8 三顆相同或略低（teacher8 差 1 條，在 R10a 的種子雜訊 ≤1 條內）。
- 加 shield 後 unseen9 為 4/9、teacher8（shield 檢查點）5/8，比 V-w8 三顆（6–8／9、7–8／8）**低**，但單顆種子，差距 2–4 條已超過 R10a 的種子範圍（unseen9 加 shield 範圍 2 條）。**推論**：更長訓練在 shield 之下的泛化未變好，可能偏向過配 val4 選到的檢查點；未直接驗證。
- 單顆種子：「持平」只說方向，不說因果。val4 偏樂觀，所以持平的結論對 val4 而言是上界也持平。
