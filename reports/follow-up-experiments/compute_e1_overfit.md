# E1 容量／訓練測試：只用 teacher8 訓練（運算線，branch compute）
判準先登錄於 `compute_e_cheap_criteria.md`（commit `f0615517`），結果出來後沒有改。測試組未碰。程式：`studies/rg2_diag/run_e.sh`（訓練＋評估）、`studies/rg2_diag/e_table.py e1`（表，輸出 `run/e1_table.json`）。`methods/G/{train,dagger}.py` 在此之前加了 `--slow-weight`（預設 1.0＝行為不變，給 E2 用）。

## 設定
V-w8 指令不變，只改：不傳輔助賽道、`--teacher-share 1.0`（teacher8 拿全部 episode，每輪 BC 3000／DAgger 2000 總預算與 V-w8 相同），含左右鏡像（16 條）。2 網路 2×256、val4 選 alone 檢查點。seed 0、1。評估：`eval_students.py` 21 賽道。

## 結果（alone 檢查點；有效數，單獨 · 加 shield）
| 設定 | teacher8 | val4 | unseen9 | val4 單獨有效格差距 |
|---|---|---|---|---|
| E1 seed0 | **6/8** · 8/8 | 2/4 · 4/4 | 0/9 · 7/9 | ims +16.6、norisring +12.1 |
| E1 seed1 | **5/8** · 8/8 | 2/4 · 4/4 | 0/9 · 8/9 | ims +13.4、silverstone +12.7 |
| （對照）V-w8 seed0 | 6/8 · 8/8 | 2/4 · 4/4 | 0/9 · 7/9 | ims +6.9、norisring +6.8 |
| （對照）V-w8 seed1 | 6/8 · 7/8 | 2/4 · 4/4 | 0/9 · 6/9 | ims +6.1、silverstone +6.6 |

teacher8 單獨出軌：seed0 brandshatch、sepang（off_track）；seed1 melbourne、spielberg（off_track）、oschersleben（vx_below_5）。出軌的賽道在兩顆 seed 間不同。

## 判準結論：**訓練賽道都學不好，容量／訓練是主要問題**（形式判定）
teacher8 單獨有效數兩 seed 平均 **5.5/8 < 7.5**（seed0 在 6 時，連 seed1 全對 8 也只有 7.0，不可能達標）。把全部預算都給 teacher8 並沒有變好：比 V-w8（6、6）略差，val4 單獨有效格差距也變大（+12～17% vs +6～7%）。

事實與推論分開：
- 事實：訓練資料的回歸損失 E1 末輪約 0.0015，V-w8 約 0.0055（E1 資料量約 7.1M 樣本）；即學生對 teacher8 的資料擬合得更好，但閉環單獨仍 5–6/8 通過。
- 推論（未直接驗證）：形式判定寫「容量／訓練」，但低損失表示不是「資料擬合不夠」；失敗更像是閉環誤差累積（模仿學習的結構限制，DAgger 的覆蓋仍不足以涵蓋學生自己走出的狀態），而非網路太小或 epoch 太少。這與 R10c（加大模型沒有變好）一致，但 E1 沒有改模型大小，所以不能說「容量不是問題」。
- 限制：2 seeds；E1 同時拿掉輔助賽道與提高 teacher8 份額（若 ≥7.5 無法歸因，現在 <7.5 則是直接證據：「即使只練 teacher8、份額加到 100%，teacher8 本身也沒學到 ≥7.5/8」）。val4 選檢查點偏樂觀。

wall time：e1_s0 訓練 2 h 04 m＋評估 4 m；e1_s1 訓練 2 h 13 m＋評估 6 m（共約 4.5 h，單一工作，4 workers，無 OOM，available 最低約 9.9 GB）。integrity：`RULER OK 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`。
